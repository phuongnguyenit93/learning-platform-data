# Giới hạn kết nối, nhóm kết nối và áp lực tài nguyên từ ứng dụng

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, người học kết nối cách chương trình sử dụng CPU, bộ nhớ, lưu trữ và mạng để hiểu hiệu năng, đồng bộ và độ tin cậy của hệ thống. Bài này thuộc chương **Hệ quản trị dữ liệu** và giải thích cách ứng dụng mở kết nối tới cơ sở dữ liệu, vì sao máy chủ đặt giới hạn kết nối, cách connection pool tái sử dụng kết nối và điều gì xảy ra khi số yêu cầu vượt quá năng lực phục vụ.

Một ứng dụng có thể chạy đúng về mặt logic nhưng vẫn chậm hoặc mất khả năng phục vụ nếu tạo quá nhiều kết nối cơ sở dữ liệu. Mỗi kết nối tiêu thụ tài nguyên ở cả hai phía: ứng dụng phải quản lý socket, trạng thái phiên và luồng chờ; máy chủ cơ sở dữ liệu phải quản lý phiên, bộ nhớ, lịch thực thi, giao dịch và các tài nguyên liên quan. Vì vậy, quản lý kết nối là một phần của thiết kế hiệu năng và khả năng chịu tải.

## 1. Kết nối cơ sở dữ liệu là một tài nguyên có chi phí

Khi ứng dụng kết nối tới hệ quản trị cơ sở dữ liệu (DBMS), hai phía thiết lập một kênh giao tiếp qua mạng hoặc socket cục bộ. Tùy giao thức và cấu hình, quá trình thiết lập có thể gồm phân giải tên máy chủ, bắt tay TCP, thương lượng TLS, xác thực, chọn cơ sở dữ liệu và khởi tạo trạng thái phiên.

Sau khi kết nối được thiết lập, ứng dụng có thể gửi câu lệnh SQL, nhận kết quả và thực hiện giao dịch trên phiên đó. Kết nối thường tồn tại qua nhiều truy vấn để tránh lặp lại chi phí thiết lập. Tuy nhiên, kết nối lâu dài cũng giữ một phần tài nguyên và trạng thái ở cả ứng dụng lẫn DBMS.

Một kết nối đang mở có thể tiêu thụ:

- Một socket và bộ đệm mạng ở hai đầu, cùng các cấu trúc theo dõi trạng thái TCP.
- Bộ nhớ và cấu trúc phiên ở DBMS, ví dụ thông tin xác thực, tham số phiên, trạng thái giao dịch và tài nguyên thực thi.
- Tài nguyên phía ứng dụng như đối tượng connection, bộ đệm, trạng thái giao thức và bộ nhớ cho kết quả truy vấn.
- File descriptor, luồng hoặc tác vụ xử lý, tùy kiến trúc máy chủ và thư viện kết nối.
- Năng lực CPU để xác thực, mã hóa, giải mã, lập lịch và xử lý truy vấn.

Chi phí cụ thể phụ thuộc DBMS, phiên bản, cấu hình, giao thức và tải. Một kết nối nhàn rỗi thường nhẹ hơn một truy vấn đang chạy, nhưng hàng nghìn kết nối nhàn rỗi vẫn có thể tiêu thụ đáng kể bộ nhớ và làm tăng công việc quản lý của máy chủ.

Kết nối cũng không đồng nghĩa với một truy vấn. Một kết nối có thể thực hiện nhiều truy vấn tuần tự; một số giao thức cho phép nhiều thao tác đang chờ hoặc ghép kênh, nhưng nhiều thư viện và mô hình giao dịch vẫn sử dụng một kết nối cho một luồng công việc tại một thời điểm. Do đó, cần đo cả số kết nối lẫn số truy vấn đồng thời và thời gian mỗi truy vấn giữ kết nối.

## 2. Giới hạn kết nối ở phía cơ sở dữ liệu

DBMS thường đặt giới hạn số kết nối đồng thời để bảo vệ tài nguyên máy chủ. Giới hạn này có thể được cấu hình ở cấp hệ thống, người dùng, cơ sở dữ liệu, proxy hoặc nhóm dịch vụ. Một số hệ thống còn có các khe kết nối dự phòng cho quản trị viên hoặc tác vụ nội bộ để người vận hành vẫn có thể truy cập khi tải ứng dụng đã chiếm gần hết hạn mức.

Giới hạn giúp ngăn một ứng dụng hoặc một đợt tăng tải chiếm toàn bộ tài nguyên. Khi đạt giới hạn, kết nối mới có thể bị từ chối, bị trì hoãn ở proxy hoặc phải chờ ứng dụng giải phóng một kết nối đang dùng. Thông báo lỗi cụ thể tùy DBMS và lớp trung gian, nhưng biểu hiện phía ứng dụng thường là lỗi mở kết nối, timeout hoặc yêu cầu chờ pool quá lâu.

Không nên đặt giới hạn tối đa chỉ dựa trên dung lượng RAM hoặc con số mặc định trong tài liệu. Mỗi DBMS có mô hình quản lý phiên khác nhau. Ví dụ, PostgreSQL thường tạo một backend process cho mỗi kết nối client thông thường; các backend này cần bộ nhớ và tài nguyên lập lịch riêng. MySQL có mô hình luồng xử lý kết nối phụ thuộc cấu hình và phiên bản, có thể dùng thread-per-connection hoặc thread pool. Một giới hạn cao hơn có thể làm tăng áp lực bộ nhớ, CPU, chuyển ngữ cảnh và tranh chấp khóa mà không làm thông lượng tăng tương ứng.

Ngoài giới hạn tổng, DBMS có thể có giới hạn theo người dùng hoặc cơ sở dữ liệu. Một dịch vụ dùng chung tài khoản kết nối có thể ảnh hưởng đến các ứng dụng khác nếu cùng tiêu thụ hạn mức. Tách tài khoản theo dịch vụ, gắn `application_name` hoặc nhãn tương đương và theo dõi số phiên theo ứng dụng giúp truy nguyên nguồn sử dụng.

## 3. Connection pool giải quyết vấn đề gì?

**Connection pool (nhóm kết nối)** là thành phần giữ sẵn một tập kết nối đã được tạo và cho phép các yêu cầu mượn, sử dụng rồi trả lại kết nối. Khi yêu cầu mới cần truy cập cơ sở dữ liệu, ứng dụng lấy một kết nối rảnh từ pool; sau khi hoàn tất thao tác hoặc giao dịch, ứng dụng trả kết nối về pool để yêu cầu khác dùng lại.

```mermaid
flowchart LR
    A[Yêu cầu từ ứng dụng] --> B[Connection pool]
    B -->|Mượn kết nối rảnh| C[Kết nối DB]
    B -->|Chờ khi pool đầy| Q[Hàng đợi có giới hạn]
    C --> D[DBMS xử lý SQL]
    D --> E[Trả kết quả]
    E --> F[Ứng dụng hoàn tất giao dịch]
    F -->|Trả kết nối| B
    Q -->|Có kết nối được trả| B
```

Pool mang lại một số lợi ích:

1. **Giảm chi phí tạo kết nối:** nhiều yêu cầu dùng lại kết nối đã xác thực và khởi tạo.
2. **Giới hạn mức đồng thời:** pool đặt trần số kết nối mà một tiến trình ứng dụng có thể chiếm.
3. **Điều tiết tải:** khi tất cả kết nối đang bận, yêu cầu mới phải chờ hoặc bị từ chối theo timeout thay vì tạo thêm kết nối vô hạn.
4. **Tái sử dụng tài nguyên:** kết nối được trả về pool sau khi dùng, thay vì đóng và mở liên tục.
5. **Tập trung chính sách:** pool có thể quản lý thời gian chờ, kết nối nhàn rỗi, tuổi thọ tối đa và phát hiện kết nối hỏng.

Pool không làm truy vấn SQL tự động nhanh hơn và cũng không biến một DBMS có năng lực hữu hạn thành hệ thống xử lý vô hạn. Nếu đặt pool quá lớn, ứng dụng vẫn có thể làm DBMS quá tải. Nếu đặt pool quá nhỏ, yêu cầu có thể xếp hàng dù DBMS còn khả năng phục vụ. Cần chọn kích thước theo tải thực tế, thời gian giữ kết nối và năng lực tối ưu của cơ sở dữ liệu.

## 4. Vòng đời của một kết nối trong pool

Một kết nối thường trải qua các trạng thái sau:

1. **Khởi tạo:** pool tạo kết nối tới DBMS, xác thực và thiết lập các tham số phiên cần thiết.
2. **Nhàn rỗi (idle):** kết nối đã sẵn sàng nhưng hiện không được yêu cầu nào mượn.
3. **Đang sử dụng (active/in-use):** một yêu cầu giữ kết nối để thực hiện truy vấn hoặc giao dịch.
4. **Được trả lại:** khi yêu cầu kết thúc, thư viện trả connection về pool; pool có thể khôi phục trạng thái giao dịch hoặc kiểm tra tính hợp lệ.
5. **Bị loại bỏ:** kết nối lỗi, quá tuổi, không hoạt động quá lâu hoặc không còn phù hợp với cấu hình có thể bị đóng và thay thế.

Việc trả kết nối đúng cách rất quan trọng. Nếu ứng dụng quên trả, kết nối bị giữ như một tài nguyên rò rỉ. Sau một thời gian, mọi kết nối trong pool có thể đều bị chiếm dù nhiều yêu cầu đã hoàn thành. Khi đó, yêu cầu mới chờ đến timeout và ứng dụng có biểu hiện như DBMS đã hết kết nối.

Trong ứng dụng Java JDBC, mẫu `try-with-resources` giúp tự động gọi `close()` trên đối tượng `Connection`, `PreparedStatement` và `ResultSet`. Khi connection đến từ pool, `close()` thường trả kết nối về pool thay vì đóng socket vật lý ngay lập tức:

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
         "SELECT id, name FROM customers WHERE id = ?")) {

    statement.setLong(1, customerId);
    try (ResultSet result = statement.executeQuery()) {
        if (result.next()) {
            System.out.println(result.getString("name"));
        }
    }
}
```

Mẫu này chỉ minh họa quản lý vòng đời tài nguyên. Trong ứng dụng thực tế, cần xử lý ngoại lệ, deadline và giao dịch phù hợp với nghiệp vụ. Không nên giữ connection trong biến toàn cục hoặc lưu connection vào đối tượng sống lâu ngoài phạm vi thao tác cần dùng.

## 5. Chọn kích thước pool và tổng ngân sách kết nối

Một lỗi phổ biến là chỉ cấu hình số kết nối cho một tiến trình rồi quên rằng ứng dụng có thể chạy nhiều bản sao (replica), worker nền, tác vụ định kỳ và công cụ quản trị.

Tổng số kết nối tiềm năng có thể ước lượng bằng:

\[
 C_{total} = \sum_{i=1}^{n} R_i \times P_i + C_{background} + C_{operations}
\]

Trong đó:

- \(R_i\) là số replica của dịch vụ thứ \(i\).
- \(P_i\) là giới hạn kết nối tối đa trong pool của mỗi replica.
- \(C_{background}\) là kết nối của worker, lịch chạy nền, migration hoặc consumer.
- \(C_{operations}\) là phần kết nối dành cho giám sát, quản trị và tác vụ vận hành.

Ví dụ, một dịch vụ chạy 6 replica và mỗi replica cho phép tối đa 20 kết nối có thể mở tới 120 kết nối. Nếu worker nền dùng thêm 15, migration và công cụ vận hành cần 10, tổng tiềm năng đã là 145. Nếu DBMS chỉ cho phép 150 kết nối ứng dụng trong ngân sách hiện tại, phần dự phòng còn lại rất nhỏ. Khi hệ thống tự động tăng replica lên 10, riêng dịch vụ chính đã có thể cần 200 kết nối, vượt hạn mức.

Vì vậy, hãy tính theo **tổng số replica tối đa có thể triển khai**, bao gồm giai đoạn rollout khi phiên bản cũ và mới cùng chạy, thay vì chỉ dùng số replica bình thường. Cũng cần trừ đi các kết nối dành cho hệ thống khác và giữ một khoảng dự phòng cho thao tác quản trị, phục hồi hoặc biến động tải.

Kích thước pool không nên bằng toàn bộ giới hạn kết nối của DBMS. DBMS cần tài nguyên cho truy vấn, checkpoint, vacuum, replication, tác vụ nội bộ và các dịch vụ khác. Hơn nữa, tăng số truy vấn đồng thời vượt qua điểm bão hòa có thể làm mỗi truy vấn chậm hơn, khiến kết nối bị giữ lâu hơn và làm hàng đợi tăng nhanh.

## 6. Dùng định luật Little để hiểu nhu cầu đồng thời

Định luật Little mô tả quan hệ giữa số công việc trung bình trong hệ thống, tốc độ công việc đi vào và thời gian trung bình một công việc ở trong hệ thống:

\[
L = \lambda \times W
\]

Trong đó:

- \(L\) là số công việc trung bình trong phạm vi đang đo.
- \(\lambda\) là tốc độ công việc hoàn tất trong trạng thái ổn định, ví dụ số thao tác DB mỗi giây.
- \(W\) là thời gian trung bình một công việc ở trong phạm vi đó, tính bằng giây. Nếu đo thời gian giữ connection từ lúc mượn đến lúc trả, \(L\) xấp xỉ số connection đang được mượn; nếu đo cả thời gian chờ pool, \(L\) bao gồm cả yêu cầu đang chờ.

Giả sử một dịch vụ phát sinh trung bình 300 thao tác DB mỗi giây và mỗi thao tác giữ kết nối trung bình 20 ms (0,02 giây). Số thao tác đồng thời trung bình theo mô hình đơn giản là:

\[
L = 300 \times 0.02 = 6
\]

Con số 6 không có nghĩa pool tối đa phải đặt đúng bằng 6. Tải có thể tăng đột biến, thời gian truy vấn phân bố không đều và giao dịch có thể giữ kết nối lâu hơn thời gian thực thi SQL. Phép tính giúp ước lượng quy mô đồng thời ban đầu; cần kiểm thử tải để tìm mức mà DBMS vẫn đạt thông lượng tốt và độ trễ chấp nhận được.

Khi truy vấn chậm, `W` tăng. Với cùng tốc độ yêu cầu đến, số kết nối cần giữ đồng thời cũng tăng. Nếu pool đầy, yêu cầu chờ; thời gian chờ làm tăng độ trễ tổng thể, và nếu ứng dụng tiếp tục nhận thêm yêu cầu không giới hạn, hàng đợi có thể tiêu thụ bộ nhớ rồi làm cạn worker thread. Vì vậy, cần đo thời gian giữ connection và thời gian chờ lấy connection riêng biệt.

## 7. Áp lực tài nguyên lan từ ứng dụng tới DBMS

Quản lý kết nối kém có thể tạo ra chuỗi quá tải ở nhiều lớp:

```mermaid
flowchart TD
    A[Tải yêu cầu tăng hoặc truy vấn chậm] --> B[Connection pool đầy]
    B --> C[Yêu cầu xếp hàng chờ kết nối]
    C --> D[Worker thread và bộ nhớ ứng dụng bị giữ]
    B --> E[Nhiều kết nối hoạt động đồng thời]
    E --> F[DBMS tranh chấp CPU, RAM, I/O hoặc khóa]
    F --> G[Truy vấn lâu hơn]
    G --> B
    D --> H[Timeout, retry và lỗi tăng]
    H --> A
```

Đây là một vòng phản hồi có thể tự khuếch đại. DBMS chậm làm connection bị giữ lâu hơn; pool nhanh chóng đầy; yêu cầu ứng dụng chờ; worker và bộ nhớ phía ứng dụng bị chiếm; timeout làm client thử lại; số yêu cầu mới lại tăng trong khi hệ thống chưa phục hồi.

Một số nguồn áp lực thường gặp:

- **Pool quá lớn:** nhiều truy vấn đồng thời tranh chấp CPU, bộ nhớ, I/O và khóa trên DBMS.
- **Pool quá nhỏ:** yêu cầu xếp hàng ở ứng dụng dù DBMS chưa bão hòa; độ trễ tăng do chờ pool.
- **Giao dịch dài:** connection bị giữ trong khi ứng dụng xử lý việc không liên quan tới DB, chờ người dùng hoặc gọi dịch vụ ngoài.
- **Rò rỉ kết nối:** nhánh lỗi hoặc đường đi đặc biệt không trả connection về pool.
- **Hàng đợi không giới hạn:** yêu cầu tiếp tục tích tụ khi pool đã đầy, làm bộ nhớ ứng dụng tăng.
- **Retry đồng loạt:** nhiều client thử lại cùng lúc sau timeout hoặc sự cố DBMS, tạo connection storm.
- **Tăng replica đột ngột:** mỗi bản sao mới khởi tạo pool riêng, khiến tổng kết nối tăng nhanh.

Điểm quan trọng là giới hạn kết nối vừa bảo vệ DBMS vừa tạo một điểm điều tiết ở ứng dụng. Nếu không có giới hạn và backpressure phù hợp, áp lực có thể chuyển từ DBMS sang bộ nhớ và worker của ứng dụng mà không biến mất.

## 8. Các tham số pool thường gặp

Tên tham số khác nhau giữa thư viện và framework, nhưng phần lớn pool có những khái niệm tương tự:

| Tham số | Ý nghĩa | Cần cân nhắc |
|---|---|---|
| Maximum pool size | Số kết nối tối đa pool được giữ hoặc cấp cho yêu cầu | Tính theo tổng replica và ngân sách DBMS |
| Minimum idle | Số kết nối nhàn rỗi tối thiểu được duy trì | Tăng khả năng đáp ứng nhanh nhưng giữ tài nguyên khi ít tải |
| Connection/acquire timeout | Thời gian tối đa chờ lấy connection hoặc tạo kết nối | Nên nằm trong deadline tổng của yêu cầu |
| Idle timeout | Thời gian nhàn rỗi trước khi pool có thể đóng kết nối dư | Phụ thuộc mô hình tải và chi phí mở lại |
| Maximum lifetime | Tuổi thọ tối đa của một connection trước khi thay mới | Nên tương thích với timeout của DBMS, proxy và hạ tầng mạng |
| Validation/keepalive | Kiểm tra hoặc duy trì kết nối để phát hiện kết nối chết | Tần suất quá cao tạo thêm lưu lượng và tải |
| Maximum waiters/queue | Giới hạn số yêu cầu chờ connection, nếu thư viện hỗ trợ | Hàng đợi phải có giới hạn để bảo vệ bộ nhớ và worker |

Các tham số phải phối hợp với nhau. Ví dụ, acquire timeout dài hơn deadline của request khiến yêu cầu tiếp tục chờ dù kết quả đã không còn hữu ích. Maximum lifetime dài hơn timeout của proxy có thể khiến pool giữ connection đã bị proxy đóng. Ngược lại, lifetime quá ngắn làm connection liên tục bị tạo lại, tăng xác thực và tải mạng.

Một cấu hình minh họa có thể biểu diễn như sau; tên khóa và đơn vị chỉ mang tính khái niệm, cần đối chiếu thư viện đang dùng:

```yaml
database:
  pool:
    maximum-size: 12
    minimum-idle: 2
    acquire-timeout: 2s
    idle-timeout: 10m
    maximum-lifetime: 25m
    maximum-waiters: 40
```

Các con số trên không phải giá trị mặc định hay khuyến nghị áp dụng cho mọi hệ thống. Hãy chọn giá trị từ ngân sách kết nối toàn hệ thống, tải đo được, thời gian truy vấn, timeout của hạ tầng và kết quả kiểm thử.

## 9. Giao dịch dài và trạng thái phiên

Một giao dịch nên giữ connection trong khoảng thời gian cần thiết để thực hiện các thao tác DB có liên quan. Nếu ứng dụng lấy connection, bắt đầu giao dịch rồi gọi một dịch vụ HTTP chậm hoặc chờ người dùng nhập dữ liệu, connection vẫn bị chiếm trong lúc DBMS không làm công việc hữu ích.

Ví dụ, luồng sau dễ làm pool bị chiếm lâu:

1. Mượn connection và bắt đầu transaction.
2. Đọc dữ liệu từ DB.
3. Gọi API thanh toán bên ngoài và chờ vài giây.
4. Cập nhật DB rồi commit.

Trong thời gian chờ API, transaction và connection vẫn mở. Nếu nhiều yêu cầu làm tương tự, pool có thể cạn dù DBMS không thực thi nhiều truy vấn. Thiết kế tốt hơn là rút ngắn transaction, không giữ connection trong khi chờ I/O bên ngoài và dùng quy trình nhất quán phù hợp, chẳng hạn lưu trạng thái trung gian, outbox hoặc saga khi nghiệp vụ cần phối hợp nhiều hệ thống.

Connection được tái sử dụng nên trạng thái phiên cần được quản lý cẩn thận. Các thiết lập như schema hiện tại, timezone, isolation level, biến phiên, temporary table, advisory lock hoặc transaction dang dở có thể ảnh hưởng yêu cầu tiếp theo nếu không được reset. Pool phải có cơ chế dọn trạng thái phù hợp; ứng dụng cần commit hoặc rollback rõ ràng trước khi trả connection.

Một connection không nên được dùng đồng thời bởi nhiều luồng ứng dụng trừ khi driver và mô hình truy cập xác nhận rõ hỗ trợ đó. Cách dùng phổ biến là một yêu cầu mượn connection trong phạm vi thao tác của mình, thực hiện tuần tự các câu lệnh liên quan rồi trả lại pool.

## 10. Pool phía ứng dụng và pooler ở giữa

Có thể quản lý kết nối bằng pool nằm trong mỗi tiến trình ứng dụng hoặc dùng một dịch vụ pooler/proxy ở giữa ứng dụng và DBMS. Hai lớp này giải quyết các vấn đề khác nhau và có thể được kết hợp.

**Pool phía ứng dụng** giúp tái sử dụng connection, giới hạn số thao tác đồng thời từ một tiến trình và gắn vòng đời connection với request hoặc transaction. Nếu ứng dụng có nhiều replica, mỗi replica thường có pool riêng nên cần tính tổng.

**Pooler trung gian** như PgBouncer có thể nhận nhiều kết nối client và quản lý một số lượng kết nối server nhỏ hơn. Trong chế độ session pooling, kết nối server được giữ cho client trong toàn bộ phiên. Trong chế độ transaction pooling, một kết nối server được gán cho client trong thời gian transaction rồi trả về pooler để phục vụ client khác. Cơ chế transaction pooling có thể tăng khả năng ghép nhiều client vào ít phiên DBMS hơn, nhưng hạn chế việc dựa vào trạng thái phiên kéo dài.

Với transaction pooling, ứng dụng cần kiểm tra khả năng tương thích của prepared statement, temporary table, session variable, advisory lock và các tính năng phụ thuộc trạng thái phiên theo phiên bản pooler và cấu hình. Không nên chuyển chế độ chỉ bằng cách đổi một tham số mà chưa kiểm tra hành vi ứng dụng.

Pooler cũng có giới hạn client và server riêng. Tăng số kết nối client tới pooler không đồng nghĩa DBMS nhận thêm cùng số kết nối server; pooler điều phối chúng theo cấu hình. Cần giám sát cả hàng đợi client, số server connection đang dùng và thời gian chờ lấy server connection.

## 11. Backpressure, timeout và retry

Khi pool đầy, ứng dụng cần một chính sách rõ ràng cho yêu cầu mới. **Backpressure** là cách báo ngược rằng hệ thống đang quá tải để nguồn phát sinh yêu cầu giảm tốc, chờ có giới hạn hoặc từ chối sớm. Một hàng đợi hữu hạn, acquire timeout hợp lý và phản hồi quá tải có thể bảo vệ ứng dụng khỏi việc giữ quá nhiều request không thể xử lý.

Các nguyên tắc hữu ích:

- Đặt giới hạn cho pool và hàng đợi chờ; không tích lũy request vô hạn.
- Dùng deadline tổng cho request và chia ngân sách thời gian cho lấy connection, truy vấn và các bước khác.
- Đặt connect timeout và query/socket timeout để phát hiện sự cố mạng hoặc truy vấn treo.
- Trả connection về pool trong mọi nhánh thực thi, kể cả khi có ngoại lệ hoặc hủy request.
- Chỉ retry thao tác có thể retry an toàn; dùng backoff tăng dần và jitter để tránh nhiều client thử lại cùng lúc.
- Giới hạn số lần retry và tổng thời gian retry; không retry vô hạn khi pool đã hết chỗ.
- Cân nhắc từ chối sớm hoặc giảm tải tính năng ít quan trọng khi hệ thống vượt ngưỡng.

Retry có thể làm sự cố tệ hơn nếu mọi yêu cầu timeout đều lập tức thử lại. Ví dụ, DBMS đang chậm khiến pool đầy; client timeout và gửi yêu cầu mới; số yêu cầu tăng trong khi năng lực phục vụ không tăng. Backoff và jitter phân tán thời điểm thử lại, còn giới hạn retry giữ cho tải không tự khuếch đại.

Timeout cần được thiết kế theo thứ tự hợp lý. Thời gian chờ pool thường phải ngắn hơn deadline tổng của request; query timeout không nên dài hơn thời gian mà ứng dụng còn có thể chờ kết quả hữu ích. Cần phân biệt timeout lấy connection, timeout thiết lập kết nối, timeout thực thi SQL và timeout mạng vì chúng chỉ ra các điểm nghẽn khác nhau.

## 12. Theo dõi và chẩn đoán pool cạn kết nối

Để hiểu sự cố, cần theo dõi đồng thời phía ứng dụng và phía DBMS.

Ở phía ứng dụng, các chỉ số quan trọng gồm:

- Tổng connection, số active/in-use và số idle.
- Số yêu cầu đang chờ connection và độ dài hàng đợi.
- Thời gian lấy connection (acquire wait) ở p50, p95, p99.
- Số lần acquire timeout, lỗi tạo kết nối, connection bị loại bỏ và số lần pool tạo mới.
- Thời gian giữ connection, thời gian giao dịch và thời gian truy vấn.
- Số request đang chạy, số worker thread bận, độ dài queue, bộ nhớ heap và tỷ lệ lỗi.

Ở phía DBMS, cần quan sát:

- Tổng kết nối và số kết nối theo user, database, application hoặc trạng thái.
- Truy vấn đang chạy lâu, phiên idle trong transaction và thời gian chờ khóa.
- CPU, bộ nhớ, I/O, cache hit, độ trễ lưu trữ và hoạt động checkpoint/vacuum hoặc tác vụ nền tương ứng.
- Giới hạn kết nối và số kết nối dự phòng còn lại.
- Số lần từ chối kết nối, lỗi xác thực và timeout mạng.

Với PostgreSQL, có thể bắt đầu bằng các truy vấn chỉ đọc sau:

```sql
SHOW max_connections;

SELECT application_name, usename, state, count(*) AS connections
FROM pg_stat_activity
GROUP BY application_name, usename, state
ORDER BY connections DESC;

SELECT pid,
       application_name,
       state,
       now() - xact_start AS transaction_age,
       wait_event_type,
       wait_event
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
ORDER BY xact_start;
```

Quyền xem đầy đủ thông tin phiên có thể phụ thuộc vai trò DBMS. `pg_stat_activity` cung cấp góc nhìn về phiên và trạng thái; nó không thay thế metric của pool trong ứng dụng. Với MySQL, các lệnh như `SHOW VARIABLES LIKE 'max_connections';` và `SHOW PROCESSLIST;` có thể giúp xem giới hạn và các phiên hiện tại. Tên trạng thái và mức chi tiết khác nhau giữa DBMS.

Một số mẫu chẩn đoán:

| Quan sát | Khả năng cần kiểm tra | Hướng xác minh |
|---|---|---|
| Pool active luôn bằng max, pending tăng, DBMS còn nhàn | Pool quá nhỏ hoặc connection bị giữ lâu | Đo thời gian giữ connection, query và transaction; kiểm tra leak |
| Pool active cao, DBMS CPU/IO/lock wait cao | DBMS đang bão hòa hoặc truy vấn kém hiệu quả | Phân tích query, execution plan, index và lock |
| Pool active thấp nhưng acquire timeout vẫn tăng | Pool không khỏe, kết nối không tạo được hoặc hàng đợi bị giới hạn | Kiểm tra lỗi connect, xác thực, mạng, DNS và pool state |
| Số connection DBMS tăng đột ngột sau scale | Tổng pool của các replica vượt ngân sách | Tính replica tối đa nhân pool size và kiểm tra rollout |
| Nhiều phiên idle in transaction | Ứng dụng giữ transaction mở hoặc quên commit/rollback | Truy vết luồng giao dịch, timeout và mã xử lý lỗi |
| Lỗi tăng sau khi DBMS phục hồi | Client retry đồng loạt hoặc pool tái kết nối cùng lúc | Kiểm tra backoff, jitter, startup ramp và connection lifetime |

## 13. Quy trình xử lý khi pool hoặc DBMS hết kết nối

Khi ứng dụng báo timeout lấy connection hoặc DBMS từ chối kết nối, có thể điều tra theo trình tự:

1. **Xác định lớp phát sinh lỗi:** lỗi xuất hiện ở pool ứng dụng, proxy/pooler, mạng hay DBMS? Đọc thông báo lỗi và metric tương ứng.
2. **Đo mức sử dụng:** so sánh active, idle, pending và max của từng pool; kiểm tra tổng connection theo ứng dụng trên DBMS.
3. **Xác định thời gian giữ:** xem query, transaction và thời gian chờ bên ngoài có đang giữ connection quá lâu không.
4. **Kiểm tra năng lực DBMS:** CPU, RAM, I/O, lock wait, truy vấn chậm và số kết nối hiện tại. Pool đầy có thể là triệu chứng của truy vấn chậm.
5. **Tính ngân sách toàn hệ thống:** nhân pool size với số replica tối đa; cộng worker nền, migration, giám sát và quản trị; so với giới hạn thực tế.
6. **Giảm áp lực trước mắt:** giới hạn request đồng thời, dừng retry bão, giảm tác vụ nền hoặc giảm replica/pool theo kế hoạch an toàn nếu cần.
7. **Sửa nguyên nhân:** tối ưu truy vấn, rút ngắn transaction, sửa leak, đặt queue hữu hạn, điều chỉnh pool hoặc giới hạn DBMS sau khi đo.
8. **Kiểm thử và theo dõi:** chạy tải đại diện, quan sát p95/p99, pool wait, DBMS utilization, lỗi và độ ổn định khi scale hoặc restart.

Không nên phản ứng tự động bằng cách tăng `max_connections` hoặc tăng pool size. Nếu DBMS đã bão hòa CPU, RAM hoặc I/O, thêm kết nối có thể khiến truy vấn chậm hơn và làm sự cố lan rộng. Tăng giới hạn chỉ hợp lý khi đã xác nhận DBMS còn dư năng lực, tổng ngân sách kết nối được tính đúng và tải cần mức đồng thời cao hơn.

## 14. Ví dụ tổng hợp: nhiều replica cùng dùng một DBMS

Giả sử một hệ thống có API chạy 4 replica, mỗi replica có pool tối đa 15 kết nối. Worker nền chạy 2 replica, mỗi replica có pool tối đa 5 kết nối. Công cụ migration cần tối đa 3 kết nối và vận hành cần giữ 5 kết nối dự phòng.

Tổng nhu cầu tối đa theo cấu hình là:

\[
4 \times 15 + 2 \times 5 + 3 + 5 = 73
\]

Nếu DBMS dành ngân sách 80 kết nối cho các thành phần này, cấu hình có 7 kết nối dự phòng trong điều kiện bình thường. Nhưng nếu API autoscale lên 6 replica, tổng nhu cầu trở thành:

\[
6 \times 15 + 2 \times 5 + 3 + 5 = 103
\]

Hệ thống có thể vượt ngân sách khi scale. Các lựa chọn gồm giảm pool tối đa mỗi replica, giới hạn số replica, dùng pooler phù hợp, phân bổ ngân sách theo dịch vụ hoặc tăng năng lực DBMS sau khi kiểm thử. Một lựa chọn cần được đánh giá theo cả độ trễ chờ pool và khả năng chịu tải của DBMS.

Giả sử mỗi API request chỉ cần một transaction DB ngắn, thời gian giữ connection trung bình là 30 ms. Với 200 thao tác DB mỗi giây, nhu cầu đồng thời trung bình theo Little là:

\[
L = 200 \times 0.03 = 6
\]

Nếu pool tổng của API là 90 kết nối nhưng chỉ có khoảng 6 thao tác trung bình đang dùng, nhiều connection có thể nhàn rỗi và chiếm ngân sách của DBMS. Tuy nhiên, nếu thời gian giữ connection tăng lên 300 ms do truy vấn chậm hoặc transaction dài, nhu cầu đồng thời trung bình tăng lên 60 ở cùng tốc độ đến. Điều này cho thấy tối ưu truy vấn và rút ngắn transaction có thể giảm áp lực kết nối hiệu quả hơn việc tăng giới hạn.

## 15. Tự kiểm tra

**Tình huống 1:** Một dịch vụ có 8 replica, mỗi replica cấu hình pool tối đa 25 connection. Nếu triển khai thêm 2 replica trong lúc rollout, số kết nối tối đa của dịch vụ có thể tăng lên bao nhiêu?

**Gợi ý:** 10 replica nhân 25 connection, tức tối đa 250 connection. Cần cộng thêm worker nền và các ứng dụng khác khi tính ngân sách DBMS.

**Tình huống 2:** Pool luôn đầy và yêu cầu chờ lâu, nhưng CPU DBMS thấp. Những nguyên nhân nào nên được kiểm tra trước khi tăng pool?

**Gợi ý:** Kiểm tra connection leak, transaction dài, ứng dụng giữ connection khi chờ dịch vụ ngoài, query chờ khóa hoặc pool bị cấu hình quá nhỏ so với tải. CPU thấp không chứng minh mọi tài nguyên DBMS đều rảnh.

**Tình huống 3:** Sau khi DBMS phục hồi, hàng loạt replica cùng tạo lại kết nối và DBMS tiếp tục quá tải. Cần xem xét điều gì?

**Gợi ý:** Đây có thể là connection storm. Kiểm tra retry, backoff, jitter, giới hạn tốc độ tạo kết nối và cách pool khởi động lại sau sự cố.

**Tình huống 4:** Vì sao tăng `max_connections` đôi khi làm DBMS chậm hơn?

**Gợi ý:** Mỗi kết nối có chi phí quản lý. Nhiều truy vấn đồng thời có thể tranh chấp CPU, RAM, I/O và khóa, làm thời gian truy vấn tăng và kết nối bị giữ lâu hơn.

Khi biết tính tổng ngân sách kết nối, đo thời gian giữ connection, đặt pool và hàng đợi có giới hạn, đồng thời theo dõi cả ứng dụng lẫn DBMS, người học có thể giải thích vì sao một dịch vụ bị cạn connection dù số truy vấn không cao, vì sao autoscaling có thể làm DBMS quá tải và cách điều tiết tải để duy trì hiệu năng, độ tin cậy của hệ thống dữ liệu.
