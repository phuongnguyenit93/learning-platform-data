# Lease, thời hạn khóa và fencing token khi quyền sở hữu thay đổi

Trong hệ thống phân tán, nhiều tiến trình có thể cùng muốn thao tác trên một tài nguyên dùng chung: ghi một tệp, cập nhật một bản ghi, chạy một tác vụ định kỳ hoặc giữ vai trò leader. Một khóa (lock) giúp các tiến trình phối hợp quyền truy cập. Tuy nhiên, nếu tiến trình đang giữ khóa bị treo, mất kết nối hoặc bị dừng quá lâu, hệ thống cần cách thu hồi quyền để công việc tiếp tục.

**Lease** là quyền sở hữu có thời hạn. Bên cấp lease cho phép một tiến trình giữ quyền trong một khoảng thời gian; tiến trình phải gia hạn trước khi lease hết hạn. Khi lease hết hạn, hệ thống có thể cấp quyền cho bên khác mà không cần chờ chủ cũ gửi lệnh mở khóa.

Thời hạn tự hết giúp phục hồi sau lỗi, nhưng cũng tạo ra một tình huống nguy hiểm: chủ cũ có thể chỉ bị tạm dừng hoặc mất liên lạc, chứ chưa thực sự dừng. Khi hoạt động trở lại, nó vẫn có thể gửi thao tác ghi dù một chủ mới đã nhận lease. **Fencing token** giải quyết tình huống này bằng cách gắn mỗi lần cấp quyền một số thế hệ tăng dần, rồi yêu cầu tài nguyên đích từ chối thao tác đến từ thế hệ cũ.

## 1. Vì sao khóa thông thường chưa đủ?

Trong một tiến trình, mutex có thể bảo vệ vùng dữ liệu dùng chung giữa các luồng. Khi tiến trình giữ mutex kết thúc, hệ điều hành giải phóng tài nguyên của tiến trình. Nhưng trong hệ thống phân tán, khóa thường được quản lý qua mạng bởi một dịch vụ phối hợp. Dịch vụ đó không thể luôn biết chắc tiến trình giữ khóa còn chạy hay đã chết.

Hãy xét một dịch vụ tạo báo cáo dùng chung:

- Worker A nhận quyền cập nhật báo cáo.
- A bị pause lâu do máy thiếu tài nguyên hoặc runtime dừng để thu gom bộ nhớ.
- A không gửi heartbeat/gia hạn trong thời hạn quy định.
- Dịch vụ khóa xem lease đã hết hạn và cấp quyền cho worker B.
- B bắt đầu cập nhật báo cáo.
- A tiếp tục chạy và gửi lệnh ghi cũ.

Từ góc nhìn của A, nó có thể vẫn nghĩ mình là chủ sở hữu. Từ góc nhìn của dịch vụ khóa, quyền của A đã hết. Nếu kho dữ liệu chỉ tin vào việc client tự kiểm tra lease, thao tác cũ của A vẫn có thể ghi đè dữ liệu của B.

Đây là vấn đề **stale owner**: chủ sở hữu cũ đã lỗi thời nhưng vẫn còn khả năng thực hiện thao tác.

## 2. Lease và TTL hoạt động như thế nào?

Lease (quyền thuê có thời hạn) thường được cấp bởi một thành phần điều phối có thẩm quyền. Khi cấp lease, thành phần đó ghi nhận chủ sở hữu và thời điểm hết hạn hoặc thời lượng TTL (Time To Live). Chủ sở hữu cần gia hạn định kỳ để tiếp tục giữ quyền.

Một vòng đời đơn giản:

1. Worker yêu cầu lease cho tài nguyên.
2. Coordinator cấp lease với TTL, ví dụ 15 giây.
3. Worker thực hiện công việc và gửi yêu cầu gia hạn trước khi TTL hết.
4. Nếu gia hạn được chấp nhận, quyền tiếp tục có hiệu lực theo thời hạn mới.
5. Nếu worker dừng gia hạn hoặc coordinator không nhận được yêu cầu đúng hạn, lease hết hạn.
6. Coordinator có thể cấp lease mới cho worker khác.

```mermaid
sequenceDiagram
  participant A as Worker A
  participant C as Lease coordinator
  A->>C: Acquire(resource)
  C-->>A: Lease TTL 15s
  loop Khi còn làm việc
    A->>C: Renew lease
    C-->>A: Gia hạn thành công
  end
  Note over A,C: A không gia hạn kịp hoặc lease hết hạn
  C-->>A: Quyền không còn hiệu lực
  participant B as Worker B
  B->>C: Acquire(resource)
  C-->>B: Cấp lease mới
```

TTL giúp hệ thống tự phục hồi khi chủ sở hữu bị crash hoặc không thể liên lạc. Coordinator không phải chờ một thông điệp release có thể không bao giờ đến. Tuy nhiên, TTL không chứng minh tiến trình cũ đã dừng. Nó chỉ cho biết coordinator không còn công nhận quyền của chủ cũ.

### Lease khác khóa không thời hạn

| Đặc điểm | Khóa thông thường | Lease |
|---|---|---|
| Thời gian giữ | Thường đến khi chủ sở hữu release | Có thời hạn và cần gia hạn |
| Phục hồi khi client chết | Có thể cần phát hiện lỗi hoặc cơ chế khóa có chủ sở hữu | Có thể tự hết hạn sau TTL |
| Nguy cơ chính | Khóa bị giữ mãi nếu không release | Chủ cũ vẫn chạy sau khi lease hết hạn |
| Cách bảo vệ tài nguyên | Kiểm tra quyền khóa theo cơ chế phối hợp | Nên kết hợp fencing token tại tài nguyên đích |

Lease có thể được dùng cho leader election, singleton job, khóa ghi dữ liệu hoặc quyền sở hữu một shard. Không phải mọi thao tác đều cần lease; mutex trong cùng tiến trình hoặc transaction ngắn trong một database có thể phù hợp hơn.

## 3. Gia hạn lease và vấn đề thời gian

Worker thường gia hạn lease định kỳ, ví dụ TTL 15 giây và gửi renew mỗi 5 giây. Khoảng gia hạn cần đủ ngắn để coordinator nhận được yêu cầu trước khi hết hạn, nhưng cũng không nên quá ngắn đến mức tạo nhiều tải mạng và tải điều phối.

Một số yếu tố có thể làm renew đến trễ:

- Worker bị pause bởi scheduler, garbage collection hoặc thiếu CPU.
- Mạng bị phân vùng, mất gói hoặc độ trễ tăng cao.
- Coordinator quá tải hoặc đang phục hồi.
- Máy bị suspend hoặc tiến trình bị dừng bởi hệ điều hành.

**Không nên dùng đồng hồ cục bộ của worker làm nguồn thẩm quyền duy nhất để quyết định lease còn hiệu lực.** Đồng hồ tường (wall clock) giữa các máy có thể lệch do clock skew hoặc bước nhảy thời gian khi đồng bộ. Đồng hồ đơn điệu (monotonic clock) phù hợp để đo khoảng thời gian trong cùng một tiến trình, nhưng giá trị của nó không thể so sánh trực tiếp giữa các máy.

Trong thiết kế vững chắc, coordinator hoặc hệ thống lưu trữ có thẩm quyền xác định lease đã hết hạn hay chưa. Client có thể dùng thời gian cục bộ và safety margin để chủ động ngừng gửi thao tác sớm, nhưng đây chỉ là biện pháp phòng ngừa. Nó không thay thế kiểm tra quyền tại nơi thực sự thực hiện ghi dữ liệu.

Nếu yêu cầu renew thất bại hoặc kết quả không rõ do timeout, worker nên xem quyền sở hữu là không chắc chắn: ngừng bắt đầu công việc mới và không tiếp tục thao tác được bảo vệ cho đến khi xác nhận lại quyền. Một yêu cầu renew timeout không nhất thiết có nghĩa coordinator đã từ chối; phản hồi có thể bị mất sau khi coordinator đã xử lý. API cần có cách xác định trạng thái hoặc cơ chế retry an toàn.

## 4. Fencing token là gì?

**Fencing token** là một giá trị có thứ tự tăng dần được cấp cho mỗi lần quyền sở hữu được trao. Token thường là số nguyên hoặc revision đơn điệu, không phải chuỗi ngẫu nhiên. Mỗi lần cấp lease mới cho cùng tài nguyên, coordinator tạo token lớn hơn token của lần trước.

Ví dụ:

- Worker A nhận lease với token 41.
- Lease của A hết hạn.
- Worker B nhận lease mới với token 42.
- Worker C nhận lease tiếp theo với token 43.

Token biểu thị thế hệ quyền sở hữu. Token 42 mới hơn token 41, vì vậy tài nguyên đích có thể nhận ra lệnh của A là lệnh đến từ một thế hệ cũ.

Fencing token không phải mật khẩu và không cần giữ bí mật. Vai trò của nó là tạo thứ tự có thể kiểm tra. Để có tác dụng, token phải được cấp theo cách bảo đảm tăng đơn điệu và không bị tái sử dụng sau khi coordinator khởi động lại hoặc khôi phục dữ liệu.

## 5. Tài nguyên đích phải kiểm tra token

Chỉ cấp token cho worker là chưa đủ. Tài nguyên mà worker ghi vào phải lưu token lớn nhất đã chấp nhận và từ chối thao tác mang token nhỏ hơn.

Ví dụ:

1. A có token 41 và đang làm việc.
2. Lease A hết hạn; coordinator cấp token 42 cho B.
3. Trước khi B thực hiện công việc, B đăng ký token 42 tại kho dữ liệu. Kho dữ liệu cập nhật thế hệ được chấp nhận lên 42.
4. A tiếp tục chạy và gửi ghi dữ liệu với token 41.
5. Kho dữ liệu thấy 41 nhỏ hơn 42 nên từ chối thao tác.
6. B ghi với token 42 hoặc một token mới hơn và được chấp nhận.

```mermaid
sequenceDiagram
  participant A as Worker A (token 41)
  participant C as Coordinator
  participant R as Resource
  participant B as Worker B (token 42)
  A->>C: Acquire lease
  C-->>A: Lease + token 41
  A->>R: Register token 41
  R-->>A: Accepted generation 41
  Note over A,C: A bị pause; lease hết hạn
  B->>C: Acquire lease mới
  C-->>B: Lease + token 42
  B->>R: Register token 42
  R-->>B: Accepted generation 42
  A->>R: Write(data, token 41)
  R-->>A: Reject stale token
  B->>R: Write(data, token 42)
  R-->>B: Accept
```

Điểm quan trọng của trình tự là B phải đưa token mới vào tài nguyên trước khi bắt đầu thao tác được bảo vệ. Nếu kho dữ liệu vẫn chỉ ghi nhận token 41, nó chưa có căn cứ để biết token 42 đã được cấp ở coordinator. Khi đó, một lệnh cũ token 41 vẫn có thể được chấp nhận. Fencing bảo vệ các thao tác sau khi thế hệ mới đã được thiết lập tại tài nguyên.

Nếu có nhiều tài nguyên độc lập, mỗi tài nguyên cần kiểm tra token hoặc mọi thao tác phải đi qua một lớp trung gian có thể thực thi quy tắc fencing. Việc chỉ kiểm tra token ở client hoặc ở dịch vụ cấp lease không bảo vệ được database, object store hay thiết bị thực hiện ghi cuối cùng.

## 6. Kiểm tra fencing token một cách nguyên tử

Việc so sánh token và thực hiện thay đổi dữ liệu phải là một thao tác nguyên tử tại tài nguyên. Nếu kiểm tra token và ghi dữ liệu tách thành hai bước không được bảo vệ, một thao tác mới có thể chen vào giữa hai bước.

Quy tắc tổng quát:

- Lưu `highest_fence` (token lớn nhất đã được đăng ký) cùng tài nguyên.
- Khi chủ mới nhận quyền, đăng ký token mới; chỉ chấp nhận nếu token không nhỏ hơn thế hệ đang lưu.
- Mỗi lần ghi, so sánh token của yêu cầu với `highest_fence` trong cùng transaction hoặc thao tác nguyên tử.
- Nếu token nhỏ hơn, từ chối thao tác.
- Nếu token bằng hoặc lớn hơn, thực hiện thay đổi và giữ `highest_fence` ở giá trị lớn nhất.

Pseudocode minh họa:

```text
register_fence(resource, token):
    atomically:
        if token < resource.highest_fence:
            reject
        resource.highest_fence = token
        accept

write(resource, token, data):
    atomically:
        if token < resource.highest_fence:
            reject STALE_OWNER
        apply(data)
        resource.highest_fence = max(resource.highest_fence, token)
        accept
```

Cho phép token bằng nhau để cùng một chủ sở hữu có thể thực hiện nhiều lần ghi trong cùng thế hệ. Các ghi đồng thời của cùng token vẫn cần cơ chế đồng bộ hoặc quy tắc cập nhật dữ liệu phù hợp; fencing không tự sắp thứ tự các thao tác của cùng một chủ.

Một ví dụ trong database có thể dùng transaction khóa hàng:

```sql
BEGIN;

SELECT fencing_token
FROM shared_resource
WHERE resource_id = :id
FOR UPDATE;

-- Ứng dụng kiểm tra: nếu :token nhỏ hơn fencing_token hiện tại,
-- hủy transaction và trả lỗi STALE_OWNER.

UPDATE shared_resource
SET value = :new_value,
    fencing_token = GREATEST(fencing_token, :token)
WHERE resource_id = :id;

COMMIT;
```

Đây là minh họa về tính nguyên tử, không phải câu lệnh hoàn chỉnh cho mọi hệ quản trị cơ sở dữ liệu. Điều kiện so sánh, khóa hàng và cập nhật token phải được triển khai trong cùng transaction theo semantics của database. Nếu chỉ đọc token trước, rồi ghi ở một transaction khác, kiểm tra có thể bị lỗi race condition.

## 7. Vì sao lease hết hạn vẫn chưa đủ để ngăn chủ cũ?

Giả sử A có token 41. Lease của A hết hạn, coordinator cấp token 42 cho B, nhưng B chưa kịp đăng ký token 42 vào tài nguyên. Nếu tài nguyên hiện vẫn lưu `highest_fence = 40`, thao tác của A mang token 41 vẫn vượt qua phép kiểm tra `41 >= 40`.

Điều này không phải lỗi của phép so sánh. Tài nguyên chưa biết thế hệ mới đã được cấp. Vì vậy, một quy trình fencing đúng cần có **bước thiết lập thế hệ mới tại tài nguyên** trước khi chủ mới được phép bắt đầu công việc được bảo vệ. Sau khi tài nguyên đã ghi nhận 42, mọi thao tác token 41 bị từ chối.

Nếu yêu cầu nghiệp vụ đòi hỏi không một thao tác nào của chủ cũ được phép xảy ra kể từ đúng thời điểm lease hết hạn, chỉ fencing token thông thường chưa đủ nếu resource không đồng bộ trạng thái với coordinator. Cần một giao thức chặt hơn, chẳng hạn mọi thao tác phải được xác thực trực tuyến với một authority tuyến tính hóa, hoặc quyền ghi được thực thi bên trong cùng hệ thống có thể nguyên tử hóa việc chuyển thế hệ và thao tác. Thiết kế phải xác định rõ thời điểm chuyển quyền có hiệu lực tại tài nguyên.

## 8. Lease, fencing token và optimistic concurrency khác nhau thế nào?

Các cơ chế này có liên quan nhưng giải quyết những vấn đề khác nhau.

| Cơ chế | Câu hỏi nó trả lời | Vai trò |
|---|---|---|
| Lease | Ai đang được coordinator cho phép giữ quyền trong thời hạn hiện tại? | Thu hồi quyền tự động khi chủ không gia hạn |
| Fencing token | Thao tác này đến từ thế hệ sở hữu nào? | Từ chối lệnh muộn của chủ cũ sau khi thế hệ mới được thiết lập |
| Optimistic concurrency/version | Bản ghi có thay đổi kể từ lúc tôi đọc không? | Ngăn ghi đè cập nhật dựa trên phiên bản cũ |
| Idempotency key | Đây có phải cùng một yêu cầu đã gửi trước đó không? | Ngăn xử lý trùng khi client retry |

Ví dụ, một database có thể dùng cột `version` để yêu cầu cập nhật chỉ thành công nếu phiên bản hiện tại vẫn bằng phiên bản mà client đã đọc. Đây là optimistic concurrency control. Fencing token lại biểu thị thứ tự giữa các lần cấp quyền sở hữu. Một hệ thống có thể cần cả hai: token để loại bỏ chủ cũ và version để phát hiện hai cập nhật cạnh tranh trong cùng một thế hệ.

## 9. Cấp token an toàn

Token cần có thứ tự tăng đơn điệu theo từng tài nguyên hoặc theo một phạm vi đủ rộng để tài nguyên so sánh nhất quán. Có thể dùng số thứ tự được cấp bởi kho dữ liệu có tính nhất quán mạnh, revision của một hệ thống điều phối, hoặc bộ đếm được cập nhật nguyên tử.

Một số yêu cầu:

- Mỗi lần cấp quyền mới phải nhận token lớn hơn token của lần cấp trước.
- Hai lần cấp đồng thời không được nhận cùng token nếu chúng đại diện hai thế hệ khác nhau.
- Sau khi phục hồi từ backup hoặc khởi động lại, bộ cấp token không được quay về giá trị cũ.
- Không dùng timestamp từ đồng hồ client làm token nếu chưa có cơ chế bảo đảm thứ tự và tính duy nhất.
- Token phải được truyền đến mọi thao tác thay đổi tài nguyên được bảo vệ.
- Tài nguyên phải lưu token đã chấp nhận một cách bền vững, không để mất trạng thái fencing khi restart.

Token có thể là bộ đếm 64-bit hoặc revision do hệ thống nhất quán mạnh cấp. Nếu dùng token toàn cục, việc cấp có thể đơn giản nhưng tạo điểm tranh chấp; token theo tài nguyên giảm phạm vi phối hợp nhưng cần quản lý riêng từng bộ đếm. Lựa chọn phụ thuộc số lượng tài nguyên và yêu cầu vận hành.

## 10. Xử lý lỗi và các tình huống biên

**Worker mất kết nối với coordinator:** worker không thể xác nhận lease còn hiệu lực. Nó nên dừng khởi tạo công việc mới và không coi việc không nhận được phản hồi là bằng chứng lease vẫn còn.

**Worker bị pause rồi chạy lại:** token của nó có thể đã cũ. Tài nguyên đích phải từ chối thao tác sau khi token của chủ mới đã được đăng ký.

**Renew timeout nhưng coordinator đã gia hạn:** client không biết kết quả. API gia hạn cần hỗ trợ retry an toàn hoặc truy vấn trạng thái lease để tránh hai bên hiểu khác nhau.

**Coordinator failover:** hệ thống cấp token phải duy trì thứ tự sau failover. Nếu token quay lùi, tài nguyên có thể nhận nhầm chủ cũ là chủ mới.

**Tài nguyên đích không hỗ trợ fencing:** có thể đặt một gateway duy nhất trước tài nguyên để kiểm tra token, hoặc thay đổi giao thức lưu trữ. Nếu không có thành phần nào kiểm tra token tại thời điểm ghi, fencing chỉ tồn tại trên giấy.

**Tác vụ có hiệu ứng bên ngoài:** gửi email, gọi API thanh toán hoặc điều khiển thiết bị có thể không hỗ trợ token. Khi đó cần idempotency key, transaction/outbox, gateway kiểm tra thế hệ hoặc cơ chế nghiệp vụ bù trừ. Không thể thu hồi một hiệu ứng đã xảy ra chỉ bằng cách phát hiện token cũ sau đó.

**Thao tác dài vượt quá lease:** một thao tác có thể bắt đầu khi lease còn hiệu lực nhưng hoàn tất sau khi lease hết hạn. Việc kiểm tra token tại thời điểm commit/ghi cuối cùng là cần thiết; kiểm tra chỉ lúc bắt đầu không đủ.

## 11. Ví dụ: hai worker cùng muốn cập nhật một tệp

Một hệ thống tạo báo cáo có một tệp kết quả dùng chung. Chỉ một worker được phép ghi tại một thời điểm. Coordinator cấp lease và fencing token cho từng worker.

- Worker A nhận token 120 và bắt đầu tổng hợp dữ liệu.
- A bị pause lâu hơn TTL.
- Coordinator cấp token 121 cho worker B.
- B yêu cầu kho lưu trữ đăng ký thế hệ 121. Kho lưu trữ ghi nhận token này trước khi cho B cập nhật tệp.
- A chạy lại và gửi bản kết quả cũ kèm token 120.
- Kho lưu trữ từ chối thao tác vì 120 nhỏ hơn 121.
- B ghi kết quả với token 121; các lần ghi tiếp theo của B vẫn dùng token 121 và được chấp nhận theo chính sách của kho.

Nếu kho lưu trữ chỉ nhận nội dung tệp mà không nhận token, nó không thể phân biệt A và B. Khi đó, cần đặt một dịch vụ ghi trung gian có thể kiểm tra token, hoặc dùng một cơ chế lưu trữ hỗ trợ conditional write/transaction phù hợp.

## 12. Quy trình thiết kế và kiểm thử

Khi xây dựng lease và fencing, hãy trả lời rõ các câu hỏi sau:

1. **Tài nguyên nào được khóa?** Xác định phạm vi token: một tệp, một bản ghi, một shard hay toàn bộ dịch vụ.
2. **Ai là authority?** Chọn thành phần duy nhất có thể cấp lease và token theo thứ tự nhất quán.
3. **TTL bao lâu?** Căn cứ thời gian xử lý, độ trễ mạng, pause của runtime và khả năng phục hồi; xác định chu kỳ renew cùng safety margin.
4. **Khi renew thất bại thì sao?** Chủ cũ phải dừng thao tác mới và xử lý trạng thái quyền không chắc chắn.
5. **Tài nguyên kiểm tra token ở đâu?** Bảo đảm so sánh token và mutation được thực hiện nguyên tử tại điểm ghi.
6. **Chủ mới kích hoạt thế hệ mới khi nào?** Đăng ký token mới tại tài nguyên trước khi bắt đầu thao tác được bảo vệ.
7. **Token được lưu bền vững ra sao?** Kiểm tra restart, failover, restore backup và khả năng không tái sử dụng token.
8. **Nếu thao tác bị từ chối thì sao?** Client cần phân biệt stale owner với lỗi tạm thời; không retry vô hạn bằng token cũ.

Các bài kiểm thử quan trọng gồm pause worker lâu hơn TTL, làm mất kết nối giữa worker và coordinator, làm renew timeout, cấp lease cho chủ mới trong khi chủ cũ vẫn chạy, gửi ghi cũ sau khi token mới đã được đăng ký, và restart coordinator/resource. Kết quả cần chứng minh rằng tài nguyên không chấp nhận thao tác của thế hệ cũ sau khi thế hệ mới đã được thiết lập.

## 13. Ghi nhớ

Lease cho quyền sở hữu trong một thời hạn và giúp hệ thống thu hồi quyền khi chủ không gia hạn. TTL giải quyết tình huống chủ sở hữu biến mất, nhưng không bảo đảm tiến trình cũ đã dừng. Fencing token gắn mỗi lần cấp quyền một thế hệ tăng dần; tài nguyên đích lưu thế hệ mới nhất và từ chối thao tác đến từ token cũ.

Để bảo vệ dữ liệu, cần cả ba phần: coordinator cấp lease và token đúng thứ tự, chủ mới đăng ký token tại tài nguyên trước khi bắt đầu công việc, và tài nguyên kiểm tra token nguyên tử tại thời điểm thay đổi dữ liệu. Đồng hồ cục bộ, heartbeat hoặc lời hứa từ client không thể thay thế bước kiểm tra cuối cùng này.

## Câu hỏi tự kiểm tra

1. Lease khác khóa thông thường ở điểm nào và TTL giúp phục hồi ra sao?
2. Vì sao worker có thể tiếp tục chạy sau khi lease của nó đã hết hạn?
3. Fencing token cần có đặc tính gì để phân biệt các thế hệ sở hữu?
4. Vì sao chủ mới phải đăng ký token mới tại tài nguyên trước khi ghi dữ liệu?
5. Nếu chỉ kiểm tra token ở client mà không kiểm tra tại nơi ghi, hệ thống có thể gặp lỗi gì?
6. Lease, fencing token và optimistic concurrency giải quyết những vấn đề khác nhau nào?
7. Vì sao thao tác cần kiểm tra token tại thời điểm commit thay vì chỉ kiểm tra lúc bắt đầu?

