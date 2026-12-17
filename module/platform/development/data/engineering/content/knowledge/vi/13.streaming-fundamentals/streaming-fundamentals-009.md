# Thiết kế cơ chế replay và khôi phục luồng

Một pipeline streaming có thể phải đọc lại dữ liệu vì tiến trình bị lỗi, vì cần sửa logic tính toán hoặc vì muốn bổ sung một bảng đích mới. Cả ba tình huống đều có thao tác đọc dữ liệu cũ, nhưng chúng không dùng cùng trạng thái khởi đầu và không có cùng cách công bố kết quả.

Thiết kế tốt cần trả lời được: đọc lại từ đâu đến đâu, khôi phục state nào, dùng phiên bản logic nào, kết quả đã ghi trước đó được xử lý ra sao và tác động nào được phép lặp. Chỉ đặt lại offset rồi chạy job chưa đủ để bảo đảm dữ liệu đúng.

Bài học xây dựng một thiết kế có nguồn lưu lại được, điểm khôi phục nhất quán, đầu ra có thể ghi lại an toàn và quy trình công bố kết quả có kiểm chứng. Các ví dụ là dữ liệu học tập, không phải hướng dẫn thực hiện thao tác reset trên một môi trường đang vận hành.

## 1. Phân biệt khôi phục, replay và backfill

### 1.1. Khôi phục sau lỗi: tiếp tục một phép tính đang chạy

Khôi phục nhằm đưa cùng một phép tính trở lại trạng thái hợp lệ rồi tiếp tục xử lý. Nguồn, state và đầu ra phải tương ứng với một điểm tiến độ nhất quán.

Ví dụ, checkpoint cho biết partition P0 sẽ đọc tiếp offset 42. State trong checkpoint phải phản ánh đúng các bản ghi đã được đưa vào phép tính trước điểm đọc tiếp đó. Nếu state mới hơn offset hoặc cũ hơn offset, đọc lại có thể cộng trùng hoặc làm thiếu dữ liệu.

Khôi phục không nhất thiết yêu cầu xử lý lại toàn bộ lịch sử. Thường chỉ đọc lại phần sau một checkpoint đủ điều kiện, nhưng phạm vi thực tế phụ thuộc độ mới của checkpoint và cơ chế commit đầu ra.

### 1.2. Replay có chủ đích: tính lại một phạm vi dữ liệu

Replay là chủ động đưa dữ liệu đã được lưu qua một phép tính. Mục đích có thể là sửa lỗi logic, kiểm tra phiên bản mới, tái tạo bảng bị mất hoặc tính lại kết quả lịch sử.

Replay có thể dùng cùng logic cũ hoặc logic mới. Nếu logic thay đổi, không được mặc định state cũ còn tương thích. Một phép tính mới có thể cần state sạch hoặc một quy trình chuyển đổi state được xác định rõ.

Một lần replay cần có phạm vi hữu hạn hoặc điều kiện dừng rõ ràng. “Đọc từ đầu” trên một nguồn vẫn đang được ghi chỉ mô tả điểm bắt đầu; nó chưa xác định đến lúc nào công việc được xem là hoàn thành.

### 1.3. Backfill: bổ sung dữ liệu còn thiếu theo mục đích nghiệp vụ

Backfill thường nói về mục tiêu bổ sung một khoảng dữ liệu lịch sử, chẳng hạn tính thêm chỉ số cho tháng trước. Nó có thể được triển khai bằng một job replay, một truy vấn theo lô hoặc một quá trình tái dựng khác.

| Tình huống | Điểm khởi đầu điển hình | Logic | Mục tiêu đầu ra |
|---|---|---|---|
| Khôi phục sau lỗi | Checkpoint nhất quán gần nhất có thể dùng | Cùng phép tính hoặc phiên bản tương thích | Tiếp tục kết quả đang có |
| Replay sửa lỗi | Tập dữ liệu lịch sử đã chốt phạm vi | Logic đã sửa, có định danh phiên bản | Kết quả thay thế hoặc điều chỉnh |
| Replay kiểm chứng | Nguồn lịch sử, đích riêng | Phiên bản ứng viên | So sánh trước khi công bố |
| Backfill chỉ số mới | Khoảng lịch sử cần bổ sung | Mô hình chỉ số mới | Tạo dữ liệu chưa từng được tính |

Phân biệt mục tiêu giúp tránh một lỗi phổ biến: dùng thao tác khôi phục kỹ thuật để thực hiện một phép tính nghiệp vụ mới mà vẫn giữ state cũ.

## 2. Những thành phần cần có để đọc lại dữ liệu đáng tin cậy

Một kiến trúc có thể tách nguồn vận chuyển ngắn hạn và kho dữ liệu gốc lâu dài:

```mermaid
flowchart LR
    A[Ứng dụng nguồn] --> B[Log hoặc broker có lưu giữ]
    B --> C[Luồng trực tiếp]
    B --> D[Kho raw bền vững]
    C --> E[State và checkpoint]
    C --> F[Kết quả trực tiếp]
    D --> G[Job replay có phạm vi]
    G --> H[Kết quả staging]
    H --> I[Kiểm chứng và công bố]
```

Sơ đồ thể hiện trách nhiệm. Một hệ thống lưu trữ có thể đảm nhận nhiều vai trò nếu bảo đảm đúng khả năng lưu giữ, truy vết và đọc lại.

### 2.1. Giữ sự kiện và thông tin nguồn

Một bản ghi đủ dùng cho replay thường cần:

- Payload gốc hoặc dạng chuẩn hóa có thể giải thích được cùng schema tương ứng.
- Danh tính sự kiện ổn định, chẳng hạn `(source, event_id)`.
- Event time có ngữ nghĩa và đơn vị rõ ràng.
- Tham chiếu nguồn như topic/log, partition, offset hoặc mã đối tượng cùng vị trí trong file.
- Metadata tiếp nhận gốc nếu nó là một phần dữ liệu cần đối soát.
- Dấu vết schema, thay đổi và xử lý ngoại lệ cần thiết để đọc đúng dữ liệu.

Nếu chỉ giữ tổng theo ngày, không thể luôn tái tạo các sự kiện riêng lẻ để tính một chỉ số mới. Nếu chỉ giữ các bản ghi đã vượt qua logic cũ, replay cũng không thể phục hồi những bản ghi đã bị logic cũ loại mà không lưu lại.

Kho raw có thể chứa nhiều lần giao của cùng sự kiện. Vì vậy, giữ raw không tự đồng nghĩa đã khử trùng. Cần phân biệt số bản ghi lưu với số sự kiện nghiệp vụ.

### 2.2. Giữ đủ lâu cho cả phát hiện và xử lý sự cố

Khả năng replay bị giới hạn bởi dữ liệu thực sự còn đọc được. Offset nhỏ nhất trong một checkpoint có thể đã nằm ngoài thời hạn lưu của broker. Khi đó, một checkpoint hợp lệ về định dạng vẫn chưa chắc có thể khôi phục từ nguồn ban đầu.

Chính sách lưu cần cân nhắc thời gian phát hiện vấn đề, điều tra, sửa logic, chạy lại và dự phòng. Một kho raw lâu dài có thể bổ sung khả năng tính lại khi log vận chuyển đã hết dữ liệu, nhưng cách ánh xạ vị trí nguồn và chống đọc chồng cần rõ ràng.

Cũng cần biết cơ chế lưu có giữ toàn bộ lịch sử hay chỉ trạng thái sau cùng của từng khóa. Một nguồn đã gộp hoặc thay thế bản ghi cũ không nhất thiết đủ để tái hiện mọi lần chuyển trạng thái trước đây.

### 2.3. Giữ phiên bản logic và các phụ thuộc

Có dữ liệu gốc chưa đủ để tái tạo cùng kết quả. Phép tính có thể còn phụ thuộc:

| Phụ thuộc | Ví dụ thay đổi kết quả |
|---|---|
| Mã nguồn và cấu hình | Thay công thức, đổi thời hạn cửa sổ hoặc quy tắc lọc |
| Schema và bộ chuyển đổi | Cùng payload được giải mã khác nhau |
| Dữ liệu tham chiếu | Phân loại sản phẩm hoặc tỷ giá đã thay đổi |
| Thời gian hệ thống | Dùng thời điểm chạy thay cho event time gốc |
| Dịch vụ ngoài | Tra cứu một giá trị hiện tại thay vì giá trị tại thời điểm sự kiện |
| Tính ngẫu nhiên | Kết quả khác nếu không kiểm soát seed hoặc nguồn ngẫu nhiên |

Replay để tái tạo lịch sử có thể cần snapshot dữ liệu tham chiếu theo thời điểm. Replay để áp dụng quy tắc hiện tại có thể chủ đích dùng bộ tham chiếu mới. Cả hai đều có thể hợp lệ, nhưng phải được ghi vào kế hoạch để người đọc hiểu ý nghĩa kết quả.

Không gọi một phép tính là tái lập được nếu nó âm thầm lấy dữ liệu tra cứu hiện tại mà không ghi lại phiên bản hoặc thời điểm truy cập.

## 3. Checkpoint phải gắn tiến độ nguồn với state và đầu ra

### 3.1. Offset không phải toàn bộ trạng thái tính toán

Offset mô tả vị trí trong một partition hoặc nguồn có thứ tự tương ứng. Nó không mô tả nội dung tổng đang giữ, tập event ID đã thấy, timer hay giao dịch ghi đích đang chờ.

Một điểm khôi phục nhất quán cần phối hợp ít nhất ba phần:

```text
Vị trí nguồn  <->  State của phép tính  <->  Trạng thái commit đầu ra
```

Trong một số engine, snapshot có thể còn chứa dữ liệu đang nằm trên đường truyền hoặc metadata điều phối. Người vận hành nên dùng cơ chế checkpoint được hỗ trợ, không tự ghép các file state và một danh sách offset thu thập ở thời điểm khác nhau.

### 3.2. Công bố rõ offset là bản cuối hay bản tiếp theo

Hai cách biểu diễn tiến độ thường dễ bị lệch một bản ghi:

- “Offset cuối đã xử lý là 41”.
- “Offset tiếp theo cần đọc là 42”.

Bài này luôn dùng **offset tiếp theo cần đọc**. Phạm vi `[40, 45)` gồm các offset 40, 41, 42, 43, 44, không gồm 45. Chỉ dùng quy ước này trong một kế hoạch giúp các phép đếm và đối chiếu nhất quán.

Trong nguồn thực, offset là vị trí, không nhất thiết liên tiếp hoặc bằng số bản ghi người dùng sẽ nhìn thấy. Các khoảng trong ví dụ được tạo liên tiếp để dễ tính. Khi kiểm tra hệ thống thật, phải theo ngữ nghĩa nguồn và cách đọc đã chọn.

### 3.3. Các cách lệch trạng thái thường gây sai

| Kết hợp không nhất quán | Hậu quả có thể xảy ra |
|---|---|
| State mới nhưng offset cũ | Đọc lại sự kiện mà state đã tính, gây tác động lặp |
| State cũ nhưng offset mới | Bỏ qua sự kiện chưa nằm trong state, gây thiếu |
| Khôi phục state đúng nhưng sink ngoài giao dịch đã ghi một phần | Phát lại có thể ghi trùng tác động ở đích |
| Đặt offset về đầu nhưng giữ dedup state cũ | Nhiều sự kiện replay bị bỏ qua ngoài ý muốn |
| Xóa state nhưng đọc tiếp ở offset hiện tại | Mất lịch sử cần cho tổng, join hoặc trạng thái thực thể |

Không nên sửa một lỗi bằng việc reset riêng một phần mà chưa xác định quan hệ của nó với hai phần còn lại.

## 4. Bộ dữ liệu thực hành

Nguồn giả định là `payments-raw`, gồm hai partition P0 và P1. Tất cả event time thuộc **ngày 2026-05-01, múi giờ UTC**. `amount` dùng cùng một đơn vị số tiền giả định, không gán tên loại tiền.

Danh tính sự kiện là `(source, event_id)`, với `source = checkout` cho toàn bộ bảng. Mỗi hàng là một lần giao được lưu ở nguồn; hàng cuối P0 là bản sao cùng nội dung nghiệp vụ của e102.

| Partition | Offset | Event ID | `event_at` | `amount` |
|---|---:|---|---|---:|
| P0 | 40 | e101 | 10:01:00 | 100 |
| P0 | 41 | e102 | 10:03:00 | 50 |
| P0 | 42 | e103 | 10:04:00 | 30 |
| P0 | 43 | e104 | 10:06:00 | 20 |
| P0 | 44 | e102 | 10:03:00 | 50 |
| P1 | 70 | e201 | 10:02:00 | 60 |
| P1 | 71 | e202 | 10:04:30 | 40 |
| P1 | 72 | e203 | 10:07:00 | 10 |

Một replay hữu hạn được chốt phạm vi:

```text
P0: [40, 45)
P1: [70, 73)
```

Phạm vi này có tám lần giao, bảy sự kiện logic khác nhau. Tổng nếu cộng mọi lần giao là 360. Sau khử trùng, tổng bằng 310.

Các cửa sổ event time năm phút là:

```text
W0 = [10:00:00, 10:05:00)
W1 = [10:05:00, 10:10:00)
```

Kết quả đối soát từ đầy đủ dữ liệu hợp lệ:

| Cửa sổ | Sự kiện logic | Tổng |
|---|---|---:|
| W0 | e101, e102, e103, e201, e202 | 280 |
| W1 | e104, e203 | 30 |

Bảng theo partition không quy định một thứ tự toàn cục giữa P0 và P1. Replay phải giữ các bảo đảm thứ tự cần thiết trong từng phạm vi nguồn, đồng thời không dựa vào một thứ tự hợp nhất ngẫu nhiên để quyết định kết quả nghiệp vụ.

## 5. Ví dụ khôi phục từ checkpoint

Giả sử checkpoint C17 đã được xác nhận bền vững và nhất quán. Nó chứa:

```text
Vị trí đọc tiếp:
    P0 -> 42
    P1 -> 71

State tổng W0:
    100 + 50 + 60 = 210

State danh tính đã thấy:
    checkout/e101
    checkout/e102
    checkout/e201
```

Các sự kiện đã nằm trong state là P0 offset 40, 41 và P1 offset 70. Chưa có sự kiện W1 trong state này. Checkpoint còn cần giữ các metadata khác mà engine yêu cầu; nội dung trên chỉ liệt kê phần dùng cho phép tính trong bài.

Giả sử sau C17, job xử lý e103 ở P0 offset 42 rồi lỗi trước khi checkpoint tiếp theo hoàn tất. Trong bộ nhớ, tổng W0 đã lên 240 nhưng checkpoint C17 vẫn giữ 210.

### 5.1. Những gì phải đọc lại

Khôi phục C17 đưa tổng W0 về 210 và vị trí đọc về P0 42, P1 71. Phần dữ liệu trong phạm vi bài tập cần xử lý tiếp là:

```text
P0: 42, 43, 44
P1: 71, 72
```

Đó là năm lần giao, trong đó P0 offset 44 vẫn là bản sao e102 đã có trong state danh tính. Bốn sự kiện mới tạo tổng tiền bổ sung:

```text
30 + 20 + 40 + 10 = 100
```

Sau khi xử lý đủ và khử trùng, tổng toàn bộ trở thành `210 + 100 = 310`. W0 bổ sung 30 và 40 để đạt 280; W1 có 20 và 10 để đạt 30.

Việc e103 được đọc lại không tự gây lỗi: state chứa tác động chưa được checkpoint của nó cũng đã được đưa về trước lần xử lý đó. Vấn đề phát sinh khi state, tiến độ hoặc đầu ra không cùng quay về một ranh giới hợp lệ.

### 5.2. Sink độc lập có thể còn tác động chưa được checkpoint

Xét riêng một ví dụ sink đếm tổng bằng phép cộng, đang có 210 tương ứng phần trước C17. Sau C17, e103 đã làm sink tăng thêm 30 thành 240, nhưng giao dịch này không được phối hợp với checkpoint.

Khi khôi phục C17 và xử lý lại e103, nếu sink lại thực hiện phép cộng +30 mà không nhận diện lần tác động cũ, nó thành 270 cho cùng tập sự kiện vốn chỉ đáng có tổng 240. Checkpoint của engine không tự làm mất phép cộng đã commit ở một hệ thống độc lập.

Các thiết kế phù hợp có thể gồm:

- Đầu ra giao dịch được commit theo ranh giới nhất quán với checkpoint, nếu các thành phần hỗ trợ.
- Bảng sự kiện đích có danh tính duy nhất và thao tác áp dụng hiệu quả một lần, cùng cơ chế cập nhật tổng phù hợp.
- Ghi giá trị tổng thay thế theo khóa cửa sổ với phiên bản và điều kiện chống bản cũ ghi đè bản mới.
- Đích trung gian có thể tái tạo, sau đó công bố kết quả đã kiểm chứng theo một giao thức rõ ràng.

Chọn một cách cần xét khả năng thật của nguồn, engine và sink. Không suy ra bảo đảm toàn tuyến chỉ từ một nhãn “đúng một lần” ở một thành phần.
## 6. Lập kế hoạch replay như một phép tính có định danh

Một replay có chủ đích nên có bản mô tả bất biến hoặc có phiên bản rõ ràng. Nó giúp việc chạy lại, tiếp tục sau lỗi và đối chiếu kết quả cùng nói về một công việc.

Ví dụ mô tả cho bộ dữ liệu trên:

```json
{
  "replay_id": "payment-rebuild-20260501-01",
  "purpose": "rebuild_five_minute_totals",
  "source": "payments-raw",
  "offset_semantics": "start_inclusive_end_exclusive",
  "partitions": [
    {"partition": "P0", "start": 40, "end": 45},
    {"partition": "P1", "start": 70, "end": 73}
  ],
  "event_time_interval": {
    "start": "2026-05-01T10:00:00Z",
    "end": "2026-05-01T10:10:00Z"
  },
  "identity_key": ["source", "event_id"],
  "logic_version": "payment-total-v2",
  "reference_data_policy": "no_external_lookup_for_fixture",
  "initial_state": "empty",
  "target": "staging.payment_totals_rebuild_01",
  "external_effects": "disabled"
}
```

Đây là dữ liệu mô tả minh họa, không phải cấu hình chuẩn của một công cụ. Một kế hoạch thực tế còn có thể ghi định danh snapshot nguồn, phiên bản schema, artifact mã nguồn, checksum cấu hình, người vận hành, đường lưu checkpoint riêng, tiêu chí nghiệm thu và cách công bố.

`replay_id` là danh tính lần chạy, không thay thế danh tính sự kiện. Nếu đưa `replay_id` vào khóa khử trùng nghiệp vụ, mỗi lần replay sẽ làm cùng sự kiện trông như một sự kiện mới. Có thể dùng nó trong khóa kỹ thuật của đích staging để cách ly lần chạy, nhưng cần giữ khóa sự kiện gốc cho đối soát và hợp nhất.

### 6.1. Chốt điểm kết thúc trước khi bắt đầu

Với nguồn còn hoạt động, cần chụp vị trí kết thúc cho mỗi partition tại một thời điểm đã xác định. Replay hữu hạn trong ví dụ dừng trước P0 offset 45 và P1 offset 73, kể cả khi sau đó xuất hiện thêm dữ liệu ở các offset cao hơn.

Nếu điểm kết thúc liên tục chạy theo đầu nguồn, công việc có thể không bao giờ đạt trạng thái hoàn thành. Nếu danh sách partition thay đổi trong khi replay, kế hoạch phải nói rõ partition mới thuộc lần chạy này hay một phạm vi bổ sung khác.

Các mốc offset theo partition tạo một phạm vi đọc xác định. Chúng chưa tự bảo đảm một snapshot nghiệp vụ nhất quán trên mọi bảng hoặc giao dịch của nguồn. Nếu yêu cầu dữ liệu nhất quán tại cấp giao dịch hay nhiều nguồn, cần tín hiệu hoặc cơ chế snapshot phù hợp thay vì mặc định các end offset được chụp gần nhau đã đủ.

Trước khi chạy, kiểm tra vị trí bắt đầu vẫn còn đọc được và cách biểu diễn vị trí nguồn đúng. Một bản kế hoạch ghi offset đẹp nhưng dữ liệu đã hết hạn không phải kế hoạch có thể thực thi.

### 6.2. Phạm vi nguồn và phạm vi event time khác nhau

Phạm vi offset cho biết những lần giao sẽ được đọc. Khoảng event time cho biết kết quả nghiệp vụ nào cần tính. Chúng không tương đương vì dữ liệu có thể sai thứ tự hoặc đến muộn.

Một sự kiện của W0 có thể nằm ở offset cao hơn điểm kết thúc đã chụp. Khi đó, replay trên phạm vi hiện tại không có sự kiện ấy dù bộ lọc event time của nó bao trùm W0. Để công bố kết quả, cần nói rõ kết quả dựa trên dữ liệu đã có tới mốc nào và chính sách bổ sung sau đó.

Tương tự, bắt đầu đọc tại offset tương ứng gần 10:00 chưa chắc đủ cho một phép join cần sự kiện trước 10:00. Phạm vi đầu vào có thể phải mở rộng để làm nóng state, nạp trạng thái ban đầu hoặc cung cấp dữ liệu tham chiếu. Kết quả công bố vẫn có thể chỉ nằm trong `[10:00, 10:10)`.

Tách hai khái niệm giúp tránh cả thiếu dữ liệu ngữ cảnh lẫn ghi thừa kết quả ngoài phạm vi muốn sửa.

### 6.3. Chọn state khởi đầu theo ý nghĩa phép tính

Replay toàn bộ phạm vi trong ví dụ dùng state rỗng. Nó đọc lại tám lần giao và tạo tổng mới từ đầu. Nếu bắt đầu từ P0 40, P1 70 mà dùng state C17 có sẵn tổng 210, phép tính không còn là tính lại sạch; các tác động trước checkpoint có thể bị tính lại hoặc bị dedup state bỏ qua theo cách không mong muốn.

Có thể khởi đầu từ snapshot trước phạm vi lỗi để giảm lượng đọc, nhưng snapshot đó phải:

- Đúng phiên bản hoặc tương thích với logic sẽ chạy.
- Có tiến độ nguồn được xác định và còn dữ liệu để đọc tiếp.
- Chứa đủ state cần cho cửa sổ, join, danh tính và timer liên quan.
- Không chứa sẵn phần kết quả mà thiết kế dự định tính lại theo một cách khác.

Nếu thay mô hình state hoặc thay định nghĩa chỉ số, cần đánh giá chuyển đổi state. “Job khởi động được” không chứng minh state cũ có cùng ý nghĩa nghiệp vụ với logic mới.

### 6.4. Cho phép tiếp tục chính lần replay sau lỗi

Một replay dài cũng cần checkpoint và metadata tiến độ riêng. Nếu nó lỗi giữa chừng, tiếp tục từ checkpoint của **lần replay đó**, đi cùng state và đích staging tương ứng.

Không lấy checkpoint của luồng trực tiếp chỉ vì nó mới hơn. Hai job có thể khác phạm vi, state khởi đầu, logic và giao thức đầu ra.

Khi tiếp tục, đối chiếu định danh kế hoạch, snapshot đầu vào, phiên bản logic, cấu hình, đích và checkpoint. Nếu một thành phần đã đổi, cần quyết định đó là tiếp tục cùng công việc hay khởi tạo một lần tính mới. Ghi nhận rõ giúp tránh một bảng staging chứa kết quả của nhiều giả định trộn lẫn.

## 7. Kiểm soát danh tính, thứ tự và phụ thuộc thời gian

### 7.1. Giữ danh tính và event time gốc

Trong replay, e102 vẫn là e102 ở cả hai offset P0 41 và 44. Không sinh ID nghiệp vụ mới cho mỗi lần đọc lại. Timestamp nghiệp vụ vẫn là 10:03:00, không thay bằng thời điểm chạy replay.

Có thể ghi thêm `replayed_at`, `replay_id` và mã lần đọc để quan sát vận hành. Nếu cần giữ thời điểm tiếp nhận ban đầu, hãy tách nó với thời điểm tiếp nhận của job replay. Ghi đè metadata cũ bằng timestamp mới có thể làm mất dấu độ trễ thật của lần xử lý ban đầu.

Khử trùng theo danh tính sự kiện phải phân biệt bản sao và cập nhật hợp lệ. Cùng một mã thực thể nhưng khác sự kiện không tự là bản sao. Cùng event ID mà payload nghiệp vụ khác nhau phải có quy tắc phiên bản hoặc xử lý xung đột, không được âm thầm giữ một hàng bất kỳ.

### 7.2. Không mặc định TTL của luồng trực tiếp đủ cho lịch sử

Một state khử trùng chỉ giữ 24 giờ có thể bảo vệ retry ngắn hạn nhưng không đủ cho replay tháng trước. Khi danh tính cũ đã bị xóa, cùng sự kiện có thể được coi là mới ở đường trực tiếp.

Replay sạch vào staging có thể khử trùng trong toàn phạm vi cần tính hoặc dùng tập sự kiện chuẩn có khóa duy nhất. Hợp nhất vào đích chính cần bảo vệ danh tính ở đúng phạm vi lưu trữ nghiệp vụ, không chỉ dựa vào TTL của một operator đang chạy.

Không tăng TTL vô hạn mà không xét chi phí. Chọn nơi giữ danh tính dài hạn, phạm vi đối soát và quy tắc ghi đích là một quyết định kiến trúc.

### 7.3. Kết quả không nên phụ thuộc thứ tự hợp nhất ngẫu nhiên

Phép cộng các sự kiện đã xác định là độc lập về mặt nghiệp vụ có thể được thực hiện theo nhiều thứ tự mà vẫn có cùng tổng số học trong mô hình số phù hợp. Tuy nhiên, phép cập nhật “trạng thái mới nhất” cần phiên bản hoặc thứ tự có thẩm quyền.

Nếu replay hai partition nhanh chậm khác lần chạy đầu, quy tắc “hàng đến sau thắng” có thể cho trạng thái khác. Cần dùng số thứ tự nguồn, phiên bản theo thực thể hoặc một quy tắc chọn rõ ràng. Timestamp bằng nhau cũng cần cách phân giải nếu kết quả phụ thuộc bản ghi được chọn.

Ngay cả với tổng, phép tính số thực có thể có khác biệt làm tròn theo thứ tự cộng. Với số tiền, cần kiểu dữ liệu và quy tắc làm tròn phù hợp hợp đồng; bộ dữ liệu trong bài dùng số nguyên nên không có khác biệt đó.

## 8. Watermark và cửa sổ trong replay

Replay có thể đưa nhiều giờ event time qua operator chỉ trong vài phút processing time. Vì thế, không dùng đồng hồ hiện tại để đổi event time lịch sử thành thời gian mới nhằm làm dữ liệu “đỡ trễ”. Cách đó thay đổi ý nghĩa cửa sổ cần tính.

### 8.1. Dùng tiến độ riêng cho phép tính lại

Nếu đưa dữ liệu cũ vào cùng operator của luồng trực tiếp, watermark hiện tại có thể đã vượt xa cửa sổ lịch sử. Sự kiện replay sẽ bị chuyển muộn hoặc không còn state để cập nhật, tùy chính sách của engine.

Một job replay cách ly có state và tiến độ riêng cho phép tính lại lịch sử theo hợp đồng đã chọn. Nó cũng tránh làm backlog hoặc tiến độ của luồng trực tiếp bị nhiễu bởi dữ liệu cũ.

Cách ly không tự bảo đảm mọi cửa sổ đều nhận đủ dữ liệu. Nếu một partition của replay được đọc quá nhanh còn partition khác chậm, watermark cần được hợp nhất đúng. Nếu chính sách chấp nhận trễ vẫn quá chặt, replay cũng có thể bỏ tác động của dữ liệu thuộc cùng phạm vi lịch sử.

Có thể chọn một phép tính theo lô trên tập hữu hạn đã chốt, hoặc cấu hình một job streaming hữu hạn với cơ chế hoàn tất phù hợp. Lựa chọn phụ thuộc mục tiêu: tái tạo chính hành vi trực tuyến cũ hay tính tổng đối soát từ tập sự kiện đầy đủ. Hai mục tiêu này có thể cố ý cho kết quả khác nhau.

### 8.2. Tái hiện hành vi cũ khác với tính kết quả đầy đủ

Nếu muốn nghiên cứu tại sao dashboard ban đầu thiếu một sự kiện, có thể cần thứ tự quan sát gốc, các mốc watermark và chính sách loại muộn khi đó. Chỉ có event time không đủ để tái hiện chính xác lịch sử phát kết quả.

Nếu muốn sửa báo cáo theo toàn bộ dữ liệu hợp lệ hiện có, có thể tổng hợp lại theo event time mà không giữ nguyên quyết định loại muộn của luồng cũ. Kết quả này là một bản đối soát mới, cần nguồn dữ liệu và mốc chốt rõ ràng.

Với bộ dữ liệu của bài, các tổng W0 bằng 280 và W1 bằng 30 là kết quả khử trùng từ toàn bộ phạm vi được giao. Chúng không được suy ra từ một mô phỏng thứ tự đến hay watermark gốc, vì bài không cung cấp lịch sử quan sát đó.

### 8.3. Hoàn thành đọc chưa chắc đã hoàn thành phát kết quả

Khi replay đạt tất cả end offset, vẫn có thể còn state, kết quả chờ flush, giao dịch sink chưa commit hoặc các bước đối soát chưa chạy.

Nguồn hữu hạn và engine có thể có cách phát tín hiệu kết thúc để hoàn tất cửa sổ. Cần dùng cơ chế được hỗ trợ và xác nhận đầu ra đã bền vững; không chèn sự kiện nghiệp vụ giả với timestamp tương lai để ép watermark.

Trạng thái hoàn thành của lần replay nên bao gồm cả đọc đủ đầu vào, xử lý hết phần trong bộ đệm, ghi đích thành công và kiểm chứng đầu ra. Một thanh tiến độ offset đạt 100% chỉ chứng minh một phần của quá trình.

## 9. Cách ly kết quả và công bố có kiểm soát

### 9.1. Tính vào staging trước khi thay kết quả đang dùng

Một đích staging theo `replay_id` giúp xem số lượng, tổng, khóa trùng và chênh lệch trước khi ảnh hưởng người dùng. Nó cũng cho phép hủy một lần replay sai mà không phải đoán xem những hàng nào trong đích chính do lần chạy đó tạo ra.

Với bài tập, các điều kiện kiểm chứng trực tiếp là:

```text
Phạm vi đọc: P0 [40,45), P1 [70,73)
Số lần giao: 8
Số sự kiện logic: 7
Bản sao cùng nội dung: 1
Tổng sau khử trùng: 310
W0: 280
W1: 30
```

Đây là các giá trị suy ra từ dữ kiện, không phải kết quả benchmark hoặc một job đã thực thi. Với nguồn thực, không dùng độ dài khoảng offset làm số hàng kỳ vọng nếu nguồn không bảo đảm offset liên tiếp nhìn thấy được.

Ngoài các con số, cần kiểm tra cấu trúc khóa, schema, tập dữ liệu tham chiếu, dữ liệu bị loại và phạm vi công bố. Một tổng đúng có thể che giấu hai lỗi bù trừ nhau; không dùng tổng tiền làm bằng chứng duy nhất.

### 9.2. Chọn đơn vị công bố phù hợp

Có thể công bố bằng một trong các cách sau tùy nền tảng:

| Cách công bố | Điều kiện cần kiểm soát |
|---|---|
| Chuyển một tham chiếu hoặc view tới snapshot mới | Snapshot mới hoàn chỉnh; thao tác chuyển có tính nhất quán phù hợp |
| Thay thế một tập partition kết quả | Candidate đầy đủ và có thẩm quyền cho đúng phạm vi bị thay |
| Hợp nhất theo khóa với phiên bản | Quy tắc khóa, cập nhật và chống bản cũ ghi đè bản mới rõ ràng |
| Phát điều chỉnh có định danh | Mỗi điều chỉnh tạo tác động một lần, có thể truy vết và đối soát |

Chỉ thay toàn bộ một cửa sổ bằng candidate khi candidate có đủ dữ liệu cho cửa sổ theo hợp đồng đã công bố. Nếu replay chỉ chứa vài sự kiện, ghi đè tổng cửa sổ bằng tổng của phần nhỏ đó sẽ làm mất dữ liệu khác.

Dữ liệu đã không còn xuất hiện trong candidate cũng cần được xét. Một phép `UPSERT` chỉ cập nhật các khóa hiện diện không tự xóa hàng cũ không còn hợp lệ. Cách thay phạm vi hoặc xử lý xóa phải phản ánh đúng mục tiêu sửa lỗi.

### 9.3. Không để replay và luồng trực tiếp tranh ghi không có quy tắc

Giả sử replay đã chốt điểm kết thúc tại P0 45, P1 73 nhưng nguồn tiếp tục nhận thêm sự kiện. Candidate phản ánh phạm vi đã chốt; luồng trực tiếp có thể đã công bố một bản mới hơn cho cùng khóa.

Nếu replay đơn giản ghi đè sau cùng, nó có thể làm mất đóng góp mới. Ngược lại, nếu cộng candidate vào tổng đang chạy, các sự kiện cũ có thể bị tính hai lần.

Có thể chọn một cửa sổ bảo trì với hàng rào ghi, công bố snapshot rồi tiếp tục từ mốc bàn giao; hoặc bắt kịp phần dữ liệu sau điểm chốt theo một giao thức nhất quán; hoặc hợp nhất vào tập sự kiện chuẩn có danh tính để tính lại kết quả. Mỗi cách đều cần xác định ai là bên có quyền ghi, phạm vi đã tính tới đâu và xử lý retry thế nào.

Một hàng rào điều phối hoặc lease có phiên bản có thể ngăn một job cũ tiếp tục ghi sau khi quyền công bố đã chuyển. Nó cần được gắn với cơ chế đích; chỉ ghi chú “job cũ đã dừng” trong runbook không đủ nếu tiến trình đó vẫn còn khả năng ghi.

Phạm vi offset, phiên bản kết quả và quyền ghi nên được lưu cùng bằng chứng công bố. Điều đó giúp phát hiện một bản kết quả cũ tới sau và hỗ trợ khôi phục khi cutover không hoàn tất.
## 10. Kiểm soát tác động bên ngoài

Một pipeline có thể vừa ghi bảng phân tích vừa gửi thông báo, gọi API hoặc tạo yêu cầu tác nghiệp. Replay dữ liệu lịch sử không tự đồng nghĩa người vận hành muốn lặp lại tất cả các tác động đó.

Nên tách tính toán trạng thái và kết quả dữ liệu với việc phát tác động bên ngoài. Chế độ replay trong kế hoạch minh họa tắt tác động bên ngoài, chỉ tạo dữ liệu staging.

Nếu mục tiêu là bổ sung các tác động thực sự bị thiếu, cần một quy trình riêng có danh tính thao tác, điều kiện hợp lệ và khả năng nhận diện việc đã thực hiện. Ví dụ, tạo lại một sự kiện dẫn tới thông báo không có nghĩa phải gửi thêm cùng thông báo cho người dùng.

Một khóa lũy đẳng cần được bên nhận hiểu và lưu trong thời hạn phù hợp. Đặt header có tên “idempotency key” nhưng bên nhận không thực thi quy tắc đó không tạo ra bảo đảm.

Khi không biết một yêu cầu bên ngoài đã thành công hay chưa, retry mù có thể tạo tác động kép. Cần tra cứu trạng thái theo mã thao tác, đối soát hoặc đi qua cơ chế giao dịch/điều phối mà các thành phần hỗ trợ. Đây cũng là lý do phải lưu bằng chứng đầu ra, thay vì chỉ lưu rằng mã xử lý đã chạy qua dòng gọi API.

## 11. Runbook khôi phục và replay

### 11.1. Trình tự khôi phục sau lỗi

1. **Xác định điểm khôi phục.** Chọn checkpoint đã được xác nhận, kiểm tra khả năng truy cập state, tính tương thích của phiên bản job và phạm vi dữ liệu nguồn còn lưu.
2. **Xác định tình trạng đầu ra.** Biết giao dịch nào đã commit, đang chờ hoặc cần hủy theo cơ chế hỗ trợ. Giữ thông tin về các tác động đã có ở sink độc lập.
3. **Ngăn hai tiến trình cùng giữ quyền ghi.** Xác nhận cơ chế điều phối và hàng rào ghi, nhất là khi một tiến trình cũ có thể chưa dừng hẳn.
4. **Khôi phục cùng một ranh giới.** Nạp checkpoint và các vị trí nguồn đi kèm bằng cơ chế của hệ thống; không trộn state từ snapshot khác.
5. **Đọc lại và bắt kịp.** Theo dõi lỗi, backlog, tỷ lệ bản sao, tiến độ watermark, state và commit đầu ra.
6. **Xác nhận phục hồi.** Kiểm tra tiến độ tiếp tục, đầu ra đúng hợp đồng và không có khoảng nguồn bị bỏ qua; lưu bằng chứng về checkpoint đã dùng.

Đối với phép tính ở mục 5, giả định state danh tính trong C17 vẫn hiệu lực và chính sách cửa sổ cho phép nhận các sự kiện còn lại của bài. Nếu trong hệ thống thật chúng đã vượt hạn, kế hoạch khôi phục phải xử lý nhánh dữ liệu muộn và đối soát thay vì chỉ kỳ vọng tổng trực tuyến tự đạt 310.

Không xóa checkpoint gần nhất chỉ vì lần khởi động đầu tiên thất bại. Trước hết cần xác định lỗi quyền truy cập, dữ liệu nguồn, tương thích state hay cấu hình. Xóa bằng chứng khôi phục có thể biến sự cố ngắn thành việc phải tái tạo toàn bộ dữ liệu.

### 11.2. Trình tự replay có chủ đích

1. **Viết kế hoạch.** Xác định mục tiêu, phạm vi nguồn, khoảng kết quả, snapshot phụ thuộc, logic, state khởi đầu và tiêu chí hoàn thành.
2. **Kiểm tra khả năng đọc.** Xác nhận dữ liệu còn tồn tại, schema đọc được và phạm vi có đủ ngữ cảnh cho phép tính.
3. **Chuẩn bị cách ly.** Dùng danh tính job, checkpoint, đích staging và quyền ghi phù hợp; kiểm soát tác động ngoài.
4. **Chạy theo phạm vi đã chốt.** Giới hạn tài nguyên và theo dõi tiến độ theo từng partition hoặc đối tượng nguồn.
5. **Kiểm chứng candidate.** Kiểm tra phạm vi, danh tính, xung đột, tổng hợp, dữ liệu bị loại và chênh lệch có giải thích.
6. **Công bố bằng giao thức đã chọn.** Điều phối với luồng trực tiếp, xác định phiên bản và quyền ghi; giữ khả năng quay lại snapshot trước nếu nền tảng cho phép.
7. **Theo dõi sau công bố.** Kiểm tra người tiêu thụ thấy đúng bản kết quả, không có job cũ ghi đè và không phát sinh tác động lặp.

Nếu replay thất bại trước công bố, dừng ở staging và giữ đủ thông tin để tiếp tục hoặc loại bỏ lần chạy. Nếu lỗi xuất hiện trong lúc công bố, xử lý theo trạng thái commit thật của đích, không chỉ chạy lại toàn bộ bước ghi với hy vọng nó sẽ tự đúng.

### 11.3. Bằng chứng nên lưu cho mỗi lần chạy

Có thể lưu kế hoạch có phiên bản, định danh artifact logic, nguồn dữ liệu, mốc đọc, checkpoint, thống kê đầu vào/đầu ra, lỗi, quyết định công bố và snapshot kết quả. Thông tin này thuộc metadata vận hành, không nên bị trộn vào khóa sự kiện nghiệp vụ.

Một trạng thái công việc có thể đi qua:

```text
PLANNED -> RUNNING -> INPUT_COMPLETE -> VALIDATED -> PUBLISHED
                  \-> FAILED
```

Trạng thái `INPUT_COMPLETE` chỉ nói đã đọc đủ phạm vi. Chuyển sang `VALIDATED` cần đầu ra hoàn tất cùng kiểm chứng; `PUBLISHED` cần việc công bố đã được xác nhận. Các hệ thống có thể dùng tên khác, nhưng nên giữ sự phân biệt này.

## 12. Tính khả năng bắt kịp và giới hạn tài nguyên

Khôi phục không hoàn tất về mặt phục vụ nếu job chạy lại được nhưng backlog tiếp tục tăng. Cần đủ năng lực xử lý phần tích lũy trong khi nguồn vẫn phát dữ liệu mới.

Giả sử trong một mô hình đơn giản:

```text
λ = 1.000 lần giao/giây từ nguồn
μ = 1.500 lần giao/giây xử lý bền vững sau khôi phục
thời gian dừng = 30 phút = 1.800 giây
```

Bỏ qua các biến động và chi phí khởi động, backlog ban đầu là:

```text
B = λ × thời gian dừng
  = 1.000 × 1.800
  = 1.800.000 lần giao
```

Khi job hoạt động lại, tốc độ giảm backlog không phải 1.500 mà là:

```text
μ - λ = 500 lần giao/giây
```

Thời gian bắt kịp ước tính:

```text
B / (μ - λ) = 1.800.000 / 500 = 3.600 giây = 60 phút
```

Nếu `μ <= λ`, backlog không giảm trong mô hình này. Cần tăng năng lực thực, giảm đầu vào bằng cơ chế được hỗ trợ hoặc thay đổi yêu cầu phục hồi. Không thể chỉ giảm khoảng checkpoint để giải quyết thiếu năng lực xử lý.

Các số trên là giả định tính toán, không phải đo hiệu năng công cụ. Trong hệ thống thật, chi phí giải mã, state, join, shuffle, checkpoint và sink có thể giới hạn tốc độ khác nhau. Đọc từ kho raw còn chia sẻ băng thông lưu trữ; replay cũng có thể tranh tài nguyên với luồng trực tiếp.

Giới hạn tốc độ replay nên dựa vào khả năng của cả đường đọc và đường ghi. Chạy nhanh nguồn nhưng làm sink quá tải có thể tăng retry, lỗi và thời gian tổng thể. Một tiến độ vừa đủ ổn định thường dễ kiểm soát hơn một đợt bùng lưu lượng không có điều tiết.

### 12.1. RTO và RPO trong ngữ cảnh dữ liệu

Mục tiêu thời gian phục hồi cần bao gồm khởi động, nạp state, đọc lại, bắt kịp và xác nhận đầu ra, theo định nghĩa dịch vụ. Job bắt đầu chạy lại sau vài phút không có nghĩa dashboard đã có dữ liệu mới đến hiện tại.

Mức mất dữ liệu có thể chấp nhận cũng không chỉ do chu kỳ checkpoint quyết định. Nếu nguồn còn giữ đủ dữ liệu và đầu ra được khôi phục nhất quán, có thể đọc lại phần chưa checkpoint. Nếu dữ liệu nguồn đã hết hạn hoặc tác động đích không thể đối soát, checkpoint thường xuyên hơn chưa chắc giải quyết được khoảng mất đó.

Cần viết rõ mốc phục hồi nào người dùng quan tâm: luồng hoạt động lại, kết quả bắt kịp hay báo cáo đã đối soát. Từ đó mới chọn lưu giữ, checkpoint và năng lực phù hợp.

## 13. Quan sát và kiểm chứng vận hành

| Nhóm | Dữ liệu cần quan sát | Ý nghĩa |
|---|---|---|
| Phạm vi đầu vào | Start, end và vị trí đã đọc theo từng partition | Chứng minh tiến độ trong phạm vi đã chốt |
| Danh tính | Lần giao, sự kiện duy nhất, bản sao, xung đột | Phân biệt lưu lượng với dữ liệu nghiệp vụ |
| State | Checkpoint đã xác nhận, dung lượng, timer, watermark | Xác định khả năng tiếp tục và phần chưa phát |
| Đầu ra | Giao dịch commit, khóa kết quả, phiên bản, lỗi ghi | Biết dữ liệu nào đã bền vững |
| Hiệu năng | Tốc độ xử lý, backlog, băng thông, thời gian checkpoint | Dự báo bắt kịp và phát hiện nút thắt |
| Chất lượng | Số hàng bị loại, chênh lệch theo cửa sổ, dữ liệu quá trễ | Giải thích khác biệt với kết quả kỳ vọng |
| Công bố | Snapshot được chọn, quyền ghi, mốc bàn giao | Ngăn bản cũ hoặc job khác thay kết quả ngoài ý muốn |

Trong bộ dữ liệu thực hành, một bản sao e102 là hành vi đã biết. Việc có tám lần giao nhưng bảy sự kiện không phải lỗi mất một sự kiện. Ngược lại, tổng 360 sẽ cho thấy bản sao đã tạo tác động thừa nếu mục tiêu là tổng theo sự kiện logic.

Kiểm chứng nên xem theo cửa sổ và khóa, đồng thời truy ngược được tập sự kiện. Chỉ so tổng toàn kỳ 310 không thể loại trừ khả năng một sự kiện bị đưa nhầm cửa sổ và một lỗi khác bù lại số tiền.

Trước khi áp dụng rộng, có thể diễn tập các tình huống lỗi tại ranh giới đọc, cập nhật state, ghi đầu ra và checkpoint trong môi trường phát triển. Một phép kiểm chứng có giá trị phải tạo lại được tình huống lỗi, rồi xác nhận không mất sự kiện hoặc tăng tác động sau khôi phục; chỉ khởi động job thành công chưa đủ.
## 14. Bài tập tự thực hành

Các câu hỏi dùng bộ dữ liệu ở mục 4 và checkpoint C17 ở mục 5. Mỗi thay đổi được mô tả là một tình huống độc lập, không cộng dồn vào các câu khác.

### Bài 1: Kiểm tra phạm vi replay

Liệt kê các offset thuộc P0 `[40,45)` và P1 `[70,73)`. Tính số lần giao, số sự kiện logic và tổng trước/sau khử trùng. Offset nào chứa bản sao?

### Bài 2: Khôi phục từ C17

Liệt kê phần cần đọc lại trong phạm vi bài tập. Có bao nhiêu lần giao và bao nhiêu sự kiện mới so với state C17? Tính phần tiền bổ sung vào W0, W1 và tổng sau khôi phục.

### Bài 3: Reset offset nhưng giữ state

Một người đặt vị trí đọc về P0 40, P1 70 nhưng giữ state C17. Người đó nói đang “tính lại sạch từ đầu”. Hãy chỉ ra vì sao mô tả này sai và điều gì cần xác định trước khi thực hiện một replay đầy đủ.

### Bài 4: Tác động đã ghi ở sink

Sau C17, e103 đã làm một sink độc lập tăng từ 210 lên 240. Job lỗi và đọc lại e103 từ C17. Nếu sink cộng thêm 30 lần nữa, nó cho kết quả gì cho cùng phần dữ liệu? Nêu hai hướng thiết kế để tránh tác động lặp.

### Bài 5: Sự kiện tới sau điểm chốt

Sau khi kế hoạch chốt P0 end = 45, nguồn có thêm e105 ở offset 45 với event time 10:04:00 và số tiền 15. Lần replay hiện tại có đọc e105 không? Có thể tiếp tục gọi 280 là tổng đầy đủ tuyệt đối của W0 hay cần mô tả phạm vi thế nào?

### Bài 6: Thời gian và danh tính trong replay

Một job tạo event ID mới và thay event time bằng thời điểm replay cho mọi hàng lịch sử. Hai thay đổi này gây vấn đề gì khi hợp nhất vào dữ liệu nghiệp vụ? Những thông tin mới nên được ghi ở đâu?

### Bài 7: Công bố candidate khi luồng trực tiếp vẫn chạy

Candidate phản ánh dữ liệu tới P0 45, P1 73. Luồng trực tiếp đã tính thêm dữ liệu sau các mốc này. Vì sao ghi đè candidate vào cùng khóa kết quả hoặc cộng toàn bộ candidate vào tổng hiện tại đều có thể sai? Cần có loại thông tin điều phối nào?

### Bài 8: Bắt kịp backlog

Giữ backlog 1.800.000 lần giao và lưu lượng mới 1.000 lần giao/giây, nhưng năng lực xử lý chỉ đạt 1.000 lần giao/giây. Theo mô hình đơn giản, mất bao lâu để giảm backlog về 0? Giải thích thay vì chia backlog cho tốc độ xử lý.

### Bài 9: Hoàn thành công việc

Replay đã đọc tới tất cả end offset nhưng sink còn giao dịch chưa commit và một cửa sổ chưa phát kết quả. Công việc nên được đánh dấu đã công bố hay chưa? Nêu hai điều kiện còn thiếu.

## 15. Tự đối chiếu

**Bài 1.** P0 có 40, 41, 42, 43, 44; P1 có 70, 71, 72. Có tám lần giao, bảy sự kiện logic. P0 offset 44 là bản sao e102 của offset 41. Tổng mọi lần giao là 360; tổng sau khử trùng là 310.

**Bài 2.** Đọc P0 42, 43, 44 và P1 71, 72: năm lần giao, bốn sự kiện mới. e102 ở P0 44 đã có trong state danh tính. W0 thêm `30 + 40 = 70` để đạt 280; W1 thêm `20 + 10 = 30`; tổng cuối là 310 theo giả định tiếp nhận của ví dụ.

**Bài 3.** State C17 đã có tổng 210 và ba danh tính sự kiện, nên không phải state sạch. Cần chọn tính lại toàn bộ từ state rỗng hoặc tiếp tục từ một snapshot tương thích với đúng vị trí đọc đi kèm. Phải xác định cách đối xử với kết quả cũ ở sink, không chỉ đổi offset.

**Bài 4.** Sink thành 270 trong khi tổng đúng cho cùng phần dữ liệu là 240. Có thể phối hợp commit đầu ra với checkpoint, hoặc dùng thao tác lũy đẳng/nhận diện sự kiện ở đích cùng cơ chế cập nhật tổng phù hợp. Ghi tổng thay thế có phiên bản cũng là một hướng khi nó được thiết kế để chống bản cũ ghi đè và xử lý retry.

**Bài 5.** Không đọc e105 vì end offset 45 là điểm loại trừ. Số 280 là tổng W0 theo tập dữ liệu đã chốt của lần replay, không phải cam kết đã có mọi sự kiện sẽ xuất hiện. Nếu bổ sung e105 như một sự kiện mới hợp lệ và không có dữ liệu nào khác thay đổi, tổng đối soát W0 sẽ là 295 trong một phạm vi mới.

**Bài 6.** ID mới làm mất khả năng nhận diện cùng một sự kiện, có thể gây tác động lặp. Event time mới đưa lịch sử vào cửa sổ khác và thay đổi ý nghĩa báo cáo. Giữ danh tính và event time gốc; bổ sung `replay_id`, `replayed_at` cùng metadata lần chạy ở các trường riêng.

**Bài 7.** Ghi đè có thể xóa đóng góp mới, còn cộng candidate có thể cộng lại lịch sử đã có. Cần mốc phạm vi đã tính, phiên bản kết quả, quyền ghi và giao thức bàn giao hoặc hợp nhất nhất quán. Không để thứ tự hoàn thành job tự quyết định bản kết quả có thẩm quyền.

**Bài 8.** Không bắt kịp nếu các tốc độ giữ nguyên, vì năng lực giảm backlog bằng `1.000 - 1.000 = 0`. Toàn bộ năng lực chỉ đủ xử lý lượng mới. Cần thay đổi năng lực hoặc điều kiện đầu vào trong một kế hoạch được kiểm soát.

**Bài 9.** Chưa. Cần hoàn tất xử lý/phát kết quả và xác nhận đầu ra bền vững; sau đó kiểm chứng candidate cùng thực hiện giao thức công bố. Đọc đủ nguồn chỉ cho phép ghi nhận đã hoàn tất đầu vào.

## 16. Những quyết định cần có trong thiết kế

Một cơ chế khôi phục đáng tin cậy gắn vị trí nguồn, state và đầu ra vào cùng ranh giới hợp lệ. Một cơ chế replay đáng tin cậy xác định tập dữ liệu, logic, phụ thuộc và state khởi đầu, rồi tạo kết quả có thể kiểm chứng trước khi thay kết quả người dùng đang sử dụng.

Trong cả hai trường hợp, cần giữ danh tính sự kiện, kiểm soát tác động lặp và biết dữ liệu nào còn đọc lại được. Phạm vi nguồn, watermark, checkpoint và phiên bản kết quả giải quyết các câu hỏi khác nhau; không dùng một trong số chúng để thay thế toàn bộ phần còn lại.

Với bộ dữ liệu của bài, cùng một tập tám lần giao có thể được khôi phục từ state 210 để tiếp tục tính hoặc được replay từ state rỗng để tái tạo. Khi phạm vi, khử trùng và cách ghi đích được giữ nhất quán, cả hai cách đều có thể tạo kết quả W0 bằng 280 và W1 bằng 30 mà không biến việc đọc lại thành tác động nghiệp vụ mới.