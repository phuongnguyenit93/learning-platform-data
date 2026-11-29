# Giới hạn khi trộn SqlSession độc lập với phiên do Spring quản lý

Một `SqlSession` được mở bằng `sqlSessionFactory.openSession()` không tự trở thành session mà MyBatis-Spring đang quản lý cho các mapper bean. Nó có executor, local cache và vòng đời riêng. Nhưng điều đó **không bảo đảm nó có một giao dịch JDBC độc lập**.

Nếu factory sử dụng `SpringManagedTransactionFactory` và cùng `DataSource` của giao dịch Spring hiện tại, session tự mở có thể lấy chính connection đã được Spring gắn với giao dịch. Khi đó, ứng dụng có hai session khác nhau cùng tác động lên một giao dịch cơ sở dữ liệu, trong khi trạng thái cache và batch của chúng không được hợp nhất.

Ngược lại, nếu session tự mở thực sự dùng connection độc lập, commit của nó có thể tồn tại ngay cả khi giao dịch Spring bên ngoài rollback. Vì vậy, trộn hai kiểu session cần được xem là một thay đổi kiến trúc giao dịch, không chỉ là cách gọi API khác nhau.

## 1. Phân biệt ba mức độc lập

| Mức | Câu hỏi cần trả lời |
|---|---|
| Đối tượng session | Có phải cùng một `SqlSession` thực tế không? |
| Tài nguyên JDBC | Hai session có dùng cùng connection giao dịch không? |
| Đơn vị commit/rollback | Ai quyết định dữ liệu của từng phần được lưu hay hủy? |

Hai session khác nhau có thể cùng connection. Hai connection trỏ đến cùng URL cơ sở dữ liệu vẫn có thể thuộc hai giao dịch độc lập. Cùng một thread hoặc cùng một phương thức `@Transactional` cũng không tự chứng minh mọi session đã mở đều có vòng đời như nhau.

Trong bài này:

- **Session do Spring quản lý** là session được mapper/`SqlSessionTemplate` sử dụng qua cơ chế MyBatis-Spring và đồng bộ với giao dịch.
- **Session tự mở** là session application code trực tiếp lấy bằng `openSession()` và tự giữ, đóng hoặc hoàn tất.
- **Giao dịch độc lập** chỉ được dùng khi đã xác định tài nguyên và ranh giới commit thực sự độc lập.

Cần giữ riêng ba khái niệm này khi đọc code hoặc phân tích lỗi.

## 2. Đường chuẩn khi dùng mapper bean

Trong cách tích hợp thông thường:

```mermaid
flowchart LR
    S[Service giao dịch] --> M[Mapper bean]
    M --> T[SqlSessionTemplate]
    T --> U[MyBatis-Spring lấy session theo factory]
    U --> SS[Session gắn với giao dịch]
    SS --> C[Connection do Spring quản lý]
```

MyBatis-Spring điều phối việc tạo hoặc tái sử dụng session, đăng ký synchronization và giải phóng session đúng thời điểm. Transaction manager quản lý commit/rollback connection.

Service nên gọi mapper đã được inject:

```java
@org.springframework.transaction.annotation.Transactional(
    transactionManager = "appTransactionManager"
)
public void updateProduct(long id, String name) {
    productMapper.rename(id, name);
    auditMapper.insert(id, "RENAMED");
}
```

Nếu các mapper gắn đúng factory/datasource giao dịch, chúng tham gia đơn vị công việc đã thiết kế mà service không cần tự mở session.

## 3. Điều gì thay đổi khi gọi openSession() giữa phương thức?

Ví dụ cần xem xét lại:

```java
@Transactional(transactionManager = "appTransactionManager")
public void updateProduct(long id, String name) {
    productMapper.rename(id, name);

    try (org.apache.ibatis.session.SqlSession raw =
             sqlSessionFactory.openSession(false)) {
        AuditMapper other = raw.getMapper(AuditMapper.class);
        other.insert(id, "RENAMED");
        raw.commit();
    }
}
```

Nhìn vào mã không thể kết luận ngay audit đã commit độc lập hay vẫn thuộc transaction ngoài. Phải kiểm tra:

1. Factory của `raw` dùng transaction factory nào?
2. Nó sử dụng datasource nào, có trùng tài nguyên Spring đang quản lý không?
3. Connection có được lấy qua cơ chế nhận biết giao dịch Spring không?
4. Session tự mở có được đăng ký và hoàn tất theo vòng đời nào?

Dù cùng dùng một `SqlSessionFactory`, `openSession()` không phải lời gọi “lấy session đã gắn cho mapper bean”. Nó tạo một session mới. Cơ chế connection của session mới có thể nhận biết giao dịch Spring, nhưng session và executor của nó vẫn tách khỏi session được template quản lý.

## 4. Trường hợp A: hai session dùng chung connection Spring

Giả định:

- Giao dịch Spring thực sự đang hoạt động trên luồng hiện tại.
- Factory sử dụng `SpringManagedTransactionFactory`.
- Factory và transaction manager dùng đúng cùng datasource giao dịch.

Session tự mở có thể lấy connection đang gắn với transaction qua cơ chế quản lý tài nguyên Spring.

```mermaid
flowchart TD
    TM[Transaction manager] --> C[Connection của giao dịch]
    A[Session do template quản lý] --> C
    B[Session tự mở bằng openSession] --> C
    A --> CA[Local cache và executor A]
    B --> CB[Local cache và executor B]
```

Hệ quả quan trọng: chia sẻ connection không làm hai session chia sẻ local cache, hàng đợi batch hoặc toàn bộ trạng thái hoàn tất session.

### 4.1. `raw.commit()` không nhất thiết commit vật lý

Khi `SpringManagedTransaction` nhận biết connection đang thuộc giao dịch Spring, nó không tự commit connection thay transaction manager.

Vì vậy:

```java
raw.commit();
```

có thể hoàn tất phần công việc ở executor/cache của raw session nhưng không tạo một commit JDBC độc lập. Giao dịch ngoài vẫn có thể rollback các DML đã thực thi trên connection đó.

Tên phương thức `commit` không đủ để suy ra ranh giới dữ liệu bền vững. Cần biết lớp transaction bên dưới có quyền commit connection hay không.

### 4.2. `raw.rollback()` không tạo vùng rollback riêng

Với cùng giả định, rollback trên raw session không phải cơ chế “chỉ hủy các SQL do raw session vừa chạy” trên connection chung. Nó có thể xử lý trạng thái executor của raw session nhưng không rollback vật lý connection do Spring quản lý.

Nếu cần hủy toàn bộ giao dịch, hãy truyền lỗi hoặc đánh dấu rollback qua API giao dịch Spring theo hợp đồng. Nếu cần một transaction riêng, phải thiết kế transaction riêng bằng cơ chế phù hợp.

### 4.3. `raw.close()` không đồng nghĩa rollback các DML đã chạy

Trong một session thủ công thông thường, người đọc có thể kỳ vọng đóng mà chưa commit sẽ hủy thay đổi. Kỳ vọng đó không được áp dụng máy móc khi connection thực tế thuộc Spring.

Raw session có thể thực hiện logic đóng/rollback riêng ở mức executor, nhưng `SpringManagedTransaction` vẫn không rollback vật lý connection đang được Spring sở hữu. Nếu giao dịch ngoài sau đó commit, DML đã thực thi bằng raw session trên connection chung vẫn có thể được lưu.

Điều này còn làm cache cấp hai khó nhất quán: raw session có vòng đời cache riêng, trong khi dữ liệu của nó có thể được commit theo vòng đời connection ngoài. Chẳng hạn, raw session bỏ các thay đổi cache đang chờ khi đóng, nhưng DML trên connection chung lại được transaction ngoài commit.

Không xem những tình huống này là cách tối ưu quản lý tài nguyên; chúng là lý do nên tránh trộn mô hình.

## 5. Local cache không được đồng bộ giữa hai session

Giả sử mapper có statement đọc bỏ cache cấp hai:

```xml
<select id="findWithoutSecondLevelCache"
        resultType="com.example.domain.Product"
        useCache="false">
    SELECT id, name, price FROM product WHERE id = #{id}
</select>
```

Với local cache phạm vi `SESSION`, kịch bản sau có thể trả dữ liệu cũ:

```text
Session A do Spring quản lý:
  SELECT product 10 -> giữ name = old trong local cache A

Session B tự mở, cùng connection:
  UPDATE product 10 SET name = new
  Local cache B bị xóa, cache A không bị xóa

Session A:
  SELECT cùng statement/tham số -> có thể nhận name = old từ cache A
```

DML đi qua executor B chỉ tự xóa local cache B. MyBatis không có cơ chế phát hiện rằng session A cũng đang giữ kết quả từ cùng connection hoặc cùng bản ghi.

Đây là một dạng dữ liệu cũ có thể xảy ra ngay trong một giao dịch cơ sở dữ liệu, không cần có tiến trình ngoài hay cache phân tán.

`clearCache()` trên raw session B không xóa cache A. Gọi clear ở nhiều chỗ cũng không giải quyết toàn bộ vấn đề batch, cache cấp hai và quyền hoàn tất. Cách xử lý ưu tiên là đưa cả đọc và ghi qua cùng đường session do Spring quản lý.

## 6. Hàng đợi BATCH của session này không thuộc session kia

Giả sử mapper bean đang dùng BATCH executor trong transaction Spring:

```text
Session A BATCH:
  INSERT product 10 -> mới đưa vào hàng đợi, chưa executeBatch

Session B tự mở:
  SELECT product 10 -> gửi SQL xuống connection
```

Một SELECT trong BATCH executor thường làm executor đó flush công việc đang chờ. Nhưng SELECT chạy bằng executor B không tự flush hàng đợi của executor A.

Vì vậy, B có thể chưa thấy bản ghi 10, dù A và B dùng chung connection. DML của A chưa thực thi thì không có thay đổi trong cơ sở dữ liệu để B đọc.

Tương tự:

- `raw.flushStatements()` chỉ flush executor của raw session.
- Flush raw session không điều khiển batch đang chờ trong session của mapper bean.
- Đóng raw session có thể bỏ batch chưa thực thi của chính nó theo đường đóng/rollback.
- Commit giao dịch ngoài không tự biến mọi raw session chưa được hoàn tất đúng cách thành session có synchronization đầy đủ.

Một session BATCH được Spring quản lý và một session SIMPLE tự mở không phải cách an toàn để né giới hạn đổi executor trong cùng giao dịch. Việc vượt qua đường kiểm tra của MyBatis-Spring chỉ làm mất bảo vệ, không tạo ra tính nhất quán giữa hai executor.

## 7. Cache cấp hai có vòng đời riêng theo session

Ngay cả khi hai session tham chiếu cùng cache namespace, mỗi executor có thể quản lý các thay đổi cache đang chờ của nó qua cơ chế cache giao dịch.

Một lời gọi `raw.commit()` có thể công bố thay đổi cache theo vòng đời raw session trước khi transaction JDBC ngoài thực sự hoàn tất. Nếu giao dịch ngoài sau đó rollback, cache và dữ liệu có thể không còn khớp theo cách người viết kỳ vọng.

Chiều ngược lại cũng có rủi ro: raw session bị đóng theo đường bỏ các thay đổi cache đang chờ nhưng connection chung vẫn được transaction ngoài commit. Kết quả đọc đã cache trước đó có thể không được vô hiệu hóa như dự kiến.

Không nên suy luận rằng dùng chung một cache namespace làm hai session có chung một đơn vị quản lý transaction cache. Cần giữ phiên thực thi SQL và cơ chế hoàn tất cache trong đúng đường tích hợp.

Tắt cache cấp hai có thể loại bỏ một nguồn phức tạp nhưng không sửa quyền commit/rollback, local cache hoặc batch. Nó không biến mô hình trộn session thành một thiết kế nhất quán.

## 8. Trường hợp B: session tự mở thực sự dùng giao dịch riêng

Nếu raw session dùng connection độc lập, ví dụ qua factory/datasource riêng không tham gia transaction Spring hiện tại, vấn đề chuyển sang tính nguyên tử.

```text
Transaction Spring A:
  INSERT product

Transaction độc lập B:
  INSERT audit
  COMMIT B

Transaction A:
  phát sinh lỗi
  ROLLBACK A
```

Audit của B có thể còn tồn tại dù sản phẩm của A đã rollback. Nếu nghiệp vụ yêu cầu hai dữ liệu cùng tồn tại hoặc cùng biến mất, thiết kế đã không đáp ứng yêu cầu.

Không phải mọi factory tự mở đều có hành vi này. Một factory dùng giao dịch JDBC thông thường và pool không nhận biết transaction Spring thường sẽ lấy connection riêng; nhưng datasource proxy hoặc cấu hình khác có thể thay đổi đường lấy connection. Cần xác minh tài nguyên thực tế.

Nếu mong muốn commit độc lập là có chủ đích, hãy thể hiện bằng cơ chế transaction rõ ràng để người bảo trì thấy ngay hậu quả. Không giấu ranh giới commit trong một repository tự mở session.

## 9. Connection độc lập có thể gây chờ khóa với chính giao dịch ngoài

Một tình huống khó phát hiện:

1. Giao dịch A cập nhật một hàng và đang giữ khóa.
2. A gọi đồng bộ một đoạn mã mở giao dịch B trên connection khác.
3. B muốn cập nhật cùng hàng nên chờ A kết thúc.
4. A lại đang đợi B trả về mới có thể kết thúc.

Ứng dụng có thể chờ đến lock timeout hoặc gặp một dạng bế tắc ở cấp luồng công việc. Không nên chỉ tăng timeout hoặc connection pool mà bỏ qua quan hệ chờ này.

`REQUIRES_NEW` cũng có thể gặp cùng loại cạnh tranh khóa nếu giao dịch ngoài đang giữ tài nguyên mà giao dịch trong cần. Nó là công cụ tạo ranh giới rõ ràng, không phải cách làm biến mất các hạn chế của cơ sở dữ liệu.

## 10. Dịch exception và quản lý tài nguyên không còn đồng nhất

Mapper qua `SqlSessionTemplate` có cơ chế dịch lỗi sang hệ thống exception của Spring khi phù hợp. Raw session không tự có cùng lớp điều phối đó chỉ vì được tạo từ cùng factory.

Tầng service có thể nhận hai hệ exception khác nhau từ hai đường truy cập dữ liệu. Nếu code bắt một kiểu lỗi mà bỏ qua kiểu còn lại, quy tắc rollback và phản hồi nghiệp vụ dễ trở nên không thống nhất.

Raw session cũng cần được đóng đúng cách. Nếu bị giữ qua nhiều request hoặc task, nó có thể giữ local cache, statement và các tham chiếu tài nguyên lâu hơn dự kiến. Nếu session thoát ra khỏi phạm vi sử dụng mà không được hoàn tất, không nên mặc định Spring sẽ đóng hộ chỉ vì phương thức bên ngoài có annotation.

Một `SqlSession` tự mở không có cam kết thread safety như template. Không truyền nó cho `parallelStream`, `CompletableFuture` hoặc nhiều request dùng chung.

## 11. Những cách sửa có vẻ nhanh nhưng không giải quyết gốc vấn đề

| Cách làm | Vì sao không đủ? |
|---|---|
| Gọi `raw.commit()` sau mỗi DML | Có thể không commit vật lý nếu connection thuộc Spring; nếu độc lập lại phá tính nguyên tử |
| Gọi `raw.rollback()` để hủy riêng raw session | Không tạo rollback theo phạm vi SQL trên connection chung |
| Thêm `clearCache()` | Chỉ xử lý local cache của session đích, không hợp nhất batch và transaction |
| Tắt cache cấp hai | Không sửa session lifecycle, local cache hoặc connection ownership |
| Đổi transaction factory để tự commit được | Có thể làm mapper rời khỏi cơ chế Spring và tạo hai giao dịch ngoài ý muốn |
| Chuyển sang auto-commit | Có thể hoàn tất dữ liệu sớm, phá đơn vị rollback mong muốn |
| Dùng raw session để tránh lỗi trộn SIMPLE/BATCH | Bỏ qua bảo vệ nhưng vẫn có hai executor không đồng bộ |
| Đóng session của mapper/template thủ công | Can thiệp tài nguyên Spring sở hữu; template không cho tự commit/rollback/close |

Khi xuất hiện nhu cầu mở raw session giữa service Spring, nên xác định nhu cầu thật: API thiếu thao tác, cần batch, cần transaction độc lập hay cần phối hợp JDBC? Mỗi nhu cầu có một đường tích hợp rõ ràng hơn.

## 12. Các phương án thay thế

### 12.1. Đưa thao tác về mapper do Spring quản lý

Nếu mục tiêu chỉ là chạy thêm một statement, bổ sung mapper method và inject mapper phù hợp. Đây thường là cách đơn giản nhất để giữ cùng session và transaction.

```java
@Transactional(transactionManager = "appTransactionManager")
public void rename(long id, String name) {
    products.rename(id, name);
    audits.insert(id, "RENAMED");
}
```

Mapper scan phải gắn cả hai mapper với đúng template/factory. Cùng annotation ở service không sửa được wiring sai.

### 12.2. Dùng template BATCH riêng cho cả ca sử dụng

Nếu cần batch, cấu hình mapper import qua template BATCH và dùng nó nhất quán trong transaction import. Không xen raw session SIMPLE để thực hiện các phần còn lại mà chưa thiết kế điểm flush và đường đọc.

Nếu nghiệp vụ cần một truy vấn trong chính transaction BATCH, mapper truy vấn cũng có thể dùng cùng executor BATCH, với hiểu biết rằng truy vấn có thể làm flush công việc đang chờ.

### 12.3. Tạo transaction riêng bằng Spring khi nghiệp vụ yêu cầu

Một bean riêng có thể biểu đạt giao dịch độc lập:

```java
@org.springframework.stereotype.Service
public class IndependentAuditService {
    private final AuditMapper audits;

    public IndependentAuditService(AuditMapper audits) {
        this.audits = audits;
    }

    @org.springframework.transaction.annotation.Transactional(
        transactionManager = "appTransactionManager",
        propagation = org.springframework.transaction.annotation
            .Propagation.REQUIRES_NEW
    )
    public void write(long productId, String action) {
        audits.insert(productId, action);
    }
}
```

Lời gọi cần đi qua bean proxy, không phải self-invocation. Commit audit độc lập chỉ phù hợp nếu nghiệp vụ chấp nhận audit tồn tại khi giao dịch ngoài thất bại; còn phải xem khóa, khóa ngoại và nhu cầu connection.

Không chọn `REQUIRES_NEW` mặc định cho mọi audit. Ví dụ audit cần tham chiếu một sản phẩm chưa commit của transaction ngoài có thể không ghi được hoặc phải chờ. Ranh giới phải xuất phát từ yêu cầu dữ liệu.

### 12.4. Dùng TransactionTemplate hoặc JdbcTemplate đúng mục đích

`TransactionTemplate` thể hiện giao dịch bằng mã mà vẫn dùng transaction manager Spring. `JdbcTemplate` cho phép chạy JDBC và phối hợp với cùng datasource giao dịch mà không tự giữ raw session.

Các công cụ này không thay thế thiết kế tính nguyên tử, nhưng giúp giữ quyền quản lý tài nguyên trong một cơ chế thống nhất.

## 13. Quy trình rà soát code đang trộn session

Khi cần sửa một service hiện có:

1. Xác định mọi chỗ `openSession()`, `commit()`, `rollback()`, `close()` và việc lấy connection trực tiếp trong đường gọi.
2. Ghi lại factory, transaction factory, datasource, template và transaction manager tương ứng.
3. Xác định từng session dùng connection nào trong lúc transaction hoạt động; không chỉ so sánh URL.
4. Kiểm tra session nào giữ local cache và session nào có batch chưa flush.
5. Ghi rõ kết quả mong muốn nếu lỗi xảy ra sau từng thao tác.
6. Đưa các thao tác thuộc cùng đơn vị công việc về cùng đường mapper/template.
7. Chỉ giữ transaction độc lập ở nơi nghiệp vụ yêu cầu và biểu đạt nó bằng cấu hình Spring rõ ràng.

Có thể dùng log MyBatis-Spring và quan sát connection tại datasource để hỗ trợ. Proxy connection của pool có thể làm biểu diễn đối tượng gây nhầm lẫn; nên dùng công cụ quan sát tài nguyên phù hợp thay vì chỉ so sánh chuỗi `toString()`.

## 14. Kiểm thử các ranh giới trước khi kết luận đã sửa xong

Những test quan trọng gồm:

| Kịch bản | Điều cần xác minh |
|---|---|
| Ghi qua mapper bean rồi lỗi ở bước sau | Toàn bộ dữ liệu cần nguyên tử đều rollback |
| Đọc A, ghi B, đọc A lại | Không còn dữ liệu cũ do local cache của một session ngoài dự kiến |
| BATCH ghi rồi đọc trong cùng ca sử dụng | Thứ tự flush/đọc đáp ứng nghiệp vụ |
| Lỗi checked exception | Quy tắc rollback được khai báo đúng |
| Transaction độc lập được chọn có chủ đích | Dữ liệu tồn tại hoặc rollback đúng phạm vi đã cam kết |
| Tác nhân ghi khác và cache cấp hai | Invalidation không phụ thuộc một raw session đã đóng sai vòng đời |

Nếu cần tái hiện lỗi cũ, hãy kiểm thử riêng hai cấu hình: raw session cùng connection Spring và raw session thật sự độc lập. Kết quả rollback có thể hoàn toàn khác nhau dù mã `openSession()` nhìn tương tự.

Đọc lại dữ liệu từ transaction/connection mới sau khi lời gọi ngoài đã hoàn tất. Một test `@Transactional` tự rollback có thể che khuất commit thật hoặc làm mọi thao tác tham gia transaction test; phải chủ động kiểm soát điều này.

Giới hạn lớn nhất của việc trộn session là ứng dụng mất một mô hình quyền sở hữu thống nhất: session có thể độc lập nhưng connection không độc lập, hoặc connection độc lập nhưng nghiệp vụ vẫn tưởng có rollback chung. Giữ thao tác dữ liệu trong đường mapper/template do Spring quản lý, rồi biểu đạt ranh giới transaction bằng cơ chế Spring, giúp loại bỏ phần lớn sự mơ hồ đó.