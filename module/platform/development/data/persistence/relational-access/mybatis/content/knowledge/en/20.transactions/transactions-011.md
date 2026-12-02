# Kết quả chưa rõ khi mất kết nối trong lúc commit

Nếu ứng dụng mất kết nối trong lúc commit, một ngoại lệ ở phía Java không luôn cho biết giao dịch đã được commit hay chưa. Cơ sở dữ liệu có thể đã xác nhận thay đổi nhưng phản hồi bị mất trước khi ứng dụng nhận được.

Đây là trạng thái kết quả chưa rõ, khác với một thất bại đã biết là rollback. Cách xử lý cần kết hợp bảo toàn thông tin lỗi, đóng tài nguyên không còn tin cậy, đối chiếu kết quả trên nguồn dữ liệu có thẩm quyền và cơ chế idempotency để việc thử lại không lặp tác động nghiệp vụ.

## 1. Hai lịch thực thi có cùng biểu hiện phía ứng dụng

### Trường hợp A: COMMIT chưa được thực hiện

```text
Ứng dụng                    Cơ sở dữ liệu
    |                             |
    | Các statement chưa commit   |
    |---------------------------->|
    |                             |
    | Mất kết nối trước khi       |
    | COMMIT được thực hiện       |
    X                             |
```

Giao dịch chưa được xác nhận và sẽ được xử lý theo cơ chế kết thúc kết nối/transaction của hệ quản trị. Ứng dụng vẫn cần xác minh trạng thái phù hợp; nó không quan sát trực tiếp mọi thời điểm phía server.

### Trường hợp B: COMMIT thành công nhưng mất phản hồi

```text
Ứng dụng                    Cơ sở dữ liệu
    | COMMIT                      |
    |---------------------------->|
    |                             | Ghi nhận commit
    |      Phản hồi thành công    |
    |<----------------------------|
    X Phản hồi bị mất             |
```

Ứng dụng có thể nhận lỗi kết nối hoặc timeout, trong khi dữ liệu đã được commit. Nhìn riêng ngoại lệ truyền thông không đủ phân biệt hai lịch này.

Điểm cần nhớ là có một khoảng cách giữa “server đã thực hiện quyết định” và “client đã nhận xác nhận quyết định”.

## 2. Ba loại kết quả nên phân biệt

| Kết quả | Bằng chứng điển hình | Hành vi ứng dụng |
| --- | --- | --- |
| Đã commit | Nhận xác nhận thành công hoặc đối chiếu được kết quả đã commit đúng yêu cầu | Trả kết quả đã xác nhận |
| Thất bại đã biết | Có bằng chứng phù hợp rằng transaction không được commit và đã bị hủy | Xử lý thất bại hoặc thử lại theo chính sách |
| Chưa rõ | Lỗi xảy ra ở ranh giới commit mà chưa biết quyết định phía server | Giữ trạng thái cần đối chiếu, không kết luận tùy tiện |

Không gán mọi ngoại lệ từ `commit()` vào cùng một nhóm. Chẳng hạn, với batch, lỗi có thể phát sinh khi flush các statement trước bước commit thực tế. Một lỗi server xác nhận transaction bị hủy cũng khác với mất kết nối sau khi gửi COMMIT.

Ngược lại, một SQLState biểu diễn lỗi kết nối giúp phân loại vấn đề truyền thông nhưng không tự mã hóa kết luận “đã commit” hoặc “chưa commit”. Cần xét đúng driver, nguyên nhân và giai đoạn thất bại.

## 3. Vì sao rollback sau đó không giải quyết được mọi trường hợp?

Nếu connection vẫn hoạt động và giao dịch chưa commit, rollback có thể hủy phần việc đang chờ. Nhưng nếu COMMIT đã thành công, rollback không làm những thay đổi đó trở lại chưa commit.

Một lời gọi rollback trên connection bị mất cũng có thể thất bại. Mở một connection mới rồi gọi rollback chỉ tác động tới giao dịch của connection mới, không quay lại transaction cũ đã có kết quả ở server.

Vì vậy:

```text
commit ném lỗi
    -> thử cleanup/rollback theo khả năng
    -> không tự suy ra nghiệp vụ chắc chắn chưa xảy ra
```

Một cleanup thành công về tài nguyên cũng không nhất thiết là bằng chứng của trạng thái nghiệp vụ. Cần giữ riêng hai câu hỏi: tài nguyên đã được kết thúc đúng chưa và giao dịch ban đầu đã commit chưa?

## 4. Bảo toàn nguyên nhân lỗi trong mã MyBatis trực tiếp

Một lỗi rollback không nên che mất lỗi commit ban đầu:

```java
public static void commitPreservingFailure(
        org.apache.ibatis.session.SqlSession session) {
    try {
        session.commit();
    } catch (RuntimeException commitFailure) {
        try {
            session.rollback();
        } catch (RuntimeException rollbackFailure) {
            commitFailure.addSuppressed(rollbackFailure);
        }
        throw commitFailure;
    }
}
```

Đây là helper bảo toàn thông tin lỗi cho raw session do ứng dụng quản lý. Nó không phân loại mọi lỗi commit thành kết quả chưa rõ và không chứng minh rollback đã hủy được giao dịch ban đầu.

Session vẫn cần nằm trong `try-with-resources` hoặc một phạm vi đóng phù hợp. Sau lỗi kết nối, không tiếp tục dùng cùng session như một đối tượng còn tin cậy để chạy lại nghiệp vụ hoặc đối chiếu kết quả. Việc phát hiện/loại bỏ connection hỏng còn phải phối hợp với driver và connection pool.

Khi chẩn đoán, giữ nguyên chuỗi nguyên nhân, các ngoại lệ suppressed và giai đoạn đã đi tới. Một thông báo mới chỉ ghi “thất bại” rồi bỏ cause làm mất bằng chứng quan trọng.

## 5. Ví dụ nghiệp vụ: giảm tồn kho và tạo đơn

Giả sử một transaction thực hiện:

```text
Giảm tồn kho 3 sản phẩm
Tạo đơn hàng 9001
Commit
```

Nếu commit ném lỗi do mất phản hồi, tự động chạy lại bằng một mã đơn khác có thể giảm tồn kho thêm 3 và tạo một đơn mới, trong khi đơn 9001 đã được commit ở lần đầu.

Cũng không thể nhìn tồn kho hiện tại rồi suy ra chính xác lần gọi trước có thành công không. Giao dịch khác có thể đã làm thay đổi tồn kho trong thời gian đối chiếu.

Ứng dụng cần một cách định danh yêu cầu nghiệp vụ ổn định để tìm lại kết quả và để thử lại có kiểm soát.

## 6. Request idempotency phải được lưu cùng transaction

Một mô hình tối thiểu là có bản ghi đánh dấu yêu cầu và kết quả:

```text
request_execution
    request_id       khóa duy nhất
    payload_hash     dấu vân tay của nội dung nghiệp vụ
    order_id         mã đơn kết quả
```

Khóa cần có phạm vi phù hợp với caller/tenant của ứng dụng; việc tra cứu phải kiểm tra đúng quyền và chủ thể tương ứng. Có thể dùng khóa ghép theo phạm vi nếu hệ thống định danh như vậy.

Một transaction có thể thực hiện:

```text
1. Chiếm request_id bằng insert có ràng buộc duy nhất.
2. Giảm tồn kho bằng điều kiện nguyên tử.
3. Tạo đơn hàng.
4. Chỉ commit nếu toàn bộ phần việc hoàn tất.
```

Bản ghi yêu cầu và dữ liệu nghiệp vụ phải cùng transaction trên các tài nguyên có bảo đảm nguyên tử tương ứng. Nếu lưu marker ở một transaction riêng, marker có thể tồn tại dù đơn chưa được tạo hoặc đơn đã có nhưng marker chưa được lưu.

Khi chỉ commit sau khi hoàn tất, một marker đã commit có thể là bằng chứng cho kết quả của toàn bộ đơn vị công việc. Một marker đang chưa commit không phải bằng chứng đã hoàn tất mà các transaction khác được phép dựa vào.

`payload_hash` cần được tạo từ biểu diễn nghiệp vụ ổn định, chuẩn hóa phù hợp. Không dùng một `hashCode()` Java tạm thời làm hợp đồng đối chiếu lâu dài. Cùng một request id với nội dung khác phải được phát hiện và từ chối thay vì âm thầm trả kết quả của yêu cầu cũ.

## 7. Đối chiếu trên nguồn dữ liệu có thẩm quyền

Sau lỗi chưa rõ, dùng một session/transaction mới để tìm kết quả theo request id hoặc khóa nghiệp vụ ổn định.

Một query minh họa:

```sql
SELECT request_id, payload_hash, order_id
FROM request_execution
WHERE request_id = #{requestId}
```

Cần xét những điều kiện sau:

| Điều kiện | Vì sao cần |
| --- | --- |
| Đọc đúng primary/nguồn có thẩm quyền | Replica lag có thể làm một kết quả đã commit trông như chưa có |
| Transaction đọc mới với mức nhất quán phù hợp | Snapshot cũ có thể không thấy commit mới |
| Kiểm soát cache ứng dụng/MyBatis | Cache cũ có thể che trạng thái thật |
| Đối chiếu nội dung và chủ thể | Không nhầm một key tái sử dụng với cùng yêu cầu |
| Kiểm tra dữ liệu kết quả liên quan | Marker phải thuộc hợp đồng đã thiết kế, không chỉ là một dòng bất kỳ |

Tìm thấy marker đã commit với nội dung phù hợp cho phép trả lại kết quả đã xác nhận của lần gọi trước, theo bảo đảm nguyên tử của mô hình.

Không tìm thấy marker trong một lần đọc chưa chắc chứng minh giao dịch cũ sẽ không commit. Nó có thể còn đang kết thúc, hoặc bước đọc đang bị ảnh hưởng bởi snapshot/định tuyến chưa đúng. Vì vậy, không đổi sang request id mới chỉ vì lần đối chiếu đầu tiên trả rỗng.

## 8. Thử lại bằng cùng khóa và để ràng buộc phân xử

Một workflow tổng quát có thể là:

```text
Nhận request_id và nội dung
    -> Tìm kết quả đã xác nhận nếu có
    -> Nếu chưa có, thực hiện trong transaction với cùng request_id
    -> Unique constraint phân xử các lần thực hiện trùng
    -> Nếu gặp trùng đúng request_id, kết thúc lần thử hiện tại
       rồi đọc kết quả đã có bằng transaction phù hợp
```

Nếu transaction ban đầu còn hoạt động, một lần insert cùng khóa có thể phải chờ kết quả khóa/giao dịch đó. Khi giao dịch trước commit hoặc rollback, cơ sở dữ liệu giúp phân xử quyền thực hiện theo ràng buộc duy nhất.

Đây là lý do không được bỏ ràng buộc duy nhất rồi chỉ dựa vào một SELECT kiểm tra trước. Hai request có thể cùng không thấy bản ghi và cùng bắt đầu thao tác nếu không có bảo vệ tại DB.

Không coi mọi lỗi trùng khóa là “yêu cầu này đã thành công”. Chỉ một lỗi được xác định đúng là trùng khóa request tương ứng mới tham gia nhánh đối chiếu đó. Một ràng buộc duy nhất khác bị vi phạm có thể là lỗi nghiệp vụ hoàn toàn khác.

Sau một lỗi constraint, không mặc định transaction hiện tại vẫn cho phép SELECT bình thường. Một số hệ quản trị đánh dấu transaction lỗi; cần rollback/kết thúc lần thử rồi đọc lại trong một phạm vi mới thích hợp.

## 9. Những điều một lần retry phải giữ nguyên

| Thành phần | Quy tắc |
| --- | --- |
| Request id | Giữ cùng id cho cùng một ý định nghiệp vụ |
| Nội dung | Đối chiếu bằng fingerprint/các trường chuẩn hóa phù hợp |
| Phạm vi chủ thể | Giữ đúng tenant/caller và kiểm tra quyền |
| Ranh giới transaction | Mỗi lần thử cần transaction mới, không dùng transaction đã lỗi |
| Điều kiện DB | Vẫn dựa vào unique constraint và các điều kiện dữ liệu cần thiết |
| Kết quả trả | Lần trùng trả lại kết quả đã xác nhận, không tạo tác động mới |

Retry phải có giới hạn và cơ chế chờ phù hợp với tải hệ thống. Khi chưa liên hệ được nguồn dữ liệu để đối chiếu, có thể giữ trạng thái `PENDING` hoặc `UNKNOWN` theo API thay vì khẳng định thất bại vĩnh viễn.

Một kết quả cần xử lý tiếp có thể được đặt vào quy trình đối soát có lưu trạng thái. Không bắt người dùng tạo một yêu cầu mới với key mới chỉ để thoát khỏi trạng thái chưa rõ, vì điều đó làm mất cơ chế chống lặp.

## 10. Khóa sinh tự động không chứng minh commit

MyBatis có thể gán generated key vào đối tượng Java trước khi transaction được commit. Sau một lỗi commit, việc `order.getId()` có giá trị không chứng minh dòng đã được lưu bền vững.

Tương tự, việc ứng dụng đã đọc lại bản ghi trong chính transaction trước commit chỉ chứng minh transaction đó đã quan sát thay đổi của mình. Nó không giải quyết được chuyện quyết định commit sau đó có hoàn tất hay không.

Một khóa sinh ra có thể hỗ trợ tra cứu, nhưng request id ổn định vẫn hữu ích để liên kết đúng ý định của caller, đặc biệt khi phản hồi chứa mã kết quả chưa kịp đến caller.

Không dùng `MAX(id)`, số lượng dòng hoặc biến động tổng số dư làm bằng chứng duy nhất của một yêu cầu cụ thể. Các chỉ số đó có thể bị thay đổi bởi công việc khác.

## 11. Lưu ý khi Spring thực hiện commit

Với `@Transactional`, commit thường được transaction interceptor thực hiện sau khi thân service method trả về bình thường. Một khối catch chỉ nằm trong thân method có thể không bắt được lỗi commit xảy ra sau thời điểm đó.

Luồng cần được hình dung là:

```text
Caller
    -> Transaction proxy bắt đầu transaction
    -> Thân service chạy các mapper call
    -> Thân service trả kết quả tạm thời
    -> Proxy commit
    -> Caller nhận kết quả hoặc lỗi commit
```

Ranh giới xử lý kết quả chưa rõ có thể cần nằm ở coordinator/caller bên ngoài lời gọi service qua proxy. Một cơ chế retry cũng phải bảo đảm mỗi lần thử đi vào transaction mới; không lặp SQL bên trong một transaction đã bị đánh dấu rollback-only rồi kỳ vọng nó trở lại bình thường.

Thứ tự kết hợp proxy retry và transaction cần được kiểm tra trong cấu hình thực tế. Chỉ đặt hai annotation không tự chứng minh các lần thử có đúng phạm vi mong muốn.

## 12. Thông báo và tác động bên ngoài transaction

Nếu nghiệp vụ còn gọi hệ thống khác, lỗi commit chưa rõ làm việc chạy lại càng cần kỷ luật định danh. Transaction DB không tự rollback một thông báo hoặc yêu cầu mạng đã được bên kia xử lý.

Một outbox được ghi cùng transaction có thể giúp đối chiếu rằng ý định phát sự kiện đã được commit cùng đơn hàng. Worker phát sự kiện vẫn cần cơ chế retry và chống xử lý trùng ở ranh giới phù hợp.

Không gửi lại mọi tác động ngoài DB chỉ vì phía gọi nhận ngoại lệ commit. Cần xác định trạng thái của đơn vị công việc và hợp đồng idempotency của từng hệ thống liên quan.

## 13. Bằng chứng cần giữ khi xảy ra sự cố

Các thông tin hữu ích gồm:

- Request id, phạm vi nghiệp vụ và định danh kết quả dự kiến nếu đã có.
- Giai đoạn cuối cùng đã quan sát: trước commit, đã bắt đầu gọi commit, hay commit đã trả về.
- Loại lỗi, SQLState/vendor information phù hợp và chuỗi nguyên nhân.
- Thời gian, instance ứng dụng và thông tin đối chiếu transaction nếu môi trường cung cấp.
- Trạng thái đối soát và kết quả đọc xác nhận từ nguồn có thẩm quyền.

“Đã gọi commit” trong log chỉ chứng minh ứng dụng đã tới một dòng mã, không chứng minh cơ sở dữ liệu đã xác nhận. Một log sau khi `commit()` trả bình thường có giá trị khác, nhưng API vẫn cần định danh để xử lý trường hợp caller không nhận phản hồi.

Giữ dữ liệu chẩn đoán vừa đủ theo quy ước ứng dụng; không cần ghi toàn bộ nội dung nhạy cảm để có khả năng liên kết một yêu cầu.

## 14. Kiểm thử trạng thái chưa rõ

Một test chỉ mock `commit()` ném lỗi trước khi có commit thật chưa kiểm tra được nhánh “server đã commit nhưng client tưởng lỗi”. Cần bao phủ cả hai phía của ranh giới:

| Tình huống | Điều cần xác nhận |
| --- | --- |
| Giao dịch chưa commit và bị hủy | Lần thử cùng key có thể thực hiện đúng sau khi đối chiếu/phân xử |
| DB đã commit nhưng ứng dụng nhận lỗi mô phỏng mất xác nhận | Lần gọi lại cùng key trả kết quả cũ, không giảm tồn kho lần hai |
| Transaction cũ còn đang kết thúc | Không coi một lần đọc rỗng là bằng chứng đủ để tạo key mới |
| Hai lần retry cùng key đồng thời | Có một kết quả nghiệp vụ được xác nhận theo ràng buộc |
| Cùng key nhưng nội dung khác | Bị từ chối theo hợp đồng |
| Đọc qua replica/cache cũ | Không dùng kết quả đó để kết luận rollback |
| Rollback cleanup cũng lỗi | Lỗi commit gốc vẫn được giữ cùng lỗi suppressed |

Có thể dùng fault injection hoặc môi trường mạng thử nghiệm để gây gián đoạn quanh thời điểm commit. Một mô phỏng ném lỗi sau khi DB đã commit cũng hữu ích để kiểm tra workflow nghiệp vụ xử lý kết quả mơ hồ, nhưng không thay thế mọi kiểm thử hành vi driver/mạng thực tế.

Kết quả quan trọng cần kiểm tra là số tác động nghiệp vụ, không chỉ số lần service được gọi hoặc số ngoại lệ xuất hiện.

## 15. Quy trình xử lý ở ranh giới commit

1. Xác định lỗi có làm kết quả commit chưa rõ hay có bằng chứng thất bại rõ ràng.
2. Bảo toàn lỗi gốc và đóng session/connection theo cơ chế quản lý tài nguyên.
3. Không tiếp tục dùng session lỗi để thực hiện lại nghiệp vụ.
4. Đối chiếu bằng request id trên nguồn dữ liệu có thẩm quyền, với transaction đọc phù hợp.
5. Nếu kết quả đã xác nhận và nội dung khớp, trả lại kết quả đó.
6. Nếu cần thử lại, giữ cùng key và sử dụng transaction mới cùng ràng buộc chống trùng.
7. Nếu vẫn chưa xác nhận được, giữ trạng thái cần xử lý tiếp và lịch sử đối soát thay vì khẳng định tùy tiện.

Mất kết nối lúc commit là một vấn đề về thông tin của caller, không chỉ là một exception cần bắt. Thiết kế định danh yêu cầu và kết quả cùng ranh giới transaction giúp ứng dụng phục hồi mà không phải đoán xem nghiệp vụ đã xảy ra hay chưa.