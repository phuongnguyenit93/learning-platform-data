# Chọn executor theo đặc điểm truy cập dữ liệu

Executor quyết định cách MyBatis sử dụng JDBC statement để thực thi công việc. Chọn đúng executor có thể giảm chi phí chuẩn bị statement hoặc giúp gom thao tác ghi, nhưng không tự sửa SQL chậm, không thay đổi ranh giới transaction và không làm mọi workload nhanh hơn.

Ba lựa chọn phổ biến là SIMPLE, REUSE và BATCH. Cách chọn nên bắt đầu từ hình dạng truy cập dữ liệu: số thao tác, mức lặp SQL, nhu cầu nhận kết quả tức thời, generated keys, vòng đời session và hợp đồng thất bại.

## 1. Ba lựa chọn giải quyết ba trọng tâm

| Executor | Trọng tâm | Hợp đồng cần chú ý |
| --- | --- | --- |
| SIMPLE | Thực thi statement theo cách thông thường cho từng thao tác | Dễ quan sát lỗi và số hàng tác động tại lời gọi DML |
| REUSE | Giữ statement có SQL phù hợp để tái sử dụng trong session | Vẫn thực thi từng thao tác, cần phạm vi có SQL lặp lại |
| BATCH | Tích lũy thao tác ghi và thực thi theo batch | Lỗi, số hàng tác động và generated keys có thể xuất hiện muộn |

Không xem bảng này là thứ hạng SIMPLE < REUSE < BATCH về hiệu năng. Chúng có các đánh đổi khác nhau.

```mermaid
flowchart TD
    A[Xác định workload] --> B{Có cần kết quả DML ngay để quyết định bước sau?}
    B -->|Có| C[SIMPLE hoặc REUSE]
    B -->|Không| D{Có nhiều thao tác ghi tương thích để gom?}
    D -->|Có| E[Đánh giá BATCH]
    D -->|Không| C
    C --> F{Cùng SQL lặp trong một session?}
    F -->|Có| G[Đo REUSE so với SIMPLE]
    F -->|Không| H[SIMPLE là điểm khởi đầu rõ ràng]
```

Sơ đồ là cách sàng lọc ban đầu. Các yếu tố driver, cache, transaction và SQL thực tế vẫn cần được kiểm chứng.

## 2. Những câu hỏi phải trả lời trước khi đổi executor

1. Workload chủ yếu đọc hay ghi?
2. Có bao nhiêu lần gọi mapper trong một đơn vị công việc?
3. SQL cuối cùng có lặp lại không, hay mỗi lần có hình dạng khác?
4. Các lần gọi có dùng cùng session hay session bị đóng sau mỗi call?
5. Code có kiểm tra `rows == 1` ngay sau từng UPDATE không?
6. Có cần ID sinh từ DB trước khi tạo dữ liệu con không?
7. Toàn bộ công việc phải atomic hay được commit theo phần?
8. Lỗi cần được báo ngay ở dòng nào, hay có thể xử lý tại ranh giới lô?

Một tùy chọn chỉ giảm prepare sẽ không giải quyết chi phí truyền lượng dữ liệu lớn. Một tùy chọn trì hoãn ghi có thể không phù hợp với code đang dùng kết quả UPDATE làm điều kiện nghiệp vụ ngay lập tức.

## 3. Truy vấn đơn lẻ hoặc các thao tác ít lặp: bắt đầu từ SIMPLE

Ví dụ request đọc một tài khoản theo khóa hoặc cập nhật một dòng độc lập thường không có nhiều cơ hội tái sử dụng statement trong cùng session.

SIMPLE thường là lựa chọn dễ hiểu khi:

- Mỗi đơn vị công việc chỉ có ít thao tác.
- Các statement khác nhau đáng kể.
- Code cần biết lỗi và số hàng tác động ngay.
- Chưa có số liệu chứng minh prepare là phần chi phí đáng kể.

Mở phiên tường minh:

```java
try (SqlSession session = sqlSessionFactory.openSession(
        ExecutorType.SIMPLE, false)) {
    // Thực hiện đơn vị công việc rồi commit hoặc rollback.
}
```

`ExecutorType` và `SqlSession` thuộc `org.apache.ibatis.session`.

SIMPLE không có nghĩa mọi câu SQL đều nhẹ hoặc không cần tối ưu. Nếu một SELECT scan nhiều triệu hàng, việc chọn executor không thay thế kiểm tra index, execution plan và điều kiện lọc.

## 4. Cùng SQL, nhiều bộ giá trị: cân nhắc REUSE

Giả sử một công việc cập nhật cùng cột trạng thái cho nhiều ID bằng SQL:

```sql
UPDATE app_account SET enabled = #{enabled} WHERE id = #{id}
```

Khi ID thay đổi, cấu trúc SQL có thể vẫn giống nhau. REUSE giữ JDBC statement phù hợp trong executor của session và bind lại giá trị cho từng lần thực thi.

```java
try (SqlSession session = sqlSessionFactory.openSession(
        ExecutorType.REUSE, false)) {
    try {
        AccountMapper mapper = session.getMapper(AccountMapper.class);
        for (Long id : ids) {
            int rows = mapper.setEnabled(id, true);
            // Có thể xử lý kết quả của lần thực thi này theo hợp đồng.
        }
        session.commit();
    } catch (RuntimeException failure) {
        session.rollback();
        throw failure;
    }
}
```

Ví dụ giả định mapper đã được đăng ký và `setEnabled` là UPDATE trả `int`. Việc diễn giải số hàng tác động phải theo SQL và driver thực tế, nhất là cập nhật giá trị không đổi.

REUSE phù hợp hơn khi:

- Có nhiều thao tác cùng hình dạng SQL.
- Các thao tác ở trong một session hợp lý.
- Vẫn cần kết quả của từng thao tác ngay.
- Số liệu cho thấy chi phí chuẩn bị statement đáng quan tâm.

REUSE không gom các UPDATE thành một lần thực thi batch. Số execute vẫn có thể bằng số mapper call.

### Những yếu tố giảm lợi ích REUSE

SQL động thêm/bớt nhiều điều kiện, IN có số placeholder khác nhau hoặc nhiều comment khác nhau có thể tạo nhiều văn bản SQL. Khi mỗi lần SQL đều khác, ít statement được dùng lại.

Không thay đổi ngữ nghĩa truy vấn chỉ để ép mọi lần có cùng hình dạng. Một câu SQL tổng quát khó tối ưu có thể tốn hơn chi phí prepare mà nó tiết kiệm.

## 5. Nhiều thao tác ghi không cần kết quả tức thời: đánh giá BATCH

BATCH phù hợp để thử với import hoặc cập nhật hàng loạt khi nhiều thao tác có thể được gửi theo nhóm.

Một khung MyBatis thuần:

```java
try (SqlSession session = sqlSessionFactory.openSession(
        ExecutorType.BATCH, false)) {
    try {
        AccountImportMapper mapper = session.getMapper(AccountImportMapper.class);
        int pending = 0;

        for (AccountImportRow row : rows) {
            mapper.insert(row);
            if (++pending == 500) {
                List<BatchResult> results = session.flushStatements();
                verifyResults(results);
                pending = 0;
            }
        }
        if (pending > 0) {
            verifyResults(session.flushStatements());
        }

        session.commit();
    } catch (RuntimeException failure) {
        session.rollback();
        throw failure;
    }
}
```

Đây là khung điều phối: `AccountImportRow` là command của ứng dụng, mapper chứa INSERT đã đăng ký, và `verifyResults` phải được viết theo hợp đồng JDBC cùng nghiệp vụ. `BatchResult` thuộc `org.apache.ibatis.executor`; `List` thuộc `java.util`.

Mốc 500 chỉ minh họa một ranh giới flush. Nó không phải kích thước tối ưu mặc định cho mọi hệ quản trị.

Với BATCH:

- Giá trị trả ngay từ mapper không phải số hàng cuối cùng.
- Lỗi có thể phát sinh khi flush hoặc commit.
- Update counts có thể gồm `Statement.SUCCESS_NO_INFO` thay vì số đếm cụ thể.
- Generated keys có thể chỉ được gán sau khi batch thực thi.
- Flush nhiều lần vẫn có thể thuộc một transaction nếu chưa commit.

Phải chấp nhận và thiết kế các điểm đó trước khi coi BATCH là một tùy chọn hiệu năng đơn giản.

## 6. Khi cần row count để bảo vệ nghiệp vụ

Ví dụ giữ hàng:

```sql
UPDATE inventory
SET available_quantity = available_quantity - #{quantity}
WHERE product_id = #{productId}
  AND available_quantity >= #{quantity}
```

Ứng dụng cần biết UPDATE có tác động đúng một hàng hay không trước khi tiếp tục công bố việc giữ hàng thành công.

Với SIMPLE hoặc REUSE, có thể đọc kết quả ngay trong cách thực thi thông thường. Với BATCH, mapper call mới có thể chỉ xếp thao tác; code sau không thể dựa vào giá trị trả ngay như trước.

```java
int rows = mapper.decreaseAvailable(productId, quantity);
if (rows != 1) {
    throw new IllegalStateException("Stock was not reserved");
}
```

Đoạn trên chỉ có ý nghĩa khi executor và statement cung cấp kết quả thực thi ngay như hợp đồng đang giả định.

Có thể thiết kế batch rồi flush để kiểm tra kết quả trước bước tiếp theo, nhưng việc đó thêm ranh giới và có thể làm mất phần lớn lợi ích gom thao tác. Hãy chọn theo yêu cầu đúng trước, sau đó mới đo tối ưu.

Các mapper trả `boolean` hoặc `void` cũng không làm batch tự có kết quả tức thời. Đặc biệt, một boolean tính từ số hàng trả ngay không nên được hiểu là kết quả DB cuối cùng trong batch.

## 7. Khi cần generated key để ghi cha-con

Một luồng thường gặp:

```text
INSERT cha
lấy ID cha
INSERT nhiều con tham chiếu ID đó
```

Với SIMPLE/REUSE và generated keys được driver hỗ trợ, ID có thể được nhận sau khi INSERT cha được thực thi. Với BATCH, ID có thể chưa có ngay tại mapper call.

Các hướng cân nhắc:

| Nhu cầu | Hướng xử lý |
| --- | --- |
| Cần ID cha ngay, chỉ ít thao tác | SIMPLE hoặc REUSE thường dễ điều phối |
| Muốn batch nhiều cha rồi nhiều con | Thiết kế pha thực thi và thời điểm nhận khóa rõ ràng |
| ID được tạo trước ở ứng dụng hoặc bằng cơ chế khác | Có thể tránh phụ thuộc vào generated key sau flush, nhưng vẫn giữ đúng thứ tự và khóa ngoại |
| Driver trả keys không đủ hoặc không theo kỳ vọng | Không suy đoán ID; chọn chiến lược đã được kiểm thử |

Flush cha trước khi dựng con có thể là một thiết kế hợp lệ. Nó không đồng nghĩa đã commit cha. Các con và cha vẫn có thể cùng một transaction nếu ranh giới được giữ đúng.

Không chọn BATCH trước rồi sửa bằng cách lấy ID đầu tiên cộng dần cho các hàng khác.

## 8. Truy vấn đọc nhiều: executor không thay fetch size hoặc cách tiêu thụ

Một báo cáo trả hàng triệu hàng thường bị chi phối bởi SQL, dữ liệu truyền, result mapping và việc ứng dụng giữ object trong bộ nhớ.

Chọn BATCH không biến các SELECT thành một lô truy vấn song song hoặc một lần đọc tiết kiệm bộ nhớ. Cần xem xét:

- Danh sách cột và số hàng thực sự cần.
- Execution plan và index.
- Phân trang hoặc keyset pagination khi phù hợp.
- Fetch size theo khả năng JDBC driver.
- Cursor hoặc ResultHandler cùng phạm vi session còn mở.
- Mapping nested results và các truy vấn phụ.

REUSE có thể hữu ích nếu có nhiều SELECT cùng SQL với các tham số khác nhau trong một session, nhưng nó không giảm số lần execute chỉ nhờ tái sử dụng statement.

Nếu gọi cùng SELECT với cùng tham số mà không thấy SQL lần hai, có thể là local cache hoặc second-level cache. Không nhầm hiệu ứng cache kết quả với lựa chọn executor.

## 9. N+1 và SQL không phù hợp cần được sửa ở tầng truy vấn

Một SELECT cha rồi một SELECT con cho từng cha vẫn có thể tạo N+1 dù dùng REUSE. Nó có thể giảm prepare cho SQL con, nhưng không xóa số lần truy cập dữ liệu.

BATCH cũng không tự gộp những SELECT đó thành một câu truy vấn con theo danh sách ID.

Nếu số round trip là vấn đề chính, đánh giá JOIN, đọc con theo lô bằng IN hoặc một chiến lược truy vấn khác, đồng thời giữ đúng cardinality và phân trang.

Tương tự, một UPDATE có thể viết thành một câu SQL nhiều hàng phù hợp không nhất thiết phải được triển khai bằng hàng nghìn mapper call. So sánh các phương án theo SQL cuối cùng và hợp đồng nghiệp vụ, không chỉ theo tên executor.

## 10. Hình dạng SQL và thứ tự thao tác ảnh hưởng batch

Batch executor có thể gom các thao tác liên tiếp cùng mapped statement và SQL phù hợp. Nếu xen kẽ nhiều loại statement hoặc SQL động tạo nhiều biến thể, có thể có nhiều nhóm thực thi.

```text
INSERT A
INSERT A
UPDATE B
INSERT A
```

Không mặc định mọi INSERT A trong chuỗi trên được tự gom lại thành một nhóm duy nhất bất chấp thứ tự.

Có thể sắp xếp công việc theo loại thao tác để tăng khả năng gom nếu nghiệp vụ cho phép. Nhưng không được đổi thứ tự khi nó ảnh hưởng khóa ngoại, version, kết quả kiểm tra hoặc ý nghĩa từng dòng đầu vào.

Giữ được vị trí dòng gốc cũng quan trọng cho chẩn đoán import. Một tối ưu làm lỗi khó truy ngược tới dữ liệu đầu vào có thể tăng đáng kể chi phí vận hành.

## 11. Executor và transaction là hai trục riêng

| Lựa chọn | Điều nó quyết định |
| --- | --- |
| SIMPLE/REUSE/BATCH | Cách sử dụng và thực thi statement |
| Auto-commit | Cách các statement được hoàn thành ở connection theo chế độ đó |
| Commit theo toàn bộ công việc hoặc theo lô | Ranh giới atomicity |
| Isolation | Quy tắc nhìn dữ liệu và tương tác đồng thời của transaction |
| Kích thước flush | Lượng công việc chờ được đưa đi ở mỗi ranh giới batch |

Flush mỗi 500 rồi commit một lần khác với commit sau mỗi 500. Phương án sau không rollback được những lô trước đã commit nếu lô cuối thất bại.

REUSE cũng không cho phép giữ một session qua nhiều request chỉ để có thêm statement dùng lại. Vòng đời session phải phù hợp đơn vị công việc và tài nguyên.

Chọn executor không thay thế các kỹ thuật bảo vệ đồng thời như điều kiện atomic trong UPDATE, optimistic locking hoặc khóa phù hợp.

## 12. Cấu hình trong Spring cần nhất quán theo phạm vi

Có thể cấu hình `SqlSessionTemplate` với executor cụ thể, nhưng phải hiểu session gắn với transaction:

```java
SqlSessionTemplate batchTemplate = new SqlSessionTemplate(
        sqlSessionFactory, ExecutorType.BATCH);
```

Template singleton không giữ một raw session duy nhất xuyên mọi request. Lợi ích batch hoặc reuse chỉ xuất hiện khi các lời gọi được điều phối trong phạm vi phù hợp.

Nếu cùng transaction đã có session cho factory với một executor type, không đổi sang executor khác tùy tiện qua một template khác. MyBatis-Spring có thể từ chối thay đổi đó để giữ nhất quán.

Tách transaction chỉ để dùng executor khác cũng thay đổi atomicity. Phải xem đó là quyết định nghiệp vụ, không phải một mẹo cấu hình.

Không tự gọi commit, rollback hoặc close template. Để transaction manager của Spring hoàn thành phạm vi đã khai báo.

## 13. Không đổi mặc định toàn cục trước khi kiểm tra caller

Cấu hình core có thể là:

```xml
<settings>
    <setting name="defaultExecutorType" value="SIMPLE"/>
</settings>
```

Đổi sang REUSE hoặc BATCH ảnh hưởng những chỗ mở phiên không chọn riêng. Cần rà các giả định:

- Caller có cần update count ngay không?
- Có đọc generated key ngay sau INSERT không?
- Có logic catch lỗi tại từng dòng import không?
- Có SELECT xen giữa ghi không?
- Phạm vi session thực tế có đủ để gom hoặc reuse không?
- Có mapper boolean đang diễn giải kết quả DML tức thời không?

Cấu hình được dùng khi tạo session/executor; không xem nó như một công tắc thay nóng hành vi của các session đang hoạt động.

Một hướng triển khai dễ kiểm soát là chọn executor cho một tác vụ có ranh giới rõ, đo và kiểm thử nó trước, rồi mới cân nhắc mở rộng.

## 14. Đo theo giả thuyết cụ thể

| Giả thuyết | Số liệu cần quan sát |
| --- | --- |
| REUSE giảm chi phí chuẩn bị | Số prepare, số execute và thời gian trên cùng workload |
| BATCH giảm chi phí gửi ghi | Execute batch, số nhóm, thời gian flush và tổng thời gian |
| Bộ nhớ batch tăng quá lớn | Số thao tác chờ, object giữ lại và bộ nhớ khi thay đổi flush size |
| Query chậm do DB | Execution plan, số hàng đọc, thời gian DB và chờ khóa |
| Session quá ngắn không tận dụng tối ưu | Số session, số connection mượn và số call trong mỗi phạm vi |

Các phương án phải dùng dữ liệu tương đương, cùng ranh giới commit và cùng yêu cầu đúng đắn. Không so SIMPLE commit mỗi dòng với BATCH commit một lần rồi quy toàn bộ khác biệt cho executor.

Driver và pool có thể có statement cache hoặc cơ chế tối ưu batch riêng. Số lần gọi JDBC API không luôn tương đương số lượt mạng hoặc số lần parse ở server, nên cần nói rõ tầng đang đo.

Không bịa một ngưỡng số dòng mà cứ vượt qua là BATCH luôn thắng. Kích thước hàng, số bind parameter, driver, SQL và khả năng xử lý lỗi đều ảnh hưởng kết quả.

## 15. Ma trận lựa chọn thực tế

| Đặc điểm công việc | Lựa chọn khởi đầu | Điều kiện cần kiểm tra |
| --- | --- | --- |
| Một hoặc ít thao tác độc lập | SIMPLE | SQL và transaction đúng |
| Nhiều thao tác cùng SQL, cần kết quả ngay | REUSE so với SIMPLE | Cùng session, prepare đáng kể, không giữ quá nhiều statement |
| Nhiều INSERT/UPDATE có thể trì hoãn kết quả | BATCH | Flush, update counts, lỗi và keys được thiết kế |
| UPDATE có điều kiện quyết định bước nghiệp vụ sau | SIMPLE hoặc REUSE | Diễn giải row count đúng với DB/driver |
| Ghi cha-con phụ thuộc ID DB sinh | SIMPLE/REUSE hoặc batch có pha rõ | Thời điểm keys sẵn sàng |
| Báo cáo nhiều hàng | Chọn theo mẫu statement, tối ưu cách đọc riêng | Cursor, fetch size, SQL và bộ nhớ |
| N+1 | Sửa chiến lược truy vấn | Executor không loại số SELECT |
| SQL thay đổi gần mọi lần | SIMPLE là mốc so sánh rõ | Lợi ích reuse/batch có thể thấp |

## 16. Kiểm thử trước khi chấp nhận lựa chọn

Cần chứng minh không chỉ tốc độ mà cả hợp đồng:

- Đủ thao tác được thực thi với đúng giá trị bind.
- Các kết quả cần cho nghiệp vụ có ở đúng thời điểm.
- Generated keys gán đúng object.
- Lỗi giữa công việc rollback theo ranh giới mong muốn.
- Batch lỗi ở flush/commit được báo với đủ thông tin chẩn đoán.
- Không rò rỉ connection hoặc statement khi thành công và thất bại.
- Không đổi phạm vi transaction chỉ để làm benchmark đẹp hơn.

Với REUSE, kiểm tra cả prepare giảm và execute vẫn đủ. Với BATCH, tạo lỗi ở sau một lần flush thành công để xác nhận phần trước chưa commit được rollback đúng. Với Spring, chạy qua cấu hình và proxy thật thay vì chỉ mock mapper.

## 17. Những điểm cần nhớ

SIMPLE phù hợp khi cần đường thực thi rõ và ít cơ hội tối ưu statement. REUSE đáng thử khi cùng SQL lặp lại trong một session nhưng vẫn cần kết quả từng thao tác. BATCH phù hợp với ghi theo lô nếu ứng dụng đã chấp nhận thời điểm thực thi và lỗi muộn hơn.

Chọn theo workload và hợp đồng đúng đắn trước, rồi đo prepare, execute, flush, bộ nhớ và transaction trên môi trường thực tế. Executor là một công cụ ở tầng thực thi; SQL, vòng đời session và invariant nghiệp vụ vẫn quyết định phần lớn chất lượng của thiết kế truy cập dữ liệu.