# Xử lý thông điệp lỗi, dead letter queue và retry topic

Một pipeline có thể nhận thông điệp sai schema, gặp dịch vụ đích tạm thời không hoạt động hoặc mất xác nhận sau khi thao tác đã thành công. Nếu tất cả các lỗi đều làm consumer dừng, một bản ghi có thể giữ cả partition. Nếu mọi lỗi đều được thử lại không giới hạn, hệ thống có thể tạo một vòng lặp tiêu tốn tài nguyên mà không có tiến độ.

Thiết kế xử lý lỗi cần phân loại nguyên nhân, chọn hành động có giới hạn và bảo đảm thông điệp không bị mất trong lúc chuyển giữa các nhánh. Dead letter queue, gọi tắt là DLQ, và retry topic là các thành phần của thiết kế đó. Chúng không tự sửa dữ liệu, không tự chống tác động lặp và không thay thế quy trình vận hành.

Bài học dùng mô hình broker có topic/log hoặc hàng đợi tương đương. Các cơ chế giao dịch, delay và xác nhận thực tế phụ thuộc hệ thống được dùng; những cấu trúc và mã giả trong bài là mô hình học tập.

## 1. Phân biệt retry, retry topic và DLQ

### 1.1. Retry: thử lại một thao tác có chủ đích

Retry là thực hiện lại một bước sau khi lần trước thất bại hoặc có kết quả chưa rõ. Cần xác định đang thử lại điều gì: giải mã, tra cứu, ghi một sự kiện, cập nhật tổng hay gọi một dịch vụ bên ngoài.

Thử lại toàn bộ handler có thể lặp cả những bước đã thành công trước đó. Ví dụ, handler đã ghi bảng A rồi lỗi khi ghi bảng B. Chạy lại từ đầu mà không có bảo vệ có thể tạo hai hàng ở A hoặc tăng một tổng hai lần.

Retry an toàn cần dựa trên tính lũy đẳng, giao dịch hoặc một giao thức biết bước nào đã hoàn tất. Nó không chỉ là một vòng lặp `try/catch`.

### 1.2. Retry topic: nơi giữ công việc để xử lý lại sau

Retry topic chứa thông điệp chờ được xử lý ở một lần sau, thường kèm số lần thử và thời điểm sớm nhất được thử tiếp. Nó tách thời gian chờ khỏi đường xử lý chính, giúp không giữ worker trong một thao tác ngủ dài.

Tuy nhiên, một topic thông thường không tự có khả năng trì hoãn từng bản ghi. Cần cơ chế delayed delivery của broker, một scheduler bền vững, bộ đọc kiểm tra `due_at` hoặc một thiết kế hàng đợi theo thời hạn được hỗ trợ.

Nếu consumer đọc bản ghi chưa đến hạn rồi lập tức ghi trả lại cùng topic, hệ thống có thể tạo vòng quay nóng. Một trường `due_at` trong payload không có tác dụng nếu người đọc bỏ qua nó.

### 1.3. DLQ: giữ trường hợp cần xử lý ngoài đường tự động hiện tại

DLQ là nơi lưu thông điệp hoặc tham chiếu tới thông điệp không thể tiếp tục theo chính sách tự động đang áp dụng. Nguyên nhân có thể là dữ liệu không đọc được, vi phạm hợp đồng hoặc đã hết ngân sách retry.

Thông điệp vào DLQ không có nghĩa dữ liệu đã được sửa hay công việc nghiệp vụ đã thành công. Nó mới được giữ lại cùng ngữ cảnh để điều tra, sửa và quyết định xử lý tiếp.

Một DLQ có thể được triển khai bằng topic, queue hoặc một kho bền vững phù hợp. Điều quan trọng là khả năng truy vết, lưu giữ, phân quyền và quy trình xử lý, không chỉ tên tài nguyên.

| Thành phần | Mục tiêu | Điều nó không tự bảo đảm |
|---|---|---|
| Retry tại chỗ | Thử lại nhanh một lỗi phù hợp | Không tự tránh lặp tác động đã có |
| Retry topic | Lưu và tách công việc chờ thử lại | Không tự trì hoãn hoặc giữ thứ tự nghiệp vụ |
| DLQ | Giữ trường hợp cần điều tra hoặc xử lý khác | Không tự sửa, không tự có người chịu trách nhiệm |
| Redrive | Đưa trường hợp đã chọn vào một lần xử lý lại có kiểm soát | Không tự làm logic hoặc dữ liệu trở nên hợp lệ |

## 2. Phân loại lỗi trước khi chọn hành động

### 2.1. Lỗi dữ liệu hoặc hợp đồng

Ví dụ: payload không giải mã được, thiếu Event ID bắt buộc, số tiền có chuỗi không thể chuyển đổi, schema version không được hỗ trợ.

Nếu cùng byte đầu vào đi qua cùng logic, việc thử lại sau năm giây thường không làm nó đúng hơn. Có thể chuyển tới DLQ hoặc nhánh cách ly với lý do cụ thể, tùy hợp đồng. Nếu lỗi do consumer chưa hỗ trợ schema mới, giải pháp là cập nhật tương thích; retry vô hạn không thay thế được thay đổi đó.

Cần giữ dữ liệu thô hoặc tham chiếu bền vững. Handler có thể lỗi trước khi lấy được `event_id`, nên không được yêu cầu mọi bản lỗi đều phải có danh tính nghiệp vụ đã giải mã thành công.

### 2.2. Lỗi tạm thời

Ví dụ: kết nối bị gián đoạn, dịch vụ đích tạm thời quá tải hoặc một phụ thuộc chưa sẵn sàng trong khoảng thời gian dự kiến.

Có thể retry với backoff, giới hạn số lần và hạn thời gian. Cần xem lỗi thật sự có khả năng tự hết hay không. Một thông tin xác thực sai sẽ không trở thành đúng chỉ vì được thử lại nhiều lần.

Nếu bên nhận cung cấp chỉ dẫn thời điểm thử lại, cần tôn trọng theo hợp đồng. Không chọn một delay ngắn hơn chỉ để vừa mức cap cục bộ rồi tiếp tục gây quá tải. Khi thời điểm chờ vượt ngân sách công việc, có thể chuyển sang trạng thái chờ vận hành hoặc một chính sách khác đã xác định.

### 2.3. Kết quả chưa rõ sau khi gửi yêu cầu

Timeout có thể xảy ra sau khi sink đã commit nhưng trước khi client nhận xác nhận. Nó không chứng minh thao tác chưa diễn ra.

Trường hợp này cần danh tính thao tác, tra cứu trạng thái hoặc retry lũy đẳng. Nếu thao tác là `total = total + amount`, gọi lại mù có thể làm tăng tổng hai lần.

### 2.4. Từ chối nghiệp vụ là một kết quả khác lỗi kỹ thuật

Một thông điệp giải mã được nhưng yêu cầu nghiệp vụ không được chấp nhận có thể là một kết quả hợp lệ của quá trình xử lý. Ví dụ, yêu cầu không đáp ứng một điều kiện đã được xác định rõ.

Hệ thống có thể ghi quyết định từ chối vào bảng hoặc luồng audit rồi xác nhận thông điệp. Không nhất thiết đưa tất cả kết quả từ chối vào DLQ hoặc retry tới khi chúng được chấp nhận.

Cũng cần tránh kết luận quá sớm. Một mã tham chiếu chưa tồn tại vì dữ liệu đang đến lệch giữa hai nguồn khác với một mã bị cấm vĩnh viễn. Phân loại phải dựa vào hợp đồng và khả năng khắc phục.

### 2.5. Lỗi hệ thống trên diện rộng hoặc lỗi logic

Nếu toàn bộ sink không hoạt động, đưa từng thông điệp qua đủ mọi mức retry rồi DLQ có thể tạo một lượng công việc vận hành rất lớn. Cần điều tiết, ngừng nhận có kiểm soát, circuit breaker hoặc cơ chế chờ phù hợp thay vì coi từng thông điệp là lỗi riêng lẻ.

Nếu handler có lỗi logic chưa biết, việc đưa mọi đầu vào vào DLQ cũng có thể che một sự cố diện rộng. Có thể cần dừng phạm vi bị ảnh hưởng và sửa logic, tùy yêu cầu toàn vẹn dữ liệu.

Một nhánh `catch all -> DLQ -> commit` không phải chính sách hoàn chỉnh nếu nó biến lỗi của toàn bộ ứng dụng thành hàng triệu bản ghi “đã xử lý”.

## 3. Thiết kế các đường đi của thông điệp

```mermaid
flowchart LR
    A[Thông điệp nguồn] --> B[Giải mã và kiểm tra hợp đồng]
    B -->|Hợp lệ| C[Xử lý nghiệp vụ và ghi đích]
    B -->|Không thể xử lý tự động| D[DLQ có ngữ cảnh]
    C -->|Thành công| E[Hoàn tất theo giao thức]
    C -->|Từ chối nghiệp vụ| F[Ghi quyết định audit]
    F --> E
    C -->|Lỗi phù hợp và còn ngân sách| G[Retry bền vững có thời hạn]
    G --> H[Đợi đến hạn]
    H --> B
    C -->|Hết ngân sách hoặc cần can thiệp| D
    D --> I[Điều tra và phân loại]
    I --> J[Redrive có phạm vi]
    J --> B
```

Sơ đồ tách trách nhiệm; một hệ thống có thể kết hợp nhiều hộp trong cùng dịch vụ. Mỗi đường chuyển phải có cơ chế xác nhận bền vững và xử lý trùng phù hợp.

“Hoàn tất” có thể nghĩa là tác động nghiệp vụ thành công, quyết định từ chối đã được lưu, hoặc trách nhiệm xử lý đã được chuyển bền vững sang một nhánh khác. Cần phân biệt các trạng thái này trong dữ liệu và chỉ số.

Một thông điệp đã chuyển retry chưa phải công việc nghiệp vụ đã thành công. Một thông điệp đã vào DLQ cũng chưa được đối soát xong.

## 4. Ngân sách retry phải có giới hạn rõ

### 4.1. Định nghĩa số lần thử

Bài sử dụng:

```text
attempt = 1: lần xử lý ban đầu
max_attempts = 4: tối đa bốn lần xử lý trong một chu kỳ
```

Như vậy, tối đa có ba lần retry sau lần đầu. Một hệ thống dùng `retry_count = 0` cho lần đầu cũng có thể hợp lệ, nhưng không trộn hai quy ước trong code, dashboard và runbook.

Số lần thử nghiệp vụ khác số lần thử gửi thông điệp của producer. Một thao tác gửi tới retry topic có thể phải retry ở tầng vận chuyển mà chưa tạo thêm một lần xử lý nghiệp vụ. Metadata cần tách các tầng nếu muốn đo đúng.

### 4.2. Backoff và jitter

Một công thức minh họa cho delay sau lần thất bại thứ `n`:

```text
delay_n = min(delay_cap, base_delay × 2^(n - 1))
```

Với `base_delay = 5 giây`, `delay_cap = 60 giây`, các delay được dùng sau attempt 1, 2, 3 là 5, 10 và 20 giây. Attempt 4 thất bại thì hết ngân sách và không tự tạo attempt 5 trong cùng chu kỳ.

Jitter thêm một yếu tố phân tán vào thời gian chờ để nhiều thông điệp không đồng loạt quay lại cùng lúc. Cần chọn phân phối và giới hạn rõ ràng. Bộ dữ liệu tính lịch trong bài không dùng jitter để có thể tự đối chiếu từng timestamp.

Jitter không thay giới hạn lưu lượng. Nếu hàng triệu thông điệp đang chờ, ngay cả một phân phối trải đều cũng có thể vượt khả năng sink khi chúng đến hạn.

### 4.3. Giới hạn cả tuổi công việc và tải toàn cục

Một chính sách đầy đủ có thể giới hạn:

- Tổng số attempt trong một chu kỳ và tổng số chu kỳ redrive cho phép.
- Thời gian từ lần nhận đầu tới hạn công việc.
- Số tác vụ đồng thời và tốc độ retry toàn cục hoặc theo phụ thuộc.
- Số thông điệp/byte đang chờ và thời hạn lưu.
- Số lần thất bại liên tiếp của một phụ thuộc trước khi mở circuit breaker.

Nếu chỉ giới hạn số attempt từng thông điệp, một sự cố nguồn kéo dài vẫn có thể tạo retry backlog khổng lồ. Cần bảo vệ cả hệ thống và khả năng khôi phục sau sự cố.

## 5. Bộ dữ liệu thực hành

Có sáu sự kiện logic từ nguồn `checkout`. Event ID ổn định qua retry. Mỗi handler có thể tạo một tác động ghi đích, nhưng trường hợp bị từ chối hoặc dữ liệu không hợp lệ không được coi là ghi đích thành công.

`amount` dùng một đơn vị số tiền giả định thống nhất; không gán tên loại tiền. Giá trị `"x"` của e103 cố ý không hợp lệ và không được dùng như một số để cộng tổng.

| Sự kiện | Giá trị `amount` đầu vào | Diễn biến trong chu kỳ ban đầu |
|---|---|---|
| e101 | 100 | Attempt 1 ghi đích thành công |
| e102 | 50 | Attempt 1 lỗi kết nối tạm thời; attempt 2 thành công |
| e103 | `"x"` | Attempt 1 không qua kiểm tra kiểu; chuyển DLQ |
| e104 | 20 | Attempt 1 sink đã áp dụng nhưng client timeout; attempt 2 xác nhận cùng thao tác qua khóa lũy đẳng |
| e105 | 40 | Cả bốn attempt đều lỗi phụ thuộc; chuyển DLQ khi hết ngân sách |
| e106 | 60 | Attempt 1 có quyết định từ chối nghiệp vụ; quyết định được lưu audit, không retry |

Bài giả định đường chuyển retry/DLQ và cơ chế ghi nhận đều hoạt động bền vững theo thiết kế. Khi phân tích các điểm lỗi ở phần sau, chúng ta sẽ bỏ giả định thuận lợi đó để xem cần bảo vệ điều gì.

### 5.1. Lịch retry riêng cho e105

Mọi timestamp của lịch sau thuộc **2026-05-01 UTC**. Attempt 1 của e105 thất bại lúc 10:00:00. Bỏ qua thời gian xử lý và thời gian vận chuyển để chỉ tính delay; không dùng jitter.

| Attempt | Thời điểm thử trong mô hình | Nếu thất bại |
|---:|---|---|
| 1 | 10:00:00 | Đặt attempt 2 tới hạn 10:00:05 |
| 2 | 10:00:05 | Đặt attempt 3 tới hạn 10:00:15 |
| 3 | 10:00:15 | Đặt attempt 4 tới hạn 10:00:35 |
| 4 | 10:00:35 | Chuyển DLQ, không tự tạo attempt 5 |

`due_at` là thời điểm sớm nhất được phép thử tiếp. Hệ thống thực có thể xử lý muộn hơn vì scheduler, backlog hoặc giới hạn tốc độ. Không dùng bảng này như cam kết latency cố định của một broker.

### 5.2. Đếm công việc và tác động

Trong chu kỳ ban đầu:

```text
Số lần xử lý ứng dụng:
    1 + 2 + 1 + 2 + 4 + 1 = 11

Số công việc retry được tạo theo mô hình:
    e102: 1
    e104: 1
    e105: 3
    tổng: 5

Kết quả theo sự kiện logic:
    thành công: e101, e102, e104 -> 3
    vào DLQ: e103, e105        -> 2
    từ chối đã lưu audit: e106 -> 1
```

Sáu sự kiện nguồn có sáu trạng thái kết thúc của chu kỳ; mười một attempt không phải mười một sự kiện nghiệp vụ. e104 tạo tác động một lần dù handler có hai attempt. Nếu không có bảo vệ lũy đẳng, retry sau timeout có thể làm sai điều đó.

Không cộng số tiền của tất cả attempt. Cũng không lấy giá trị `"x"` của e103 đổi thành 0 để làm phép đối soát có vẻ đầy đủ; nó là dữ liệu cần được giải quyết theo hợp đồng.
## 6. Metadata cần đi cùng retry và DLQ

Một envelope retry cần giữ cả danh tính nghiệp vụ và danh tính công việc vận hành. Hai nhóm này giải quyết những câu hỏi khác nhau.

| Nhóm trường | Ví dụ | Mục đích |
|---|---|---|
| Sự kiện gốc | `source`, `event_id`, `event_at`, payload hoặc tham chiếu | Giữ ý nghĩa nghiệp vụ và khả năng khử trùng |
| Vị trí nguồn | Topic/log, partition, offset hoặc mã đối tượng | Truy vết khi payload chưa giải mã được |
| Chu kỳ xử lý | `processing_cycle_id`, `attempt`, `max_attempts` | Không reset ngân sách khi chuyển topic |
| Thời gian | `first_seen_at`, `failed_at`, `due_at`, deadline | Lập lịch và đo tuổi công việc |
| Lỗi | Mã lỗi, loại lỗi, bước thất bại, tham chiếu log | Phân loại và điều tra |
| Logic | Handler/schema/config version | Biết điều kiện nào tạo lỗi |
| Routing | Khóa nghiệp vụ gốc, định danh công việc chuyển nhánh | Giữ ngữ cảnh và chống tạo lặp khi handoff |

Ví dụ envelope của e105 sau attempt 2, chuẩn bị attempt 3:

```json
{
  "event": {
    "source": "checkout",
    "event_id": "e105",
    "amount": 40
  },
  "processing_cycle_id": "c0",
  "attempt": 3,
  "max_attempts": 4,
  "failed_attempt": 2,
  "failed_at": "2026-05-01T10:00:05Z",
  "due_at": "2026-05-01T10:00:15Z",
  "error": {
    "category": "transient_dependency",
    "code": "DEPENDENCY_UNAVAILABLE",
    "stage": "write_destination"
  },
  "handler_version": "payment-handler-v1"
}
```

Envelope rút gọn không liệt kê toàn bộ metadata nguồn. Khi có event time, giữ nguyên giá trị gốc thay vì thay bằng thời điểm retry. `due_at` thuộc lịch xử lý công việc, không phải event time để gán cửa sổ phân tích.

### 6.1. Ba danh tính không nên trộn lẫn

Có thể cần ba loại định danh:

1. **Danh tính sự kiện:** ví dụ `(checkout, e105)`, ổn định qua retry và redrive cùng sự kiện.
2. **Danh tính tác động:** ví dụ sự kiện đó cùng loại thao tác đích, để nhận diện tác động đã áp dụng.
3. **Danh tính công việc retry/route:** xác định một lần chuyển sang attempt kế tiếp hoặc DLQ trong một chu kỳ.

Danh tính tác động không nên thêm số attempt chỉ để mỗi retry có một khóa mới. Nếu mục tiêu là cùng một thao tác nghiệp vụ, việc đổi khóa ở mỗi lần thử sẽ vô hiệu hóa khử trùng tác động.

Một định danh chuyển nhánh có thể được suy ra ổn định từ sự kiện hoặc vị trí nguồn, chu kỳ, attempt đích và loại route. Cách mã hóa phải không gây va chạm. Nó giúp nhận diện cùng một công việc bị gửi lại sau lỗi giữa publish và commit.

Nếu không lấy được Event ID do lỗi giải mã, dùng tham chiếu vị trí nguồn để truy vết và quản lý công việc cách ly. Không tự tạo một Event ID mới rồi coi nó là bằng chứng danh tính nghiệp vụ.

### 6.2. Số attempt logic không bằng số lần giao vật lý

Một thông điệp retry của attempt 3 có thể bị giao lại sau khi consumer lỗi. Nó vẫn là công việc attempt 3, nhưng handler có thể được gọi nhiều lần ở tầng thực thi.

Do đó, `max_attempts = 4` ở metadata không tự giới hạn tuyệt đối mọi request vật lý tới sink. Cần chống tác động lặp, kiểm soát tốc độ và lưu trạng thái công việc thích hợp để xử lý kết quả chưa rõ.

Không đánh dấu “đã bắt đầu attempt” rồi bỏ qua vĩnh viễn nếu tiến trình chết trước khi hoàn tất. Thiết kế sổ công việc cần phân biệt đang chạy, kết quả chưa rõ, đã thành công và đã chuyển nhánh, cùng cơ chế tiếp tục/đối soát phù hợp.

Các con số mười một attempt trong bộ dữ liệu giả định không có các lần giao vật lý thêm ngoài diễn biến đã nêu. Một môi trường thật cần đo cả hai tầng khi điều tra lưu lượng retry.

## 7. Chuyển retry/DLQ và commit nguồn là một ranh giới cần bảo vệ

### 7.1. Commit nguồn trước khi lưu nhánh đích có thể mất thông điệp

Giả sử handler quyết định đưa một bản ghi vào DLQ:

```text
commit nguồn thành công
    -> tiến trình lỗi trước khi DLQ được ghi bền vững
```

Chủ mới đọc từ tiến độ đã commit nên không còn thấy bản ghi đó, trong khi DLQ chưa có dữ liệu. Hệ thống có thể mất cả công việc lẫn bằng chứng lỗi.

Tình huống tương tự xảy ra với retry topic. Một quyết định “sẽ retry” trong bộ nhớ không đủ để chuyển trách nhiệm xử lý khỏi nguồn.

### 7.2. Lưu nhánh đích trước rồi commit có thể tạo bản sao

Nếu làm ngược lại:

```text
ghi retry/DLQ thành công
    -> tiến trình lỗi trước khi commit nguồn
```

Bản gốc được đọc lại và có thể tạo thêm một bản ở nhánh đích. Cách này bảo vệ khả năng đọc lại tốt hơn trường hợp commit trước, nhưng vẫn cần nhận diện route trùng và tác động trùng.

Một xác nhận gửi đã được thư viện nhận vào bộ đệm không nhất thiết là xác nhận lưu bền vững theo yêu cầu. Cần dùng đúng mức xác nhận mà thiết kế dựa vào.

### 7.3. Các cách phối hợp có thể sử dụng

Tùy khả năng hệ thống, có thể cân nhắc:

- Giao dịch gắn việc ghi topic đích và tiến độ đọc nguồn trong cùng phạm vi được hỗ trợ.
- Một sổ công việc/outbox bền vững để lưu quyết định chuyển nhánh, rồi publisher phát với danh tính ổn định.
- Ghi nhánh đích trước, xác nhận theo hợp đồng rồi commit nguồn, đồng thời chấp nhận và khử trùng các bản giao lại có thể xuất hiện.

Một giao dịch trong broker không tự bao gồm mọi ghi cơ sở dữ liệu hoặc lệnh HTTP ngoài broker. Nếu handler vừa ghi sink bên ngoài vừa chuyển retry, cần xét các ranh giới đó riêng.

Chọn phương án phải chỉ ra điều gì xảy ra khi lỗi ở từng bước. Một sơ đồ “publish rồi ack” chưa đủ nếu không biết publish đã bền vững, ack có hiệu lực và bản sao được xử lý thế nào.

### 7.4. Khi nhánh retry hoặc DLQ không ghi được

Nếu nơi tiếp nhận trách nhiệm mới không hoạt động, không được coi thông điệp đã chuyển thành công. Có thể cần điều tiết hoặc dừng phạm vi đọc, giữ tiến độ trước ranh giới chưa bảo vệ và cảnh báo lỗi hạ tầng xử lý lỗi.

Trong consumer bất đồng bộ, chỉ được tiến frontier qua phần đã hoàn tất theo giao thức. Việc một bản ghi ở offset sau ghi DLQ thành công không cho phép bỏ qua bản trước đang chưa được bảo vệ.

Nếu chọn một kho fallback, nó cũng cần đủ độ bền, định danh và khả năng truy vết. Ghi một dòng log rồi commit không mặc định tương đương với lưu DLQ.

## 8. Lập lịch retry mà không tạo vòng lặp nóng

### 8.1. Retry ngắn tại chỗ

Một số lỗi ngắn có thể thử lại tại chỗ với số lần rất nhỏ và timeout rõ ràng. Cần tính tổng thời gian vào ngân sách xử lý và yêu cầu hoạt động của consumer.

Không ngủ dài trong một callback hoặc vòng điều khiển cần tiếp tục heartbeat/poll theo client. Một worker ngủ không giới hạn cũng giữ tài nguyên và làm chậm chuyển giao khi rebalance.

### 8.2. Delay do broker hoặc scheduler bền vững

Nếu broker hỗ trợ trì hoãn phù hợp, có thể dùng cơ chế đó theo đúng giới hạn và ngữ nghĩa của nó. Nếu không, scheduler cần giữ công việc chờ một cách bền vững, khôi phục được sau lỗi và chỉ phát khi tới hạn.

Một bộ đệm trong RAM có `sleep_until(due_at)` nhưng không lưu công việc ra đâu sẽ mất lịch khi tiến trình chết. Nếu nguồn chưa commit, có thể đọc lại nhưng phải khôi phục đúng quyết định và không reset mãi delay/ngân sách. Nếu nguồn đã commit, cần có bản lưu bền vững khác.

### 8.3. Topic theo mức delay hoặc một hàng đợi có thời hạn

Có thể tách các mức delay thành các đường riêng hoặc quản lý `due_at` bằng cấu trúc lịch. Cần đánh giá số topic/queue, khả năng vận hành và hiện tượng chặn đầu hàng.

Trong một log không có truy cập ngẫu nhiên theo thời hạn, bản đầu chưa tới hạn có thể chặn bản phía sau dù bản sau có `due_at` sớm hơn. Không thể vừa giả định log đọc tuần tự, vừa mặc định nó hoạt động như priority queue nếu không có thành phần bổ sung.

Nếu bỏ qua bản chưa tới hạn bằng cách đưa vào bộ đệm, phải giới hạn bộ đệm và bảo vệ nó khi lỗi. Nếu ghi trả lại ngay, có thể tăng tải mà không làm công việc tiến gần hơn tới thời điểm xử lý.

### 8.4. Đồng hồ và giới hạn tốc độ khi phục hồi

`due_at` cần múi giờ và đơn vị rõ; đồng hồ phục vụ lập lịch phải được quản lý phù hợp. Không dùng timestamp không có timezone mà các worker diễn giải khác nhau.

Sau một sự cố dài, nhiều công việc có thể đã quá hạn cùng lúc. Scheduler không nên xả toàn bộ mà bỏ qua năng lực sink. Cần giới hạn tốc độ, số tác vụ đồng thời và mức ưu tiên để đường retry không làm hỏng khả năng phục hồi của luồng trực tiếp.

## 9. Retry topic thay đổi phạm vi thứ tự

Giả sử một đơn hàng có revision 42 lỗi và được đưa sang retry topic. Revision 43 ở topic chính có thể được xử lý thành công trước khi 42 quay lại.

Cùng khóa trong retry topic không tạo thứ tự chung giữa hai topic. Thời điểm đến hạn, assignment và backlog của chúng cũng khác nhau.

Cần chọn hành vi theo nghiệp vụ:

| Yêu cầu | Cách tiếp cận có thể cần | Chi phí hoặc điều kiện |
|---|---|---|
| Chỉ giữ ảnh trạng thái mới nhất | So sánh revision ở sink và xử lý bản cũ theo hợp đồng | Không dùng cho chuỗi bước bắt buộc nếu sẽ mất bước |
| Mọi bước của cùng thực thể phải tuần tự | Giữ hoặc chặn miền khóa cho tới khi bước lỗi được phân giải | Cần state bền vững, timeout và giới hạn bộ đệm |
| Giữ thứ tự toàn partition | Ngừng tiến công việc tiếp theo của partition theo cơ chế hỗ trợ | Các khóa độc lập cùng partition có thể phải chờ |
| Các sự kiện thật sự độc lập | Cho phép xử lý tiếp, khử trùng từng tác động | Phải chứng minh không có phụ thuộc bị bỏ qua |

Một cơ chế giữ theo khóa phải phối hợp với rebalance: chủ mới cần biết khóa nào đang bị chặn và công việc nào còn chờ. Một map trong RAM không đủ nếu tiến trình đổi chủ.

Đưa một bản lỗi sang DLQ rồi cho mọi bản sau tiếp tục cũng là một quyết định về tính đúng. Nếu bản lỗi là bước bắt buộc, trạng thái sau đó có thể không còn hợp lệ. Cần hợp đồng cho phép bỏ qua hoặc quy trình phân giải trước khi tiếp tục miền liên quan.

## 10. Thiết kế DLQ để có thể giải quyết công việc

Một bản DLQ nên đủ để trả lời: đầu vào là gì, thất bại ở đâu, đã thử bao nhiêu, dùng logic nào, còn tác động nào chưa rõ và ai cần xử lý.

Có thể giữ:

```text
failure_case_id
original_event_or_raw_reference
origin_source_position
business_identity_if_available
processing_cycle_id
attempts_and_failure_history_reference
error_category_and_code
failed_stage
first_seen_at / last_failed_at
handler_and_schema_versions
uncertain_effect_reference_if_any
resolution_owner / status / redrive_reference
```

Nếu payload không giải mã được, có thể lưu byte gốc bằng một dạng biểu diễn phù hợp hoặc tham chiếu tới kho raw. Nếu payload quá lớn, tham chiếu cần có độ bền, quyền truy cập và kiểm tra toàn vẹn thích hợp; không chỉ để một đường dẫn tạm sớm hết hạn.

Chi tiết lỗi và stack trace có thể chứa dữ liệu nhạy cảm hoặc thông tin xác thực. Nên lưu mã lỗi và tham chiếu log được kiểm soát, tránh sao chép bí mật vào mọi thông điệp DLQ. DLQ cần quyền truy cập tương ứng mức nhạy cảm của dữ liệu gốc.

Thời hạn lưu phải đủ cho phát hiện, điều tra, sửa và redrive theo mục tiêu vận hành. Một DLQ tự xóa sau thời gian ngắn hơn vòng xử lý sự cố có thể làm mất khả năng phục hồi dù lúc đầu ghi thành công.

Có thể lưu thông điệp lỗi như bằng chứng bất biến, còn trạng thái điều tra/giải quyết nằm trong một sổ quản lý riêng. Việc đã redrive thành công không nhất thiết đòi xóa dấu vết lỗi gốc.
## 11. Redrive có phạm vi và bằng chứng

Redrive là đưa một tập trường hợp đã chọn trở lại quá trình xử lý. Nó nên bắt đầu bằng câu hỏi “điều gì đã thay đổi khiến lần này có thể thành công?”, không phải chỉ “DLQ đang có bao nhiêu bản ghi?”.

### 11.1. Xác định điều kiện đã được khắc phục

Ví dụ:

- Phụ thuộc đã hoạt động lại và có đủ năng lực nhận tải.
- Handler đã hỗ trợ schema trước đây chưa đọc được.
- Dữ liệu tham chiếu cần thiết đã được bổ sung theo hợp đồng.
- Một lỗi logic đã được sửa và phiên bản sửa có thể xác định.
- Trạng thái tác động chưa rõ đã được đối soát để biết thao tác nào cần tiếp tục.

Nếu không có điều kiện nào thay đổi, redrive hàng loạt thường chỉ lặp lại lỗi cũ và làm khó phân biệt các vòng xử lý.

### 11.2. Chốt tập trường hợp và logic sẽ dùng

Một kế hoạch redrive nên có định danh riêng, danh sách hoặc bộ lọc bất biến của các trường hợp, phiên bản handler/config, giới hạn tốc độ, tiêu chí dừng và cách ghi kết quả.

Không quét một DLQ còn liên tục được ghi mà không có mốc phạm vi rồi gọi đó là một công việc hữu hạn. Có thể cần snapshot hoặc danh sách case ID đã chốt.

Giữ Event ID gốc nếu vẫn đang xử lý cùng sự kiện. Dùng `processing_cycle_id` mới để ghi nhận một chu kỳ được phép khác, đồng thời giữ liên kết tới chu kỳ trước và tổng lịch sử thử.

Không reset số lần thử bằng cách chuyển qua lại topic mà mất lịch sử. Một chu kỳ mới có thể có ngân sách mới theo quyết định vận hành, nhưng không biến việc đã thất bại bốn lần thành “chưa từng thử”. Cần giới hạn hoặc kiểm soát cả số chu kỳ để tránh redrive vô hạn.

### 11.3. Dữ liệu được sửa cần có mô hình chỉnh sửa

e103 có `amount = "x"`. Không thể tự đổi thành 0 hoặc một số đoán được rồi đưa lại vào hệ thống như thể đó là payload gốc.

Nếu nguồn cung cấp dữ liệu đúng, cần áp dụng hợp đồng sửa dữ liệu: có thể là sự kiện điều chỉnh mới liên kết tới bản lỗi, một phiên bản có thẩm quyền hoặc một quy trình repair được ghi nhận. Nếu Event ID theo hợp đồng là bất biến, không âm thầm dùng cùng ID với payload nghiệp vụ khác để vượt qua kiểm tra.

Trường hợp handler trước đây đọc sai một payload hợp lệ khác với trường hợp payload thật sự chứa giá trị không hợp lệ. Phải biết nguyên nhân trước khi quyết định có thay dữ liệu hay chỉ thay logic.

### 11.4. Kiểm chứng nhỏ rồi mở rộng theo năng lực

Có thể kiểm tra giải mã, phân loại và đầu ra dự kiến trên một tập nhỏ với tác động ngoài được kiểm soát. Khi bắt đầu xử lý thật, theo dõi tỷ lệ thành công, lỗi mới, tác động trùng và tải sink trước khi tăng tốc.

Nếu thấy cùng lỗi cũ tăng nhanh, dừng đợt redrive thay vì cho toàn bộ tập chạy hết ngân sách. Giữ các trường hợp chưa chạy trong trạng thái rõ ràng để có thể tiếp tục sau khi xác định nguyên nhân.

### 11.5. Redrive e105 trong bộ dữ liệu

Giả sử phụ thuộc đã được sửa. Một kế hoạch redrive chỉ chọn e105, dùng chu kỳ c1 và giữ cùng danh tính sự kiện/tác động. Attempt 1 của c1 thành công.

Sau đó:

```text
Sự kiện đã thành công theo trạng thái hiện tại:
    e101, e102, e104, e105 -> 4

Trường hợp DLQ còn chưa giải quyết:
    e103 -> 1

Quyết định từ chối nghiệp vụ đã lưu:
    e106 -> 1
```

Lịch sử vẫn ghi e105 từng vào DLQ ở c0 sau bốn attempt. Chu kỳ c1 có một attempt nữa, nên tổng lịch sử xử lý logic của e105 là năm attempt qua hai chu kỳ.

Toàn bộ bộ dữ liệu có mười hai attempt logic nếu cộng cả lần redrive thành công này. Số bản ghi DLQ lịch sử đã tạo ở c0 vẫn là hai trường hợp logic; số trường hợp chưa giải quyết hiện tại chỉ còn một. Hai chỉ số đó không được dùng thay nhau.

## 12. Chọn hành động dựa trên trạng thái bền vững

Một bảng quyết định có thể dùng để kiểm tra handler:

| Kết quả đã biết | Hành động | Điều kiện trước khi tiến nguồn |
|---|---|---|
| Tác động đã xác nhận thành công | Hoàn tất công việc | Kết quả và tiến độ được bảo vệ theo giao thức |
| Quyết định từ chối nghiệp vụ | Ghi audit và kết thúc theo hợp đồng | Quyết định đã bền vững, có thể truy vết |
| Lỗi tạm thời, còn ngân sách | Lập lịch attempt kế tiếp | Công việc retry đã được chuyển bền vững |
| Lỗi không thể tự sửa | Giữ ở DLQ/cách ly | Dữ liệu và ngữ cảnh đã được lưu an toàn |
| Kết quả thao tác chưa rõ | Tra cứu/đối soát hoặc retry lũy đẳng | Không giả định chưa có tác động |
| Nhánh tiếp nhận lỗi không hoạt động | Giữ trách nhiệm ở điểm hiện tại và điều tiết | Không tiến qua phần chưa được bảo vệ |

Mã giả dưới đây mô tả các trách nhiệm, chưa triển khai giao dịch hoặc cơ chế giao nhận cụ thể:

```text
handle(work):
    verify_work_identity_and_budget(work)

    if work.not_due_yet:
        keep_waiting_durably_without_creating_new_attempt(work)
        return

    outcome = process_with_effect_identity_and_error_classification(work)

    if outcome.confirmed_success:
        complete_using_supported_progress_protocol(work)
    else if outcome.business_rejection:
        persist_audit_and_complete_consistently(work, outcome)
    else if outcome.uncertain_effect:
        reconcile_or_retry_idempotently_within_budget(work, outcome)
    else if outcome.retryable and budget_remains(work):
        next_work = build_next_attempt_with_stable_route_identity(work)
        handoff_durably_and_complete_source_consistently(next_work)
    else:
        case = build_dlq_case_with_raw_reference(work, outcome)
        handoff_durably_and_complete_source_consistently(case)
```

Các tên như `handoff_durably_and_complete_source_consistently` là yêu cầu thiết kế, không phải API có sẵn. Khi hiện thực cần chọn một giao thức cụ thể và kiểm chứng điểm lỗi giữa các bước.

Lỗi trong lúc giải mã cũng phải đi qua một nhánh có dữ liệu thô và danh tính kỹ thuật. Lỗi không phân loại được cần chính sách rõ; không mặc định rằng bất kỳ exception nào cũng là lỗi dữ liệu có thể commit sau một lần ghi DLQ.

Nếu công việc đã quá deadline, hành động tiếp theo có thể là giữ để can thiệp hoặc kết thúc theo hợp đồng, không nhất thiết tiếp tục gọi sink dù còn số attempt. Deadline và số lần thử là hai điều kiện độc lập.

## 13. Quan sát công việc chưa giải quyết

| Nhóm | Ví dụ chỉ số | Cách sử dụng |
|---|---|---|
| Nguồn | Số sự kiện logic, số lần giao, tiến độ đọc | Phân biệt dữ liệu mới với giao lại |
| Xử lý | Attempt theo loại lỗi, handler và phụ thuộc | Tìm lỗi diện rộng hoặc lỗi sau triển khai |
| Retry | Công việc chờ, tuổi lớn nhất, thời gian quá `due_at`, số attempt | Biết công việc có đang được giải quyết không |
| DLQ | Case mới, case chưa giải quyết, tuổi case, chủ xử lý | Theo dõi trách nhiệm vận hành |
| Tác động | Xác nhận thành công, trùng đã chặn, kết quả chưa rõ | Kiểm tra tính đúng sau retry |
| Handoff | Lỗi publish, lỗi commit, route trùng | Phát hiện rủi ro giữa các nhánh |
| Redrive | Phạm vi, tiến độ, thành công, lỗi lại, phiên bản logic | Đánh giá chất lượng lần xử lý lại |
| Tài nguyên | Tốc độ, byte lưu, concurrency, tải sink | Giữ retry không làm quá tải hệ thống |

Một định nghĩa minh họa cho hệ số số lần xử lý trong chu kỳ ban đầu là:

```text
attempt logic / sự kiện nguồn = 11 / 6 ≈ 1,83
```

Phần retry logic tạo thêm là năm attempt so với sáu attempt ban đầu. Đây là định nghĩa cho bộ dữ liệu đã nêu, không phải tỷ lệ thành công và không bao gồm giao lại vật lý ngoài giả định.

Lag topic chính có thể về 0 trong khi retry topic còn rất nhiều việc hoặc DLQ chưa có ai xử lý. Cần nhìn toàn bộ công việc chưa giải quyết và độ mới của kết quả đích, không chỉ tiến độ nguồn chính.

Đếm số DLQ đang tồn tại cũng chưa đủ nếu case cũ đã được giải quyết nhưng bằng chứng vẫn được giữ. Cần tách số lịch sử, số chưa giải quyết và số được redrive thành công.

### 13.1. Cảnh báo gắn với nguyên nhân và trách nhiệm

Có thể cảnh báo theo tuổi công việc vượt mục tiêu, tăng đột biến một loại lỗi, lỗi ghi DLQ hoặc tốc độ redrive gây quá tải. Mỗi cảnh báo nên có phạm vi nguồn/phụ thuộc, phiên bản handler và nơi xem bằng chứng.

Không cần tạo một nhãn metric riêng cho mọi Event ID. Dùng log/tracing có kiểm soát và case ID để tra cứu từng trường hợp; tránh làm hệ thống quan sát trở thành nguồn lưu payload không giới hạn.

### 13.2. Đối soát trong nền tảng dữ liệu

Kho raw và các bảng trạng thái xử lý có thể giúp đối soát tập sự kiện đã thành công, bị từ chối và đang chờ giải quyết. Các pipeline SQL, Spark hoặc dbt phía sau cần dùng danh tính sự kiện và quy tắc dữ liệu hợp lệ thay vì cộng mọi lần giao từ retry/DLQ như các sự kiện mới.

Nếu một sự kiện được xử lý lại sau nhiều giờ, event time vẫn dùng để xác định cửa sổ nghiệp vụ, còn metadata retry giải thích vì sao kết quả được cập nhật muộn. Bảng lakehouse có thể cần phiên bản hoặc phần điều chỉnh theo giao thức công bố đã chọn.

Một phép kiểm tra hữu ích là đối chiếu mỗi sự kiện nguồn với trạng thái hiện tại có thể giải thích được, đồng thời giữ lịch sử chuyển trạng thái. Không yêu cầu một hàng DLQ cũ biến mất để chứng minh sự kiện đã thành công sau redrive.

## 14. Runbook xử lý một đợt lỗi

1. **Xác định phạm vi.** Kiểm tra lỗi dữ liệu đơn lẻ, lỗi logic hay phụ thuộc trên diện rộng; xác định tác động nào đã có kết quả chưa rõ.
2. **Bảo vệ hệ thống.** Điều tiết đầu vào/retry, giới hạn concurrency và bảo đảm luồng điều khiển vẫn hoạt động theo runtime.
3. **Giữ bằng chứng.** Xác nhận raw, retry và DLQ còn được lưu bền vững, không commit vượt phần chưa bảo vệ.
4. **Phân loại và sửa nguyên nhân.** Sửa phụ thuộc, logic hoặc dữ liệu theo hợp đồng; không dùng retry để che lỗi vĩnh viễn.
5. **Lập phạm vi redrive.** Chốt case, phiên bản xử lý, ngân sách và cơ chế chống tác động lặp.
6. **Thực hiện có giới hạn.** Bắt đầu với tải nhỏ, dừng khi gặp lỗi hệ thống mới hoặc lỗi cũ vẫn lặp.
7. **Đối soát và đóng case.** Xác nhận đầu ra bền vững, ghi liên kết lần xử lý lại và theo dõi phần còn chưa giải quyết.

Trong môi trường phát triển, có thể diễn tập lỗi sau khi publish retry nhưng trước commit nguồn, lỗi sau khi sink ghi nhưng trước khi nhận xác nhận, và lỗi khi DLQ không ghi được. Bằng chứng cần cho thấy công việc vẫn có thể tìm lại và cùng tác động không bị áp dụng thừa sau phục hồi.

Chỉ thấy consumer không crash hoặc topic chính hết lag chưa chứng minh cơ chế lỗi hoạt động đúng. Cần xác nhận dữ liệu, trạng thái công việc và tác động cuối cùng ở từng ranh giới đã chọn.
## 15. Bài tập tự thực hành

Dùng sáu sự kiện và quy tắc bốn attempt ở mục 5. Các tình huống bổ sung là độc lập; không cộng chúng vào số liệu gốc nếu câu hỏi không yêu cầu.

### Bài 1: Chọn hành động theo lỗi

Vì sao e103, e105 và e106 không có cùng cách xử lý? Nêu sự khác nhau giữa dữ liệu sai kiểu, lỗi tạm thời hết ngân sách và quyết định từ chối nghiệp vụ.

### Bài 2: Tính lịch retry

e105 thất bại lần đầu lúc 10:00:00 UTC, base delay năm giây, tăng gấp đôi, cap 60 giây, tối đa bốn attempt kể cả lần đầu. Không có jitter hay thời gian xử lý. Tính thời điểm attempt 2, 3, 4 và thời điểm chuyển DLQ nếu mọi lần đều thất bại.

### Bài 3: Đếm đúng đơn vị

Tính số attempt logic, số retry được tạo và số sự kiện ở ba trạng thái kết thúc chu kỳ ban đầu. Tại sao không dùng số attempt làm số sự kiện thành công?

### Bài 4: Lỗi giữa handoff và commit

So sánh hai trình tự: commit nguồn rồi publish retry; publish retry bền vững rồi commit nguồn. Nếu tiến trình lỗi giữa hai bước, rủi ro khác nhau thế nào? Cách thứ hai còn cần cơ chế gì?

### Bài 5: Timeout sau khi sink đã ghi

e104 có attempt 1 đã tạo tác động nhưng client không nhận được xác nhận. Nếu attempt 2 dùng một khóa thao tác mới có chứa số attempt, chuyện gì có thể xảy ra? Khóa nhận diện tác động nên phản ánh điều gì?

### Bài 6: Thứ tự giữa hai đường

Revision 42 của một đơn đi retry topic, revision 43 vẫn ở topic chính. Giữ cùng khóa đơn hàng trên cả hai topic có tự bảo đảm 42 hoàn tất trước 43 không? Nêu khác biệt giữa cách xử lý ảnh trạng thái và chuỗi bước bắt buộc.

### Bài 7: Redrive có kiểm soát

Chỉ redrive e105 sau khi phụ thuộc được sửa. Nó thành công ngay attempt 1 của chu kỳ mới. Tính số sự kiện thành công hiện tại, số case chưa giải quyết và tổng attempt logic của cả bộ dữ liệu qua hai chu kỳ. Có nên xóa lịch sử e105 từng vào DLQ để chỉ số trông sạch hơn không?

### Bài 8: Topic không có delay tự động

Một consumer đọc retry message trước `due_at` rồi ghi lại ngay cùng topic. Vì sao thiết kế này có thể gây tải mà không tiến bộ? Nêu yêu cầu đối với cơ chế chờ bền vững.

### Bài 9: Không giải mã được Event ID

Payload hỏng ngay từ đầu nên không lấy được `event_id`. Cần giữ thông tin gì để truy vết và xử lý trường hợp này? Có nên sinh ID nghiệp vụ mới rồi coi như cùng sự kiện đã được nhận diện không?

## 16. Tự đối chiếu

**Bài 1.** e103 không thể tự trở thành số hợp lệ qua thời gian chờ, nên cần cách ly và giải quyết dữ liệu/logic đọc. e105 được retry hữu hạn vì lỗi được phân loại tạm thời, rồi vào DLQ khi hết ngân sách. e106 có quyết định nghiệp vụ đã xác định và lưu audit; không tự retry tới khi yêu cầu được chấp nhận.

**Bài 2.** Attempt 2 tới hạn 10:00:05, attempt 3 là 10:00:15, attempt 4 là 10:00:35. Nếu attempt 4 thất bại, chuyển DLQ lúc 10:00:35 trong mô hình bỏ qua thời gian xử lý. Không có attempt 5 tự động trong chu kỳ này.

**Bài 3.** Có mười một attempt logic và năm công việc retry. Ba sự kiện thành công, hai vào DLQ và một từ chối đã lưu audit. Một sự kiện có thể có nhiều attempt; một attempt có thể thất bại, còn timeout có thể che một tác động đã có. Cần đếm kết quả theo danh tính và trạng thái đã xác nhận.

**Bài 4.** Commit trước có thể làm mất công việc nếu retry chưa được lưu. Publish trước có thể tạo bản sao nếu commit chưa hoàn tất và nguồn được đọc lại. Cách thứ hai cần danh tính chuyển nhánh ổn định, khử trùng/áp dụng lại an toàn và giao thức tiến độ phù hợp. Nếu hệ thống hỗ trợ giao dịch trong đúng phạm vi, có thể phối hợp hai bước trong một ranh giới được bảo vệ.

**Bài 5.** Khóa mới có thể khiến sink coi attempt 2 là thao tác khác và áp dụng thêm tác động. Khóa nên nhận diện cùng ý định tác động của sự kiện, không thay chỉ vì retry. Kết quả chưa rõ có thể cần tra cứu/đối soát; lũy đẳng phải được sink thực thi, không chỉ là một trường metadata.

**Bài 6.** Không. Hai topic có lịch đọc và xử lý riêng. Với ảnh trạng thái đầy đủ, có thể giữ phiên bản mới nhất theo hợp đồng. Với chuỗi bước bắt buộc, cần giữ/chặn hoặc phân giải bước thiếu trong miền khóa; không bỏ 42 chỉ vì 43 đã tới. Cùng khóa chỉ tạo miền routing trong từng đường, không tự tạo thứ tự chung giữa chúng.

**Bài 7.** Có bốn sự kiện thành công hiện tại, một case e103 còn chưa giải quyết và một kết quả từ chối e106. Tổng attempt logic của bộ dữ liệu là mười hai; riêng e105 là năm qua hai chu kỳ. Giữ lịch sử DLQ cùng liên kết tới kết quả redrive, tách số lịch sử với số chưa giải quyết.

**Bài 8.** Công việc có thể bị đọc/ghi lặp liên tục dù chưa tới thời điểm xử lý, gây vòng quay nóng và nhiều bản sao. Cần cơ chế delay hoặc lịch bền vững, khôi phục được, không mất công việc khi lỗi và không xả vượt năng lực khi nhiều mục đến hạn. Phải tính cả chặn đầu hàng và giới hạn bộ đệm.

**Bài 9.** Giữ byte hoặc tham chiếu raw bền vững, vị trí nguồn, thời điểm nhận, lỗi giải mã và phiên bản schema/handler có thể biết được. Dùng danh tính kỹ thuật để quản lý case. ID mới tự sinh không chứng minh danh tính nghiệp vụ gốc và không nên thay thế Event ID trong các phép hợp nhất.

## 17. Đưa chính sách lỗi vào hợp đồng vận hành

Một chính sách hoàn chỉnh cần nói rõ lỗi nào được thử lại, số lần và thời hạn ra sao, công việc chờ ở đâu, ai xử lý DLQ và bằng chứng nào cho phép redrive. Mỗi bước chuyển phải bảo vệ dữ liệu khi tiến trình lỗi giữa publish, ghi đích và commit nguồn.

Trong bài tập, retry giúp e102 thành công sau lỗi tạm thời; danh tính tác động giúp e104 không bị áp dụng hai lần sau timeout; DLQ giữ e103 và e105 để xử lý theo nguyên nhân. Redrive e105 tạo một kết quả mới được xác nhận nhưng không làm mất lịch sử chu kỳ cũ.

Khi retry, DLQ và redrive được gắn với danh tính, state bền vững và trách nhiệm vận hành, pipeline có thể tiếp tục phục vụ mà vẫn giải thích được những sự kiện chưa hoàn tất. Thành công được đánh giá ở dữ liệu và tác động cuối cùng, cùng khả năng truy vết từng công việc qua các nhánh xử lý.