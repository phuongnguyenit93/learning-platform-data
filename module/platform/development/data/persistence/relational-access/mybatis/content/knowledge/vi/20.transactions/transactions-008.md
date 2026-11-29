# Lựa chọn phạm vi giao dịch theo thao tác nghiệp vụ

Phạm vi giao dịch nên bao quanh những thay đổi dữ liệu phải cùng thành công hoặc cùng thất bại theo nghiệp vụ. Ranh giới này thường nằm tại một thao tác dịch vụ, nơi có đủ ngữ cảnh để phối hợp nhiều mapper call, thay vì được quyết định riêng bởi từng câu SQL.

Một giao dịch quá hẹp có thể lưu trạng thái dang dở. Một giao dịch quá rộng có thể giữ connection, snapshot hoặc khóa lâu hơn cần thiết. Mục tiêu là xác định đúng đơn vị nguyên tử, rồi giữ phần công việc trong cơ sở dữ liệu tập trung quanh đơn vị đó.

## 1. Bắt đầu từ điều kiện phải luôn đúng

Giả sử hệ thống đăng ký một buổi học có giới hạn chỗ. Một lần đăng ký thành công cần:

1. Giảm số chỗ còn lại của buổi học.
2. Tạo đăng ký cho học viên.

Điều kiện cần giữ là:

```text
Có đăng ký được xác nhận
    <-> Phần giữ chỗ tương ứng đã được ghi nhận thành công.
```

Nếu tạo đăng ký thất bại, hệ thống không được giữ việc giảm chỗ. Nếu hết chỗ, hệ thống không được tạo đăng ký xác nhận.

Hai thay đổi này thuộc cùng một đơn vị nguyên tử. Việc chúng nằm ở hai bảng hoặc hai phương thức mapper không phải lý do để chia thành hai transaction.

Ngược lại, việc tạo một file thống kê sau đó hoặc gửi thông báo xác nhận không mặc nhiên có cùng khả năng rollback với transaction cơ sở dữ liệu. Cần phân loại từng phần việc theo bảo đảm nghiệp vụ thực sự cần.

## 2. Những câu hỏi để xác định ranh giới

| Câu hỏi | Ý nghĩa đối với thiết kế |
| --- | --- |
| Nếu bước sau thất bại, bước trước có được phép tồn tại không? | Nếu không, chúng cần một cơ chế nguyên tử chung phù hợp |
| Các thay đổi dùng cùng tài nguyên giao dịch không? | Một local transaction không tự bao phủ các kết nối độc lập hoặc hệ thống khác |
| Điều kiện nào phải được kiểm tra trên trạng thái hiện tại? | Đặt trong luồng dữ liệu có kiểm soát đồng thời hoặc dựa vào ràng buộc DB |
| Phần việc nào chỉ là tính toán hoặc kiểm tra định dạng? | Có thể làm trước để rút ngắn thời gian giữ transaction |
| Có cho phép hoàn tất từng phần không? | Quyết định một transaction lớn hay nhiều đơn vị độc lập |
| Tác vụ nào diễn ra sau commit? | Cần hợp đồng lỗi/retry riêng cho phần đó |

Ranh giới không nên xuất phát từ thói quen “một mapper method một transaction” hoặc “một request HTTP một transaction”. Hai cách đó có thể tình cờ đúng, nhưng không thay việc phân tích điều kiện nghiệp vụ.

## 3. Mapper cho thao tác giữ chỗ và tạo đăng ký

Giả sử bảng `course_session` có `id`, `remaining_seats`; bảng `enrollment` có `id`, `student_id`, `course_session_id`, `status`. Cơ sở dữ liệu có ràng buộc phù hợp, bao gồm tính duy nhất của một đăng ký theo học viên và buổi học nếu nghiệp vụ yêu cầu.

```java
package example.persistence;

import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Update;

public interface EnrollmentMapper {

    @Update("UPDATE course_session "
            + "SET remaining_seats = remaining_seats - 1 "
            + "WHERE id = #{sessionId} AND remaining_seats > 0")
    int reserveSeat(@Param("sessionId") long sessionId);

    @Insert("INSERT INTO enrollment "
            + "(id, student_id, course_session_id, status) "
            + "VALUES (#{enrollmentId}, #{studentId}, #{sessionId}, 'CONFIRMED')")
    int insertEnrollment(
            @Param("enrollmentId") long enrollmentId,
            @Param("studentId") long studentId,
            @Param("sessionId") long sessionId);
}
```

`remaining_seats > 0` nằm trong chính statement giảm chỗ. Điều kiện này giúp thao tác kiểm tra và giảm chỗ diễn ra nguyên tử ở cấp câu lệnh theo cơ chế cơ sở dữ liệu.

Ràng buộc duy nhất trong DB bảo vệ trường hợp hai yêu cầu đồng thời cùng đăng ký một học viên. Chỉ đặt hai câu lệnh trong transaction không tự làm mọi điều kiện cạnh tranh trở nên đúng; vẫn cần cấu trúc SQL và ràng buộc phù hợp.

## 4. Ranh giới ở service khi dùng Spring

```java
package example.service;

import example.persistence.EnrollmentMapper;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class EnrollmentService {
    private final EnrollmentMapper mapper;

    public EnrollmentService(EnrollmentMapper mapper) {
        this.mapper = mapper;
    }

    @Transactional
    public void enroll(long enrollmentId, long studentId, long sessionId) {
        if (mapper.reserveSeat(sessionId) != 1) {
            throw new IllegalStateException(
                    "Session does not exist or has no remaining seat");
        }

        if (mapper.insertEnrollment(enrollmentId, studentId, sessionId) != 1) {
            throw new IllegalStateException("Enrollment was not created");
        }
    }
}
```

Ví dụ giả định mapper đã được đăng ký, transaction manager và MyBatis dùng data source phù hợp, các bảng hỗ trợ giao dịch và lời gọi đi qua proxy transaction của Spring. Cách kiểm tra số dòng áp dụng cho executor thực thi thông thường.

Nếu insert vi phạm ràng buộc duy nhất và ném lỗi runtime qua MyBatis, transaction phải rollback theo cấu hình đang dùng; phần giảm chỗ trước đó không được lưu riêng.

Service có đủ ngữ cảnh để biết hai mapper call là một thao tác. Mapper tập trung vào SQL và kiểu dữ liệu, không tự mở một transaction độc lập cho mỗi phần của thao tác này.

## 5. Cùng ranh giới với MyBatis trực tiếp

Khi không dùng Spring quản lý transaction, có thể giữ một raw session cho toàn bộ thao tác:

```java
public void enroll(
        org.apache.ibatis.session.SqlSessionFactory factory,
        long enrollmentId,
        long studentId,
        long sessionId) {
    try (org.apache.ibatis.session.SqlSession session = factory.openSession(false)) {
        try {
            EnrollmentMapper mapper = session.getMapper(EnrollmentMapper.class);

            if (mapper.reserveSeat(sessionId) != 1) {
                throw new IllegalStateException("No seat is available");
            }
            if (mapper.insertEnrollment(enrollmentId, studentId, sessionId) != 1) {
                throw new IllegalStateException("Enrollment was not created");
            }

            session.commit();
        } catch (RuntimeException exception) {
            session.rollback();
            throw exception;
        }
    }
}
```

Đoạn method giả định dùng cơ chế transaction JDBC phù hợp và có import `EnrollmentMapper`. Auto-commit false giữ các thay đổi chờ một quyết định commit chung.

Không để `reserveSeat` mở một session riêng và commit, rồi `insertEnrollment` mở session khác. Một method bên ngoài gọi hai helper đó liên tiếp không làm các commit riêng trở lại thành một giao dịch.

## 6. Phạm vi quá hẹp tạo trạng thái dang dở

Mẫu sai:

```text
Transaction A:
    Giảm chỗ
    Commit

Transaction B:
    Tạo đăng ký
    Lỗi
    Rollback
```

Kết quả là buổi học mất một chỗ nhưng không có đăng ký mới. Rollback B không hủy được A đã commit.

Các cách vô tình tạo phạm vi hẹp gồm:

| Cách tổ chức | Nguy cơ |
| --- | --- |
| Raw session bật auto-commit | Mỗi statement có ranh giới tự động riêng |
| Mỗi repository/helper tự commit | Service không còn điều khiển được tính nguyên tử chung |
| Một bước dùng `REQUIRES_NEW` không phù hợp | Bước đó có thể commit dù nghiệp vụ ngoài rollback |
| Một bước chạy ở worker khác | Không tự tham gia transaction của luồng gọi |
| Một bước dùng connection/data source khác | Không mặc nhiên thuộc cùng local transaction |

Cần đánh giá ranh giới thực tế, không chỉ nhìn hai câu lệnh có cùng nằm trong một phương thức Java hay không.

## 7. Phạm vi quá rộng giữ tài nguyên lâu

Một request có thể gồm:

```text
Parse dữ liệu
    -> Kiểm tra định dạng
    -> Gọi dịch vụ ngoài
    -> Giữ chỗ và tạo đăng ký
    -> Tạo tài liệu lớn
    -> Gửi thông báo
```

Không phải mọi bước đều cần nằm trong transaction DB giữ chỗ. Nếu đặt tất cả vào một method transaction dài, ứng dụng có thể giữ connection và các tài nguyên giao dịch trong khi chờ mạng hoặc thực hiện tính toán nặng.

Một cách tổ chức rõ hơn:

1. Trước transaction: kiểm tra định dạng và chuẩn bị dữ liệu thuần tính toán.
2. Trong transaction: xác nhận những điều kiện phụ thuộc dữ liệu hiện tại và ghi các thay đổi bắt buộc cùng nhau.
3. Sau transaction: thực hiện phần việc có hợp đồng hoàn tất/retry riêng.

Không chuyển ra ngoài transaction những kiểm tra dữ liệu mà tính đúng đắn phụ thuộc vào việc không bị thay đổi xen kẽ, rồi coi kết quả kiểm tra trước là vẫn hợp lệ. Ví dụ, đọc “còn một chỗ” trước transaction không bảo đảm còn chỗ khi câu insert chạy. Điều kiện cuối cùng phải được bảo vệ bằng SQL, khóa hoặc ràng buộc phù hợp.

## 8. Side effect ngoài DB cần hợp đồng riêng

Nếu gửi xác nhận rồi mới commit, người dùng có thể nhận thông báo cho một đăng ký cuối cùng bị rollback. Nếu commit rồi gửi nhưng việc gửi thất bại, đăng ký vẫn tồn tại dù thông báo chưa hoàn tất.

Một transaction cơ sở dữ liệu không tự rollback một yêu cầu mạng đã hoàn thành. Không thể giải quyết điều này chỉ bằng cách kéo dài `@Transactional` quanh lời gọi bên ngoài.

Khi việc phát thông báo phải đáng tin cậy, có thể lưu một bản ghi outbox cùng transaction với đăng ký:

```text
Transaction đăng ký:
    Giảm chỗ
    Tạo enrollment
    Ghi ý định phát sự kiện vào outbox
    Commit

Worker:
    Đọc outbox
    Thực hiện phát sự kiện
    Theo dõi trạng thái / retry
```

Tính nguyên tử ở đây là đăng ký và ý định phát sự kiện cùng được lưu. Worker vẫn cần chính sách retry và xử lý trùng; outbox không mặc nhiên làm hệ thống bên ngoài thực hiện đúng một lần.

Nếu chỉ dùng một callback sau commit mà không có ý định được lưu bền vững, vẫn cần hiểu chuyện gì xảy ra khi process dừng trước khi callback hoàn tất. Chọn cơ chế theo yêu cầu nghiệp vụ thực tế.

## 9. Propagation ảnh hưởng phạm vi như thế nào?

Trong Spring, các chế độ propagation giúp quy định cách một lời gọi tham gia hoặc tạo transaction:

| Chế độ | Ý nghĩa thường gặp | Điểm cần cân nhắc |
| --- | --- | --- |
| `REQUIRED` | Tham gia transaction hiện có hoặc tạo mới nếu chưa có | Các phần tham gia không có commit độc lập với transaction chung |
| `REQUIRES_NEW` | Tạo transaction độc lập, tạm ngưng transaction ngoài theo cơ chế quản lý | Có thể commit dù phần ngoài rollback; có thể cần thêm connection |
| `NESTED` | Có thể dùng savepoint trong transaction hiện có khi manager/tài nguyên hỗ trợ | Không phải một commit độc lập; phụ thuộc khả năng hỗ trợ |

Đối với hai bước giữ chỗ và tạo đăng ký cần nguyên tử, tách một bước thành `REQUIRES_NEW` thường phá vỡ yêu cầu đó.

Một log bắt buộc tồn tại ngay cả khi nghiệp vụ chính thất bại có thể có hợp đồng transaction khác. Tuy nhiên, quyết định này phải xuất phát từ yêu cầu lưu log và quan hệ dữ liệu; không dùng `REQUIRES_NEW` như cách mặc định để tránh lỗi rollback ở mọi nơi.

Trong chế độ proxy thông thường, một method gọi nội bộ một method khác trên cùng instance không tự bảo đảm annotation transaction ở method được gọi có hiệu lực như khi đi qua proxy. Kiểm thử phải xác nhận hành vi thực tế của luồng gọi.

## 10. Ngoại lệ và kết quả nghiệp vụ quyết định rollback

Một thao tác có thể thất bại mà không có SQL exception. `reserveSeat` trả `0` dòng là một ví dụ. Service cần biến kết quả đó thành một kết thúc nghiệp vụ phù hợp và không tiếp tục tạo đăng ký.

Nếu bắt lỗi rồi trả thành công hoặc một giá trị bình thường, transaction manager có thể không nhận tín hiệu rollback như người viết mong muốn. Với Spring mặc định, ngoại lệ runtime và checked exception còn có quy tắc rollback khác nhau; cần cấu hình đúng khi checked exception biểu diễn thất bại cần hủy transaction.

Không thêm một khối catch chỉ để ghi log rồi tiếp tục commit phần dữ liệu trước đó. Nếu API cần trả một đối tượng kết quả thay vì ném ngoại lệ, cơ chế đánh dấu/kết thúc transaction phải được thiết kế rõ tương ứng.

Phạm vi transaction không kết thúc ở một chỗ “không có ngoại lệ”; nó kết thúc khi ứng dụng đã xác nhận mọi điều kiện cần thiết để lưu cả đơn vị công việc.

## 11. Nhiều thao tác đọc có cần một transaction không?

Với một SELECT đơn lẻ, phạm vi yêu cầu có thể nhỏ. Với báo cáo gồm nhiều SELECT cần phản ánh một trạng thái nhất quán, nên đánh giá giao dịch và isolation cho toàn bộ tập đọc.

Tuy nhiên, chỉ đặt nhiều SELECT vào một transaction không tự cho chúng cùng snapshot ở mọi mức isolation. Cache MyBatis còn có thể làm một số lần đọc không tới cơ sở dữ liệu.

Cần xác định trước báo cáo có chấp nhận trạng thái thay đổi trong lúc chạy hay không, rồi chọn scope và mức nhất quán phù hợp. `readOnly` thể hiện ý định đọc theo cơ chế transaction manager; nó không thay thế isolation hoặc hợp đồng dữ liệu của báo cáo.

Không mở transaction dài qua nhiều lần người dùng tương tác với giao diện chỉ để giữ một đối tượng “đang chỉnh sửa”. Thay vào đó, thường cần kiểm soát phiên bản hoặc kiểm tra xung đột tại thời điểm lưu.

## 12. Tác vụ lớn: một transaction hay chia lô?

Một tác vụ import một triệu dòng đặt ra câu hỏi nghiệp vụ: có cho phép một phần hoàn tất hay không?

| Yêu cầu | Hướng tổ chức cần cân nhắc |
| --- | --- |
| Mỗi bản ghi độc lập, cho phép lỗi từng phần | Transaction theo bản ghi hoặc lô hợp lý, có trạng thái kết quả |
| Mỗi nhóm dữ liệu phải cùng thành công | Transaction theo nhóm nghiệp vụ |
| Toàn bộ dữ liệu chỉ được công bố khi hợp lệ | Có thể dùng vùng staging và một bước kích hoạt/công bố có kiểm soát |
| Tất cả thay đổi trực tiếp phải nguyên tử | Cần một thiết kế transaction đáp ứng yêu cầu, đồng thời đánh giá chi phí và giới hạn |

Không tự chia nhỏ rồi commit từng lô nếu người dùng yêu cầu “tất cả hoặc không gì” mà chưa có cơ chế giữ đúng ý nghĩa công bố. Chia lô thay đổi hợp đồng rollback.

Ngược lại, một transaction rất lớn có thể giữ khóa/tài nguyên lâu và tốn chi phí rollback. Thiết kế staging có thể tách phần nhập vật lý khỏi thời điểm dữ liệu trở thành trạng thái nghiệp vụ được công bố, nhưng cần các quy tắc trạng thái và dọn dữ liệu rõ ràng.

`ExecutorType.BATCH` là cách tổ chức thực thi câu lệnh, không tự quyết định đơn vị nghiệp vụ. Flush batch không đồng nghĩa commit; commit từng batch cũng không còn là một transaction nguyên tử cho toàn bộ tác vụ.

## 13. Nhiều data source và các bước chạy song song

Một local transaction thông thường quản lý tài nguyên mà transaction manager được cấu hình cho nó. Hai data source hoặc hai transaction độc lập không tự cùng rollback chỉ vì xuất hiện dưới một annotation ở method ngoài.

Nếu nghiệp vụ vượt nhiều tài nguyên, cần chọn một mô hình phối hợp phù hợp, chẳng hạn transaction phân tán khi môi trường hỗ trợ hoặc một workflow có bước bù và trạng thái rõ ràng. Bước bù là một hành động nghiệp vụ mới, không phải khả năng quay thời gian của rollback trên mọi hệ thống.

Tương tự, nhiều worker mỗi người mở một session riêng tạo nhiều đơn vị độc lập. Đợi tất cả future hoàn tất không ghép các commit của chúng thành một commit chung.

Có thể song song hóa tính toán trước khi ghi, nhưng không chia sẻ một raw `SqlSession` giữa worker để cố giữ “cùng transaction”. Raw session không an toàn cho nhiều luồng dùng chung và quyền sở hữu connection/commit sẽ trở nên không rõ ràng.

## 14. Giảm thời gian transaction mà vẫn giữ đúng nghiệp vụ

Những cách thường có ích:

- Kiểm tra định dạng, parse dữ liệu và tính toán thuần trước khi mở phần truy cập dữ liệu cần nguyên tử.
- Dùng câu SQL nguyên tử và ràng buộc DB để bảo vệ các điều kiện cạnh tranh.
- Chỉ lấy và khóa những dữ liệu cần cho quyết định hiện tại.
- Tránh chờ dịch vụ ngoài trong lúc đang giữ transaction nếu không có lý do nghiệp vụ cụ thể.
- Khi retry là cần thiết, retry toàn bộ đơn vị công việc với định danh phù hợp.

Không rút ngắn bằng cách commit sớm phần bắt buộc phải cùng rollback. Đó là thay đổi tính đúng đắn, không chỉ tối ưu thời gian giữ connection.

Cũng không giả định mọi lỗi kết nối lúc commit nghĩa là không có dữ liệu nào được lưu. Thiết kế idempotency và đối chiếu kết quả có thể cần thiết để xử lý yêu cầu lặp sau những kết quả commit chưa rõ với caller.

## 15. Kiểm thử ranh giới transaction

Với ví dụ đăng ký, nên có các kiểm thử tích hợp:

| Tình huống | Điều cần xác nhận |
| --- | --- |
| Giữ chỗ và insert đều thành công | Có đăng ký và số chỗ giảm đúng một |
| Hết chỗ | Không có đăng ký mới |
| Insert lỗi sau khi đã giảm chỗ | Số chỗ được phục hồi nhờ rollback |
| Đăng ký trùng | Ràng buộc được giữ và không mất thêm chỗ |
| Hai yêu cầu tranh chỗ cuối | Không tạo quá số đăng ký hợp lệ cho phép |
| Worker thông báo thất bại | Trạng thái DB và outbox tuân theo hợp đồng đã chọn |
| Có propagation lồng nhau | Commit/rollback độc lập hoặc chung đúng như thiết kế |

Đọc kết quả đã lưu bằng một session/transaction khác khi phù hợp để tránh chỉ quan sát local cache. Với Spring, đi qua service proxy thật; gọi trực tiếp một object tự `new` không xác minh được annotation transaction.

Một đơn vị nghiệp vụ đúng ranh giới phải có kết quả rõ cả khi thành công lẫn khi lỗi xuất hiện giữa các bước. Giữ những thay đổi bắt buộc nguyên tử trong cùng phạm vi, tách phần việc có hợp đồng độc lập và kiểm thử tại các điểm thất bại đó để bảo đảm transaction phản ánh đúng nghiệp vụ.