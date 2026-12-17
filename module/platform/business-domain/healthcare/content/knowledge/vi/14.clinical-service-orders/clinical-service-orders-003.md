# Vòng đời chỉ định từ nháp đến tiếp nhận, hoàn thành hoặc hủy

> **Trọng tâm bài học:** Mô hình hóa vòng đời chỉ định từ nháp, gửi và tiếp nhận đến đóng hoàn thành hoặc hủy có căn cứ, đồng thời giữ riêng năm trục yêu cầu, thực hiện, bản kết quả, giao nhận và tài chính. **Nguyên tắc cốt lõi:** Mỗi thay đổi phải có đúng người có quyền, bằng chứng và phiên bản; gửi lặp không tạo dịch vụ mới, còn hủy hoặc sửa sai không được xóa phần đã thực hiện và chứng từ gốc.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Đặt đúng ranh giới giữa hồ sơ người bệnh, lịch hẹn, lượt, chỉ định, công việc thực hiện và bản kết quả.
- Lập bảng chuyển trạng thái, chỉ rõ ai được chuyển, tín hiệu nào làm căn cứ và điều kiện nào phải được kiểm tra.
- Tách trạng thái yêu cầu, thực hiện, bản kết quả, việc giao nhận và tài chính thay vì dùng chung một trạng thái “hoàn tất”.
- Mô tả được gửi lặp, hủy trước thực hiện, đề nghị hủy sau khi đã bắt đầu và yêu cầu hủy sau hoàn thành mà không xóa sự thật đã xảy ra.
- Đối soát được số lượng dịch vụ, chứng từ điều chỉnh, phần người bệnh, phần bảo hiểm và dòng tiền từ dữ kiện giả lập.

## 1. Bối cảnh và phạm vi

> **Phạm vi:** Bài học thuộc phân tích nghiệp vụ vận hành cơ sở y tế. Toàn bộ mã, vai trò, giá tiền và tình huống bên dưới là giả lập. Bài không xác định khi nào cần chỉ định dịch vụ, không đưa tiêu chí chuyên môn, chẩn đoán hay điều trị. Quyết định thuộc thẩm quyền chuyên môn chỉ được hệ thống ghi nhận từ người có quyền, không được suy ra từ quy tắc hành chính trong bài.

Một chỉ định không đơn thuần là một dòng dịch vụ có ô “đã xong”. Nó là yêu cầu có người chịu trách nhiệm, phạm vi công việc, nơi tiếp nhận và lịch sử thay đổi. Trong khi yêu cầu đã được tiếp nhận, công việc có thể chưa bắt đầu; công việc đã hoàn thành nhưng bản kết quả chưa phát hành; bản kết quả đã phát hành nhưng người nhận chưa nhận được; tiền người bệnh đã thu nhưng phần bảo hiểm vẫn đang đối soát.

Kiến thức BA cơ bản đã có ở BUSINESS_ANALYSIS. Bài này tập trung vào những ranh giới nghiệp vụ cần làm rõ khi mô tả vòng đời chỉ định trong miền healthcare.

## 2. Đặt chỉ định đúng chỗ trong chuỗi vận hành

| Đối tượng | Trả lời câu hỏi gì? | Không được suy diễn |
|---|---|---|
| Hồ sơ người bệnh | Yêu cầu đang gắn với định danh nào? | Có hồ sơ không đồng nghĩa có lịch hẹn hoặc có chỉ định |
| Lịch hẹn | Dự kiến đến đâu, lúc nào, cho mục đích vận hành nào? | Đặt lịch thành công không chứng minh đã đến hoặc dịch vụ đã thực hiện |
| Lượt | Hoạt động tiếp nhận, phục vụ nào đang được quản lý? | Đóng lượt không tự hoàn thành tất cả chỉ định liên quan |
| Chỉ định | Ai yêu cầu dịch vụ gì, cho ai, trong phạm vi nào? | Người tạo nháp không mặc nhiên có quyền gửi hoặc hủy |
| Công việc thực hiện | Đơn vị nào nhận việc và đã làm đến đâu? | Được giao việc không đồng nghĩa đã thực hiện |
| Bản kết quả | Phiên bản thông tin đầu ra nào được lập, duyệt, phát hành? | Có tệp đính kèm không đồng nghĩa bản đó được phép phát hành |
| Chứng từ và phân bổ tài chính | Khoản nào phải thu, bên nào chịu, đã thu hay hoàn bao nhiêu? | Thu tiền không chứng minh đã thực hiện hoặc đã giao kết quả |

Ví dụ giả lập: hồ sơ `NB-M301`, lịch `LH-M301`, lượt `LUOT-M301`, chỉ định `CD-M301` và bản kết quả `KQ-M301-v1` là các đối tượng khác nhau. Khi lịch bị đổi, không được tự tạo thêm một chỉ định. Khi chỉ định bị hủy hợp lệ, không xóa hồ sơ người bệnh, không mặc nhiên hủy cả lượt, và không xóa chứng từ đã thu.

Mỗi chỉ định phải truy ngược được người yêu cầu, đơn vị tiếp nhận, dịch vụ và phiên bản danh mục áp dụng. Nếu chỉ định không gắn lịch hẹn, hoặc thuộc luồng không cần lượt theo thiết kế cơ sở, phải ghi rõ trường nào là tùy chọn; không tự tạo một lịch hay lượt giả để đủ liên kết.

## 3. Năm trục trạng thái cần phân biệt

Bài dùng **bộ trạng thái nội bộ giả lập**, không phải bộ mã bắt buộc của một chuẩn liên thông. Khi tích hợp, cần lập bảng ánh xạ riêng; không gửi nguyên các nhãn này rồi coi là tương thích chuẩn.

| Trục | Trạng thái minh họa | Chủ sở hữu sự thật | Câu hỏi trên màn hình |
|---|---|---|---|
| Yêu cầu | `DRAFT`, `SUBMITTED`, `ACCEPTED`, `COMPLETED`, `CANCELLED`, `REJECTED` | Bộ phận quản lý yêu cầu theo phân quyền | Yêu cầu có hiệu lực không, đã được tiếp nhận và xử lý hết phạm vi chưa? |
| Thực hiện | `NOT_STARTED`, `READY`, `IN_PROGRESS`, `PAUSED`, `COMPLETED`, `STOPPED`, `CANCELLED` | Đơn vị thực hiện | Đã làm gì, còn gì, ai xác nhận? |
| Bản kết quả | `NOT_CREATED`, `DRAFT`, `APPROVED`, `RELEASED`, `SUPERSEDED`, `WITHDRAWN` | Đơn vị lập, duyệt, phát hành theo phân quyền | Bản nào đang có hiệu lực để sử dụng theo quyền truy cập? |
| Giao nhận kết quả | `NOT_SENT`, `PENDING`, `DELIVERED`, `FAILED` | Bộ phận/kênh chuyển giao | Đã chuyển đúng phiên bản tới đúng bên được phép chưa? |
| Tài chính | Nhiều trường: khoản tính phí, hóa đơn, phần chịu của từng bên, khoản thu, khoản hoàn, công nợ | Thu ngân, kế toán, bộ phận bảo hiểm theo quyền | Phải thu ai bao nhiêu, đã thu/hoàn gì, còn gì cần đối soát? |

Trục giao nhận được tách thêm vì “đã phát hành” là quyết định cho phép công bố một bản, còn “đã giao” là bằng chứng chuyển giao qua một kênh cụ thể. Có thể phát hành hợp lệ nhưng gửi cổng người bệnh thất bại; khi đó gửi lại đúng bản, không tạo chỉ định mới.

### 3.1. Ý nghĩa của hoàn thành và hủy trong mô hình bài học

- `COMPLETED` của yêu cầu nghĩa là **phạm vi yêu cầu đã được xử lý và đóng theo kết luận có thẩm quyền**. Phải đi kèm kết quả xử lý: `ALL_PERFORMED` hoặc `PARTIALLY_PERFORMED_CLOSED`. Trường hợp thứ hai giữ rõ phần đã làm và phần không tiếp tục, không được báo cáo là hoàn thành toàn bộ dịch vụ.
- `COMPLETED` của một công việc nghĩa là phạm vi của **công việc đó** đã thực hiện xong, có bằng chứng xác nhận. Nó không tự phát hành bản kết quả và không tự tất toán tiền.
- Trong mô hình này, `CANCELLED` của yêu cầu chỉ dùng khi **chưa bắt đầu bất kỳ phần thực hiện nào** và các bên liên quan đã xác nhận hủy. Chưa nhận phản hồi hủy thì chưa được coi là đã hủy.
- Nếu đã có phần thực hiện, dùng quy trình dừng phần còn lại và đóng có kết luận, hoặc xử lý điều chỉnh riêng. Không chuyển toàn bộ lịch sử thành “chưa từng làm”.
- `REJECTED` là đơn vị tiếp nhận từ chối nhận yêu cầu trước khi chấp nhận. Khác với hủy theo đề nghị của bên yêu cầu.

Nếu cơ sở dùng từ “hoàn thành” chỉ cho trường hợp toàn bộ dịch vụ đã làm, cần thêm nhãn đóng một phần riêng. Điều quan trọng là thống nhất định nghĩa, không giấu kết quả xử lý trong ô ghi chú.

### 3.2. Không ép nhiều trạng thái thành một nhãn cuối

Một dòng theo dõi hợp lệ có thể là:

```text
CD-M301
Yêu cầu: COMPLETED / ALL_PERFORMED
Thực hiện CV-M301: COMPLETED, số lượng thực tế 1
Bản kết quả: KQ-M301-v1 / DRAFT
Giao nhận: NOT_SENT
Tài chính: người bệnh đã nộp 400.000 đ; bảo hiểm còn phải thu 600.000 đ
```

Không có mâu thuẫn: công việc đã xong, nhưng quy trình bản kết quả và tiền còn đang tiếp tục. Giao diện nên hiển thị từng trục hoặc nhãn tổng hợp có thể mở ra xem chi tiết, không chỉ hiện một dấu xanh “xong”.

## 4. Dữ liệu tối thiểu và quyền quyết định

### 4.1. Trường dữ liệu để giữ được lịch sử

| Nhóm | Dữ liệu cần làm rõ |
|---|---|
| Định danh | Mã chỉ định ổn định; mã hệ thống nguồn; khóa chống gửi lặp; mã hồ sơ, lượt và lịch nếu có |
| Phạm vi | Mã dịch vụ, phiên bản danh mục, số lượng yêu cầu, đơn vị tính, đơn vị tiếp nhận, người yêu cầu có thẩm quyền |
| Kiểm soát phiên bản | Phiên bản yêu cầu, trạng thái trước/sau, nội dung được sửa, lý do, thời điểm hiệu lực |
| Thực hiện | Mã công việc, đơn vị nhận, người nhận, số lượng đã làm, thời điểm bắt đầu/kết thúc, bằng chứng xác nhận |
| Bản kết quả | Mã bản kết quả, số phiên bản, liên kết chỉ định/công việc, người lập/duyệt/phát hành, bản bị thay thế |
| Hủy hoặc dừng | Mã đề nghị, phạm vi đề nghị, người đề nghị, lý do, người quyết định, phản hồi đơn vị thực hiện, kết luận áp dụng |
| Tài chính | Căn cứ giá và phân bổ đã chốt, bên chịu, dòng tính phí, chứng từ thu/hoàn/điều chỉnh, công nợ liên quan |
| Lưu vết | Tác nhân, vai trò, đơn vị, thời điểm sự kiện, thời điểm hệ thống nhận, mã sự kiện nguồn, mã liên kết chuỗi xử lý |

Không chỉ lưu `updated_at`: trường này không cho biết ai đã đổi từ đâu sang đâu, theo quyền nào và dựa vào bằng chứng nào. Nhật ký không chứa toàn bộ nội dung kết quả nếu nhiệm vụ kiểm toán chỉ cần mã và phiên bản; người xem lịch sử vẫn phải được phân quyền.

### 4.2. Ma trận vai trò giả lập

| Vai trò | Có thể được cấp quyền | Không tự động có quyền |
|---|---|---|
| Người nhập hỗ trợ | Lưu nháp, bổ sung thông tin hành chính được phép | Gửi chỉ định thay người có thẩm quyền; xác nhận đã thực hiện |
| Người yêu cầu có thẩm quyền | Xác nhận gửi; đề nghị hủy/sửa phạm vi | Tự xóa công việc đã thực hiện; tự hoàn tiền |
| Điều phối/tiếp nhận dịch vụ | Kiểm tra điều kiện hành chính; nhận hoặc từ chối theo phân công | Tự đưa quyết định chuyên môn; sửa số lượng đã làm |
| Người phụ trách thực hiện | Xác nhận bắt đầu, tạm dừng, hoàn thành; xác nhận khả năng dừng theo quy trình được phê duyệt | Hồi tố công việc đã làm thành chưa làm; phát hành kết quả nếu chưa được cấp quyền |
| Người duyệt/phát hành kết quả | Duyệt, phát hành, thay thế hoặc thu hồi bản theo thẩm quyền | Hoàn tiền hoặc tự hủy yêu cầu đã thực hiện |
| Thu ngân/kế toán/bộ phận bảo hiểm | Thu, hoàn, điều chỉnh, xác nhận công nợ theo phân nhiệm | Ghi hoàn thành công việc hoặc xóa lịch sử dịch vụ |

Đây là phân nhiệm minh họa, không phải quy định hành nghề. BA cần xác nhận cơ sở gán quyền cho ai, ở đơn vị nào, có cần người duyệt độc lập không và khi nào phải chuyển cấp. Quản trị kỹ thuật không mặc nhiên được dùng quyền quản trị để quyết định thay các vai trò nghiệp vụ.

## 5. Bảng chuyển trạng thái yêu cầu

Mỗi hành động phải được kiểm tra quyền và phiên bản hiện hành ở thời điểm ghi nhận. Nhận được một nút bấm không có nghĩa được phép chuyển trạng thái.

| Từ → đến | Người/tín hiệu được chấp nhận | Điều kiện và căn cứ | Kết quả, việc không được tự làm |
|---|---|---|---|
| Chưa có → `DRAFT` | Người được phép lập nháp | Định danh và phạm vi tối thiểu hợp lệ | Cấp mã; lưu người nhập; chưa giao việc và chưa khẳng định khoản phải thu |
| `DRAFT` → `DRAFT` phiên bản mới | Người được sửa nháp | Đúng phiên bản đang sửa, đủ quyền với hồ sơ/lượt | Lưu phần thay đổi; chưa phát sinh lần gửi mới |
| `DRAFT` → `SUBMITTED` | Người yêu cầu có thẩm quyền xác nhận gửi | Đủ trường bắt buộc, mã dịch vụ hợp lệ theo quy tắc hành chính, xác nhận đúng đối tượng; khóa gửi lặp chưa được dùng cho nội dung khác | Chốt phiên bản gửi, ghi nhận sự kiện giao; không coi là đơn vị đích đã nhận việc |
| `SUBMITTED` → `ACCEPTED` | Đơn vị nhận xác nhận tiếp nhận | Đúng mã, đúng phiên bản, đúng đơn vị; điều kiện hành chính theo chính sách đã thống nhất | Ghi người/đơn vị nhận; tạo hoặc liên kết công việc đúng một lần |
| `SUBMITTED` → `REJECTED` | Người có quyền tại đơn vị nhận | Lý do từ chối hành chính thuộc danh mục, chưa nhận thực hiện | Lưu lý do và thông báo cho bên yêu cầu; không ghi “đã hủy” hoặc tạo khoản thu chỉ vì từ chối |
| `DRAFT` → `CANCELLED` | Người có quyền bỏ nháp | Chưa gửi, chưa có thực hiện | Lưu lý do; không xóa nháp đã có mã/lịch sử theo mô hình bài học |
| `SUBMITTED` → `CANCELLED` | Luồng hủy được phê duyệt, có xác nhận từ nơi có thể đã nhận thông điệp | Chưa có thực hiện; chặn nhận/bắt đầu mới bằng cơ chế thống nhất; giải quyết được thông điệp đang trên đường | Đóng yêu cầu; xử lý tài chính qua luồng riêng nếu đã có thu |
| `ACCEPTED` → `CANCELLED` | Người duyệt hủy và đơn vị thực hiện xác nhận chưa bắt đầu | Mọi công việc liên quan chưa bắt đầu, đã chặn bắt đầu mới, phiên bản không đổi do sự kiện cạnh tranh | Hủy công việc chưa làm; giải phóng hàng đợi; không mặc nhiên hoàn tiền |
| `ACCEPTED` → `COMPLETED` / `ALL_PERFORMED` | Tín hiệu hoàn thành có nguồn tin cậy từ đơn vị thực hiện, theo quy tắc đóng đã duyệt | Toàn bộ phạm vi được yêu cầu đã có thực hiện hợp lệ; không còn công việc chờ xử lý | Đóng phạm vi yêu cầu; bản kết quả và tài chính tiếp tục vòng đời riêng |
| `ACCEPTED` → `COMPLETED` / `PARTIALLY_PERFORMED_CLOSED` | Kết luận đóng của người có thẩm quyền sau xác nhận thực tế của đơn vị thực hiện | Có phần đã làm; phần còn lại được dừng/không tiếp tục có lý do và phê duyệt; tất cả công việc đã có kết luận | Giữ số lượng đã làm, phần chưa làm, căn cứ đóng; đối soát tiền theo thực tế/chính sách đã duyệt |
| Trạng thái kết thúc → giữ nguyên | Yêu cầu gửi lại, hủy muộn hoặc sửa lịch sử trực tiếp | Không được đảo ngược sự thật bằng nút sửa thông thường | Trả kết quả đã có; hoặc tạo quy trình sửa sai, thay thế, điều chỉnh có liên kết |

Nếu nội dung đã gửi cần sửa, không âm thầm sửa phiên bản mà đơn vị đích đã nhận. Luồng sửa phải xác định thay thế phiên bản hay tạo chỉ định thay thế có liên kết, yêu cầu bên nhận xác nhận và bảo đảm không chạy song song cả bản cũ lẫn bản mới. Từ chối tiếp nhận không được tự làm yêu cầu quay về nháp mất dấu lý do từ chối.

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: Người có quyền xác nhận gửi
    DRAFT --> CANCELLED: Bỏ nháp có lưu vết
    SUBMITTED --> ACCEPTED: Đơn vị nhận xác nhận
    SUBMITTED --> REJECTED: Từ chối có lý do
    SUBMITTED --> CANCELLED: Xác nhận chưa thực hiện và hủy hợp lệ
    ACCEPTED --> CANCELLED: Mọi phần chưa bắt đầu và hủy được áp dụng
    ACCEPTED --> COMPLETED: Mọi công việc đã có kết luận
    COMPLETED --> [*]
    CANCELLED --> [*]
    REJECTED --> [*]
```

Sơ đồ chỉ biểu diễn trục yêu cầu. `COMPLETED` phải đọc cùng kết quả xử lý; sơ đồ không thay thế bảng điều kiện hoặc các trục thực hiện, kết quả và tài chính.

## 6. Theo dõi thực hiện, bản kết quả và giao nhận

### 6.1. Trạng thái công việc thực hiện

| Từ → đến | Ai/tín hiệu | Điều kiện nghiệp vụ |
|---|---|---|
| Chưa có → `NOT_STARTED` | Đơn vị nhận hoặc bộ điều phối tạo việc từ chỉ định đã tiếp nhận | Có liên kết yêu cầu và phiên bản phạm vi; không tạo lặp cùng một công việc |
| `NOT_STARTED` → `READY` | Người điều phối/đơn vị thực hiện | Điều kiện vận hành được xác nhận, đã phân công; không có lệnh chặn bắt đầu hợp lệ |
| `READY` → `IN_PROGRESS` | Người có quyền tại đơn vị thực hiện xác nhận bắt đầu | Kiểm tra trạng thái hiện hành và quyền; ghi thời điểm thực tế, không lấy thời điểm thu tiền làm thay thế |
| `IN_PROGRESS` → `PAUSED` | Người có thẩm quyền theo quy trình của đơn vị | Lưu nguyên nhân và phần đã thực hiện; quyết định liên quan chuyên môn không do quy tắc hành chính tự đưa ra |
| `PAUSED` → `IN_PROGRESS` | Người có quyền cho tiếp tục | Ghi căn cứ tiếp tục; giữ lịch sử lần tạm dừng |
| `IN_PROGRESS` → `COMPLETED` | Người thực hiện xác nhận theo phân quyền | Có số lượng thực tế, thời điểm và bằng chứng; không tự phát hành bản kết quả |
| `NOT_STARTED` hoặc `READY` → `CANCELLED` | Luồng hủy có thẩm quyền được áp dụng | Xác nhận chưa bắt đầu, không có sự kiện bắt đầu hợp lệ bị bỏ sót |
| `IN_PROGRESS` hoặc `PAUSED` → `STOPPED` | Người có thẩm quyền quyết định và đơn vị thực hiện xác nhận | Lưu phần đã làm, phần không tiếp tục, thời điểm và căn cứ; không mô tả lại thành chưa làm |
| `COMPLETED`, `STOPPED`, `CANCELLED` → giữ nguyên | Sửa sai hoặc phản hồi muộn | Mở quy trình hiệu chỉnh có kiểm soát nếu cần; không sửa ngược trực tiếp |

`NOT_STARTED` và `READY` đều là chưa bắt đầu, nhưng khác ở mức sẵn sàng vận hành. `STOPPED` là chưa hoàn thành phạm vi công việc nhưng đã có thực hiện; khác hoàn toàn với `CANCELLED` chưa bắt đầu.

Với nhiều dịch vụ, phải theo từng dòng hoặc từng chỉ định con. Ví dụ nhóm `NHOM-M30` có `CD-M301` và `CD-M302`; một chỉ định hoàn thành không làm chỉ định kia hoàn thành. Nếu chia một chỉ định thành nhiều công việc, quy tắc tổng hợp phải dựa trên số lượng, đơn vị tính và phạm vi không chồng lặp, không chỉ đếm số công việc có nhãn “xong”.

### 6.2. Bản kết quả và phiên bản

| Sự kiện | Thay đổi được phép | Không được suy diễn |
|---|---|---|
| Lập thông tin đầu ra | `NOT_CREATED` → `DRAFT`, liên kết công việc/chỉ định nguồn | Chưa có quyền phát hành chỉ vì đã lưu tệp |
| Người có quyền duyệt | `DRAFT` → `APPROVED` | Duyệt không chứng minh người nhận đã nhận |
| Người có quyền phát hành | `APPROVED` → `RELEASED`, ghi phiên bản và phạm vi người được nhận | Không mặc nhiên đánh dấu `DELIVERED` |
| Sửa bản đã phát hành | Tạo phiên bản mới liên kết bản trước, đi qua duyệt/phát hành; bản cũ được đánh dấu `SUPERSEDED` khi bản thay thế có hiệu lực | Không ghi đè hoặc xóa bản cũ; không tạo thêm lần thực hiện dịch vụ chỉ vì sửa bản kết quả |
| Thu hồi bản đã phát hành theo thẩm quyền | Ghi `WITHDRAWN`, lý do, người quyết định và phạm vi thông báo cần xử lý | Không làm biến mất các lần đã giao/đã truy cập trước đó |

Mô hình này gộp nội dung quản lý phiên bản, không xét nội dung chuyên môn bên trong bản kết quả. Không phải dịch vụ nào cũng sinh cùng loại bản kết quả; nếu chỉ có biên nhận hoàn tất công việc thì phải xác định loại đầu ra phù hợp, không tạo bản kết quả giả.

### 6.3. Giao nhận

Mỗi lần chuyển giao có mã giao nhận riêng và liên kết chính xác tới phiên bản kết quả, người/tổ chức nhận, kênh nhận, quyền truy cập và bằng chứng. Gửi thất bại chuyển sang `FAILED`; gửi lại tạo lần thử mới trong cùng chuỗi giao nhận. Phản hồi từ cổng nhận chỉ chứng minh mức xác nhận mà cổng cung cấp: tiếp nhận thông điệp, chuyển đến tài khoản hay người nhận đã mở là các mức khác nhau.

Một thông báo “có kết quả” không tự cấp quyền đọc kết quả. Khi bản v2 thay thế v1, phải xác định bên nào từng nhận v1, bên nào được nhận v2 và các lần thông báo thay thế cần lưu vết; không tự gửi cho mọi người từng xuất hiện trong lượt.

## 7. Gửi lặp và các sự kiện đến không đúng thứ tự

### 7.1. Gửi lại do không thấy phản hồi

Giả sử người dùng gửi `CD-M301`, mạng hết thời gian chờ và bấm gửi lại. Hai lần truyền không đồng nghĩa hai nhu cầu dịch vụ.

Quy tắc nghiệp vụ cần thống nhất:

1. Một hành động gửi có khóa ổn định, ví dụ `GUI-M301-01`, được tái sử dụng khi chỉ gửi lại đúng nội dung.
2. Cùng nguồn + cùng khóa + cùng nội dung trả về cùng mã chỉ định và trạng thái hiện tại. Không thêm chỉ định, công việc hoặc dòng tính phí.
3. Cùng khóa nhưng nội dung khác phải báo xung đột để người có quyền xem xét; không tự lấy bản mới ghi đè bản đã nhận.
4. Hai khóa khác nhau nhưng giống người bệnh, dịch vụ và lượt chỉ là **nghi ngờ trùng**. Chặn hoặc cảnh báo theo chính sách đã duyệt, cho người có quyền xác nhận; không tự gộp vì có thể là hai nhu cầu hợp lệ.
5. Phản hồi tiếp nhận lặp của đơn vị đích được ghi nhận chống lặp theo mã sự kiện nguồn. Số lần truyền tăng không làm số lượng thực hiện hoặc số tiền tăng.

Không dùng họ tên hoặc một khoảng thời gian ngắn làm định danh duy nhất. Không yêu cầu người dùng tạo chỉ định mới chỉ để “thử gửi lại”.

### 7.2. Chấp nhận yêu cầu hủy không đồng nghĩa đã hủy

Nên có đối tượng đề nghị hủy riêng:

```text
HUY-M302
Đề nghị cho: CD-M302, phiên bản 3
Trạng thái xử lý: PENDING → APPROVED_PENDING_ACK → APPLIED
Nhánh khác: PENDING → REFUSED
Phạm vi: toàn bộ phần chưa thực hiện
Người đề nghị, người quyết định, người xác nhận tại đơn vị thực hiện: lưu riêng
```

Trong khi chờ phản hồi, yêu cầu có thể vẫn là `ACCEPTED` kèm cờ “đang xử lý hủy”. Nếu được phép chặn bắt đầu mới, phải hiện rõ lệnh chặn và các đơn vị đã xác nhận nhận lệnh. Chờ hủy không cho phép hệ thống hành chính tự quyết định ngừng một hoạt động đang diễn ra.

Nếu thông điệp “bắt đầu thực hiện” và “duyệt hủy” đến gần nhau, phải kiểm tra thời điểm thực tế, thời điểm nhận, nguồn và phiên bản. Nếu đã thực hiện thì không áp dụng nhánh “hủy trước thực hiện” dù thông điệp bắt đầu đến hệ thống trung tâm muộn hơn. Đưa trường hợp chưa đủ căn cứ vào hàng chờ xử lý, không dùng nguyên tắc “tin nào đến sau thắng”.

### 7.3. Mất đồng bộ giữa các hệ thống

- Trung tâm báo `SUBMITTED`, đơn vị đích đã có mã nhận: tra cứu/đối soát theo mã ổn định trước khi gửi lại; khôi phục liên kết thay vì tạo yêu cầu mới.
- Trung tâm báo đã hủy, đơn vị đích vẫn đang làm: ghi nhận sự cố trạng thái, chuyển người có trách nhiệm kiểm tra thực tế, giữ lịch sử cả hai phía; không tự xóa công việc.
- Thông điệp hoàn thành đến trước phản hồi tiếp nhận: giữ sự kiện chờ đối chiếu mã và phiên bản; không tự bỏ qua quyền tiếp nhận hoặc tự dựng người đã nhận.
- Có công việc hoàn thành nhưng chưa có bản kết quả được phát hành: theo dõi hàng chờ bản kết quả, không tự hủy yêu cầu hoặc mở thêm dịch vụ.

Mỗi ngoại lệ cần chủ sở hữu, hạn xử lý theo chính sách nội bộ và kết luận có lưu vết. Tính lại màn hình không được làm mất các sự kiện chưa đối soát.

## 8. Hủy trước, trong và sau thực hiện

| Tình huống thực tế | Xử lý yêu cầu/thực hiện | Kết quả và tài chính |
|---|---|---|
| Còn nháp, chưa gửi | Người có quyền bỏ nháp; lưu lý do | Không tạo công việc thực hiện; kiểm tra có giao dịch liên quan bất thường không |
| Đã gửi nhưng chưa biết bên nhận đã xử lý chưa | Ghi đề nghị hủy, xác nhận với nơi có thể đã nhận; chưa kết luận đã hủy khi chưa có căn cứ | Khoản đã thu chuyển luồng kiểm tra hoàn riêng; không xóa phiếu thu |
| Đã tiếp nhận, xác nhận chưa bắt đầu | Người có quyền duyệt và đơn vị thực hiện xác nhận hủy; chặn bắt đầu mới, đóng công việc chưa làm | Điều chỉnh khoản tính phí và phân bổ theo chính sách được duyệt; theo dõi hoàn tiền đến khi có chứng từ xác nhận |
| Đang thực hiện hoặc có phần đã làm | Người có thẩm quyền xem xét đề nghị; đơn vị thực hiện xác nhận phần đã làm và quyết định liên quan theo quy trình | Có thể dừng phần còn lại và đóng một phần; không tự ghi không thu phí hay tự hủy bản kết quả đã có |
| Đã hoàn thành công việc | Không cho hủy theo nhánh “chưa thực hiện”; giữ sự kiện hoàn thành | Xem xét yêu cầu sửa sai, phản ánh hoặc điều chỉnh thương mại/tài chính riêng nếu có căn cứ; không xóa lịch sử kết quả |
| Đã phát hành bản kết quả | Hủy yêu cầu không là công cụ thu hồi bản kết quả | Thu hồi/thay thế đi qua quyền riêng; lưu ai đã nhận bản trước, thông báo cần thiết và chứng từ tiền độc lập |

“Hủy sau thực hiện” trong lời nói của người dùng có thể nghĩa là xin hoàn tiền, sửa nhập nhầm, không tiếp tục phần còn lại hoặc rút một bản đã phát hành. BA phải tách đúng ý định và chuyển đúng luồng, không đưa tất cả vào một nút hủy có quyền xóa mọi dữ liệu.

Sai định danh hoặc ghi nhận nhầm là luồng sửa sai có thẩm quyền, không được giải quyết bằng cách đổi đối tượng trên chỉ định đã thực hiện. Cần bảo vệ liên kết bằng chứng gốc, rà soát ảnh hưởng tới bản kết quả, người từng được nhận và chứng từ liên quan; không tự gộp hồ sơ hoặc chuyển tiền giữa hai người bệnh.

## 9. Tài chính: tách nghĩa vụ, công nợ và dòng tiền

Một chỉ định có thể có giá dự kiến nhưng chưa có khoản phải thu chính thức. Cần thống nhất thời điểm ghi nhận tính phí, chốt giá, phân bổ từng bên, lập chứng từ, đề nghị bảo hiểm và xác nhận thu. Bài không mặc định “tiếp nhận là tính phí” hoặc “hoàn thành là thu được tiền”.

| Sự kiện | Dữ liệu tài chính phải xem xét | Không tự làm |
|---|---|---|
| Gửi/tiếp nhận chỉ định | Giá/điều kiện áp dụng, phiên bản danh mục, nguồn thanh toán dự kiến | Ghi đã thu hoặc xác nhận bảo hiểm đã chấp thuận |
| Ghi nhận thực hiện | Số lượng thực tế đủ căn cứ tính phí theo chính sách đã duyệt | Thu toàn bộ số lượng yêu cầu khi thực tế chỉ làm một phần |
| Hủy hợp lệ trước thực hiện | Khoản tính phí phải đảo/điều chỉnh; phân bổ người bệnh và bảo hiểm; khoản đã thu cần hoàn | Xóa hóa đơn/phiếu thu đã phát hành hoặc đánh dấu hoàn tiền ngay khi duyệt |
| Hoàn tiền | Đề nghị, phê duyệt, chứng từ chi trả, người nhận, phương thức và số tiền | Coi trạng thái `REFUND_APPROVED` là `REFUNDED` |
| Bảo hiểm phản hồi | Khoản được chấp nhận, bị yêu cầu bổ sung hoặc từ chối; trách nhiệm xử lý | Tự chuyển khoản chưa thu bảo hiểm thành người bệnh phải trả |
| Thay thế bản kết quả | Có ảnh hưởng tài chính được xác định riêng hay không | Sinh thêm phí hoặc hoàn tiền chỉ vì có bản v2 |

Cần lưu riêng ít nhất: tổng khoản tính phí sau điều chỉnh, phần người bệnh, phần bảo hiểm, khoản đã thu từng bên, khoản đã hoàn từng bên và công nợ còn lại. Các khoản chưa thống nhất bên chịu phải hiển thị là chờ xử lý, không giấu vào công nợ người bệnh.

Trong tình huống giả lập tại mục 10, chính sách học tập đã xác nhận hai bên chịu đủ tổng giá trị và cho phép luồng bản kết quả chạy độc lập với việc bảo hiểm trả tiền. Đây không phải khẳng định quy định áp dụng ở mọi cơ sở. Nếu có điều kiện thanh toán trước một mốc phục vụ, phải ghi rõ chính sách được duyệt, ngoại lệ, người có quyền giải quyết và cách lưu vết; không tự suy ra từ số dư.

## 10. Sản phẩm mẫu: hai chỉ định, hai kết cục

### 10.1. Dữ kiện đầu vào

Tại cơ sở giả lập `CS-M`, hồ sơ `NB-M301` có lượt `LUOT-M301`. Người yêu cầu có thẩm quyền xác nhận hai chỉ định riêng. Các khoản tiền là đồng Việt Nam, số lượng nguyên, không có thuế, chiết khấu, phụ phí hoặc chênh lệch làm tròn trong bài.

| Chỉ định | Dịch vụ giả lập | Số lượng | Giá trị | Phần người bệnh | Phần bảo hiểm |
|---|---|---:|---:|---:|---:|
| `CD-M301` | `DV-M01` | 1 | 1.000.000 | 400.000 | 600.000 |
| `CD-M302` | `DV-M02` | 1 | 300.000 | 120.000 | 180.000 |
| **Tổng dự kiến ban đầu** | | **2** | **1.300.000** | **520.000** | **780.000** |

Giả định học tập: cơ sở đã ghi nhận khoản tính phí ban đầu theo chính sách nội bộ; người bệnh đã nộp `520.000` qua phiếu thu `THU-M01`, phân bổ theo từng chỉ định. Bảo hiểm chưa thanh toán khoản nào. Phần bảo hiểm ở đây là phân bổ đã được xác nhận trong bài, không dùng ví dụ để kết luận điều kiện hưởng ngoài thực tế. Không có khoản tiền tạm ứng khác.

### 10.2. Diễn biến và bằng chứng

| Mốc | Sự kiện | Trạng thái/bằng chứng cần có |
|---|---|---|
| T1 | Lưu nháp hai chỉ định | Có người nhập, người có quyền xác nhận gửi; chưa gán đã thực hiện |
| T2 | Gửi `CD-M301` với khóa `GUI-M301-01`; mạng không trả phản hồi nên gửi lại cùng khóa/nội dung | Vẫn chỉ có một `CD-M301`; hai lần truyền cùng tham chiếu một lần gửi nghiệp vụ |
| T3 | Đơn vị đích tiếp nhận cả hai | Hai phản hồi nhận có mã riêng; tạo đúng một công việc cho mỗi chỉ định: `CV-M301`, `CV-M302` |
| T4 | `CV-M301` bắt đầu rồi hoàn thành số lượng 1; `CV-M302` vẫn chưa bắt đầu | `CD-M301` đóng `COMPLETED/ALL_PERFORMED`; `KQ-M301-v1` còn `DRAFT`; khoản bảo hiểm chưa thu vẫn giữ riêng |
| T5 | Người có quyền đề nghị hủy `CD-M302`; người duyệt chấp thuận, đơn vị thực hiện xác nhận chưa bắt đầu và đã chặn bắt đầu mới | `HUY-M302` từ chờ đến `APPLIED`; `CD-M302` và `CV-M302` thành `CANCELLED`; không có bản kết quả giả cho dịch vụ chưa làm |
| T6 | Kế toán duyệt điều chỉnh giảm toàn bộ 300.000 của `CD-M302`; thu ngân hoàn thực tế 120.000 cho người bệnh | Chứng từ điều chỉnh `DC-M302`: người bệnh giảm 120.000, bảo hiểm giảm 180.000; phiếu hoàn `HOAN-M01` có xác nhận chi trả; giữ phiếu thu gốc |
| T7 | Người có quyền duyệt và phát hành `KQ-M301-v1`; lần chuyển đầu thất bại, lần thử lại được cổng nhận xác nhận | Bản kết quả `RELEASED`; lịch sử giao nhận gồm lần thất bại và lần thành công đúng v1; mức bằng chứng là cổng đã tiếp nhận, không tự ghi người bệnh đã đọc |
| T8 | Bên yêu cầu nói “hủy nốt CD-M301” sau khi đã hoàn thành | Không chuyển thành `CANCELLED`; ghi nhận đề nghị và từ chối nhánh hủy trước thực hiện, giải thích quyền và hướng xử lý thích hợp; chưa phát sinh điều chỉnh tiền nào |

Nếu cần sửa thông tin hành chính được phép trong bản kết quả ở T7, người có quyền lập v2, duyệt và phát hành theo quy trình thay thế. Giữ quan hệ v1 → v2 và lịch sử từng lần chuyển; không thực hiện lại dịch vụ, không tạo phiếu thu mới chỉ vì có v2. Nhánh giả định này không làm đổi số liệu đối soát dưới đây.

### 10.3. Đối soát sau T8

| Chỉ tiêu | `CD-M301` | `CD-M302` | Tổng |
|---|---:|---:|---:|
| Giá trị ban đầu | 1.000.000 | 300.000 | 1.300.000 |
| Điều chỉnh giảm | 0 | 300.000 | 300.000 |
| **Giá trị thuần** | **1.000.000** | **0** | **1.000.000** |
| Phần người bệnh sau điều chỉnh | 400.000 | 0 | 400.000 |
| Phần bảo hiểm sau điều chỉnh | 600.000 | 0 | 600.000 |
| Người bệnh đã nộp ban đầu | 400.000 | 120.000 | 520.000 |
| Đã hoàn thực tế cho người bệnh | 0 | 120.000 | 120.000 |
| Tiền người bệnh giữ lại thuần | 400.000 | 0 | 400.000 |
| Tiền bảo hiểm đã nhận | 0 | 0 | 0 |
| Công nợ người bệnh | 0 | 0 | 0 |
| Công nợ bảo hiểm | 600.000 | 0 | 600.000 |

Các đẳng thức trong **đúng tình huống này**:

```text
Giá trị thuần = 1.300.000 - 300.000 = 1.000.000
Phân bổ thuần = 400.000 người bệnh + 600.000 bảo hiểm = 1.000.000
Dòng tiền thuần đã nhận = 520.000 - 120.000 + 0 = 400.000
Công nợ còn lại = 0 người bệnh + 600.000 bảo hiểm = 600.000
Giá trị thuần = dòng tiền thuần đã nhận + công nợ còn lại
             = 400.000 + 600.000 = 1.000.000
```

Đẳng thức cuối chỉ dùng với các giả định không có tạm ứng chưa phân bổ, khoản phải hoàn còn treo, xóa nợ hoặc khoản điều chỉnh khác. Không dùng như công thức thay thế toàn bộ kế toán cơ sở.

Về số lượng: có **2 chỉ định**, **1 công việc hoàn thành**, **1 công việc hủy chưa bắt đầu**, **1 dịch vụ thực tế**. Số lần gửi lại và số lần chuyển bản kết quả không cộng vào số dịch vụ thực hiện. Nếu cổng nhận kết quả phản hồi hai lần cùng mã sự kiện, vẫn không tăng số lượng hoặc tiền.

### 10.4. Điểm kiểm chứng và lý do thiết kế

- T2 gửi lại đúng khóa không thêm yêu cầu, công việc, khoản tính phí hoặc lần thu. Khóa gửi ổn định giúp phân biệt truyền lại thông điệp với phát sinh nhu cầu mới; chỉ so tên người bệnh và dịch vụ sẽ không đủ để quyết định.
- T4 đóng yêu cầu không tự phát hành bản kết quả; công nợ bảo hiểm không bị đánh dấu đã trả. Tách năm trục giúp bộ phận quản lý bản kết quả và bộ phận thu tiền tiếp tục xử lý phần việc còn lại mà không làm sai số dịch vụ.
- T5 không được báo đã hủy khi mới có đề nghị hoặc mới có phê duyệt nhưng chưa xác nhận từ nơi thực hiện. Phê duyệt và xác nhận thực tế được lưu riêng vì người duyệt không mặc nhiên biết đơn vị đích đã bắt đầu hay chưa.
- T6 cho truy ngược từ khoản hoàn về điều chỉnh, chỉ định và phiếu thu gốc; không chỉ hiện số âm không rõ căn cứ. Giữ cả ba liên kết giúp chứng minh giảm nghĩa vụ 300.000 đ nhưng chỉ chi hoàn 120.000 đ, do phần bảo hiểm 180.000 đ chưa từng được nhận.
- T7 hiển thị đúng phạm vi bằng chứng giao nhận, giữ cả lần lỗi và lần gửi lại. Cổng đã tiếp nhận không chứng minh người bệnh đã đọc, nên màn hình phải thể hiện đúng mức xác nhận thay vì nâng thành bằng chứng mạnh hơn.
- T8 không xóa lịch sử thực hiện và không tự sinh hoàn tiền. Nếu người dùng thực chất đề nghị điều chỉnh tài chính, chuyển luồng riêng cho người có quyền quyết định; cách này bảo vệ sự thật đã thực hiện mà vẫn tiếp nhận đúng nhu cầu cần xem xét.

### 10.5. Bộ tiêu chí nghiệm thu đầu-cuối

Bộ tiêu chí dưới đây cùng bảng diễn biến và bảng đối soát là sản phẩm BA có thể dùng để rà soát chức năng. Mỗi dòng kiểm thử độc lập tại đúng mốc của tình huống, không cộng thêm dịch vụ hoặc tiền vào kết cục T8.

| Mã | Given: điều kiện đầu vào | When: sự kiện | Then: đầu ra phải kiểm chứng |
|---|---|---|---|
| AC-01 | T2 đã ghi `CD-M301` với `GUI-M301-01` và đúng phiên bản nội dung | Gửi lại cùng nguồn, khóa và nội dung do mất phản hồi | Trả cùng mã chỉ định; lưu lần truyền lại; vẫn chỉ một yêu cầu, một công việc được tạo sau tiếp nhận và một khoản tính phí cho phạm vi này |
| AC-02 | Khóa ở AC-01 đã dùng cho số lượng 1 | Gửi cùng khóa nhưng đổi số lượng thành 2 | Báo xung đột; giữ nội dung đã nhận, không ghi đè và không thêm dòng tính phí; người có quyền xử lý thay đổi qua luồng sửa có kiểm soát |
| AC-03 | T4 đã hoàn thành `CV-M301`, bản kết quả vẫn nháp và bảo hiểm chưa trả | Đóng phạm vi yêu cầu theo quy tắc đã duyệt | Yêu cầu là `COMPLETED/ALL_PERFORMED`, thực hiện là `COMPLETED`; bản kết quả chưa phát hành, chưa gửi; công nợ bảo hiểm vẫn 600.000 đ |
| AC-04 | T5 đã duyệt hủy `CD-M302`, đơn vị thực hiện chưa xác nhận | Yêu cầu xem trạng thái hoặc phát sinh sự kiện bắt đầu đến muộn | Chưa ghi `CANCELLED`; đối chiếu thời điểm thực tế, nguồn và phiên bản. Chỉ áp dụng hủy khi xác nhận chưa có thực hiện và đã chặn bắt đầu mới; nếu đã bắt đầu thì chuyển nhánh xử lý có thẩm quyền, không xóa sự kiện |
| AC-05 | T6 đã điều chỉnh giảm 300.000 đ, giảm phần người bệnh 120.000 đ và bảo hiểm 180.000 đ | Thu ngân chi hoàn thực tế 120.000 đ và xác nhận chứng từ | Giữ phiếu thu `THU-M01`; liên kết `DC-M302` với `HOAN-M01`; tổng thuần 1.000.000 đ = tiền thuần 400.000 đ + công nợ bảo hiểm 600.000 đ, công nợ người bệnh bằng 0 |
| AC-06 | T7 đã phát hành v1, lần giao đầu lỗi và lần thử lại được cổng tiếp nhận | T8 nhận đề nghị “hủy nốt CD-M301” | Giữ lịch sử hoàn thành và trạng thái bản đã phát hành; ghi đúng hai lần giao cùng v1, không ghi đã đọc. Từ chối nhánh hủy trước thực hiện; chưa có quyết định điều chỉnh tiền nên không tự sinh hoàn hoặc khoản tính phí mới |

## 11. Lịch sử và đối soát vận hành

Một dòng lịch sử nên đủ trả lời:

```text
Sự kiện: EVT-M302-09
Đối tượng: HUY-M302 → CD-M302, phiên bản yêu cầu 3
Từ: APPROVED_PENDING_ACK
Đến: APPLIED
Người quyết định: vai trò duyệt hủy tại CS-M
Người xác nhận thực tế: vai trò phụ trách CV-M302
Căn cứ: chưa bắt đầu; đơn vị nhận xác nhận chặn bắt đầu mới
Tham chiếu: phản hồi đơn vị thực hiện ACK-M302-04
Thời điểm nghiệp vụ và thời điểm hệ thống nhận: lưu tách biệt
Liên kết tài chính: DC-M302 và HOAN-M01, không thay thế hai chứng từ này
```

Không ghi câu chung chung “đã hủy bởi hệ thống” nếu thực tế có một người quyết định và một bên xác nhận. Hệ thống tự chạy quy tắc cũng phải có tên quy tắc/phiên bản, nguồn sự kiện và phạm vi quyền đã được phê duyệt.

Các danh sách cần đối soát định kỳ theo trách nhiệm nội bộ:

| Dấu hiệu | Cần kiểm tra | Chủ thể xử lý minh họa |
|---|---|---|
| Đã gửi lâu nhưng chưa tiếp nhận/từ chối | Mã giao nhận, trạng thái tại đơn vị đích, nguy cơ gửi trùng | Điều phối yêu cầu |
| Đã tiếp nhận nhưng không có công việc | Phạm vi bị mất liên kết hay chờ phân công | Đơn vị tiếp nhận |
| Yêu cầu báo hủy nhưng có sự kiện bắt đầu/thực hiện | Thời điểm thực tế, phản hồi hủy, phiên bản và tranh chấp trạng thái | Phụ trách đơn vị thực hiện và người quản lý yêu cầu |
| Thực hiện đã xong nhưng kết quả chưa được phát hành | Trạng thái bản và người đang chịu trách nhiệm xử lý | Đơn vị quản lý bản kết quả |
| Đã phát hành nhưng gửi lỗi | Phiên bản, quyền người nhận, kênh và lần thử | Bộ phận giao nhận |
| Đã duyệt hoàn nhưng chưa có bằng chứng chi trả | Khoản phải hoàn và chứng từ thanh toán | Thu ngân/kế toán |
| Đã hủy nhưng bảo hiểm vẫn còn khoản đề nghị/công nợ không phù hợp | Dòng điều chỉnh, trạng thái gửi/nhận bên bảo hiểm | Kế toán và bộ phận bảo hiểm |

Số liệu thời gian chờ phải dùng đúng mốc: thời gian từ gửi đến tiếp nhận khác thời gian từ bắt đầu đến hoàn thành, khác thời gian từ phát hành đến xác nhận giao. Không gộp chúng thành một chỉ số “thời gian xử lý chỉ định” rồi không biết bộ phận nào cần xử lý.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Thu tiền xong tự chuyển “đã thực hiện” | Báo cáo sai số dịch vụ, mất hàng chờ | Chỉ nhận bằng chứng thực hiện từ nguồn có quyền; tiền ở trục riêng |
| Đơn vị đích nhận thông điệp là coi đã tiếp nhận nghiệp vụ | Tưởng có người chịu trách nhiệm dù thông điệp mới tới cổng | Phân biệt xác nhận truyền thông và xác nhận nhận việc |
| Nút hủy xóa cả công việc, kết quả và tiền | Mất sự thật vận hành, mất căn cứ đối soát | Đề nghị hủy có luồng duyệt; thay thế/điều chỉnh theo từng đối tượng |
| Đã hoàn thành nhưng cho đổi trực tiếp về nháp | Che mất công việc đã xảy ra | Sửa sai hoặc chỉ định thay thế có liên kết, giữ lịch sử gốc |
| Đổi lịch sinh lại chỉ định đang có | Hai đơn vị có thể nhận hai yêu cầu trùng | Giữ mã chỉ định, xử lý đổi lịch qua liên kết và xác nhận cần thiết |
| Hoàn thành một dòng thì đóng cả nhóm | Bỏ quên dòng chờ hoặc phần đã dừng | Tổng hợp theo phạm vi từng dòng, số lượng và kết luận xử lý |
| Chỉ ghi “bảo hiểm chưa trả” | Không rõ đang chờ, bị từ chối hay chưa gửi | Tách trạng thái xử lý hồ sơ thanh toán và dòng tiền; không tự chuyển nghĩa vụ sang người bệnh |
| Có bản kết quả v2 thì tính thêm dịch vụ | Thu trùng do nhầm phiên bản thông tin với lần thực hiện | Quản lý quan hệ thay thế; thay đổi phí phải có căn cứ riêng |

## Bài thực hành

Bốn bài dưới đây là bốn tình huống độc lập, sắp từ nhận diện trạng thái đến thiết kế nghiệm thu. Không cộng số tiền hoặc số lượng giữa các bài hay vào sản phẩm mẫu mục 10.

### Bài 1: Nhận diện trạng thái

`CD-M410` đã được tiếp nhận. `CV-M410` hoàn thành số lượng 1. Bản kết quả đang chờ duyệt. Người bệnh đã nộp phần mình; bảo hiểm chưa gửi phản hồi chấp nhận thanh toán và chưa trả tiền.

Đầu ra: một bảng năm dòng cho yêu cầu, thực hiện, bản kết quả, giao nhận và tài chính, mỗi dòng ghi kết luận được phép và thông tin chưa đủ. Nêu dữ kiện còn thiếu để xác định công nợ bảo hiểm đã được xác nhận. Không suy ra số tiền vì đề chưa cho giá và phân bổ.

### Bài 2: Hủy cạnh tranh với bắt đầu

Trung tâm nhận phê duyệt hủy `CD-M411` trước khi nhận sự kiện bắt đầu từ đơn vị thực hiện. Tuy nhiên sự kiện bắt đầu có thời điểm thực tế sớm hơn. Đề nghị hủy dựa trên giả định “chưa thực hiện”.

Đầu ra: một quyết định tạm thời kèm lý do, danh sách ít nhất bốn bằng chứng cần đối chiếu và hai bên có trách nhiệm kết luận. Nêu cách giữ lịch sử nếu thực tế đã bắt đầu; không đề xuất quy tắc tự dừng hoạt động đang thực hiện.

### Bài 3: Tự đối soát số tiền

Một tình huống **độc lập**, không cộng vào mục 10: `CD-M412` có giá giả lập 500.000 đ, phần người bệnh 200.000 đ, phần bảo hiểm 300.000 đ. Người bệnh đã nộp đủ 200.000 đ; bảo hiểm chưa trả. Chỉ định được hủy hợp lệ trước thực hiện. Chính sách giả lập cho phép điều chỉnh toàn bộ giá trị và hoàn đủ phần người bệnh; tiền hoàn mới được duyệt, **chưa chi trả**.

Đầu ra: bảng giá trị thuần, công nợ bảo hiểm, số tiền còn giữ thực tế và khoản phải hoàn tại thời điểm duyệt, sau đó tại thời điểm giả định chi hoàn đủ 200.000 đ. Giải thích vì sao không được báo dòng tiền thuần bằng 0 ngay lúc duyệt hoàn; chỉ rõ chứng từ phải giữ.

### Bài 4: Thiết kế kiểm thử gửi lặp và quyền hủy

Chỉ định giả lập `CD-M413` đã gửi từ hệ thống `HT-M`, khóa `GUI-M413-01`, số lượng 1; đơn vị nhận đã tiếp nhận và tạo `CV-M413` đang `READY`, chưa bắt đầu. Dịch vụ không bắt buộc thu trước theo chính sách bài tập; chưa ghi khoản tính phí, chưa thu tiền, chưa có bản kết quả hoặc lần giao nào. Nhân viên hỗ trợ chỉ có quyền nhập nháp và xem trạng thái trong phạm vi được cấp, không có quyền gửi sửa đổi hoặc duyệt hủy.

Các lần gửi do cổng tích hợp truyền lại theo ủy quyền hợp lệ của lần gửi gốc: (a) cùng nguồn/khóa/nội dung; (b) cùng nguồn/khóa nhưng số lượng 2. Sau đó nhân viên hỗ trợ (c) thử áp dụng hủy; cuối cùng người yêu cầu có thẩm quyền (d) tạo đề nghị hủy nhưng chưa được duyệt và chưa có xác nhận từ đơn vị thực hiện.

Đầu ra: bốn tiêu chí Given–When–Then tương ứng (a)–(d), bảng năm trục sau cả chuỗi và các trường lịch sử tối thiểu. Phải phân biệt lần truyền hợp lệ với hành động người dùng không đủ quyền; không dùng phát hiện trùng để bỏ qua kiểm tra quyền.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

**Bài 1.**

| Trục | Kết luận và giới hạn |
|---|---|
| Yêu cầu | Đã tiếp nhận; chỉ được đóng `COMPLETED/ALL_PERFORMED` khi xác nhận số lượng 1 là toàn bộ phạm vi và đủ căn cứ đóng, vì đề chưa nói có công việc khác hay không |
| Thực hiện | `CV-M410` là `COMPLETED`, số lượng 1; không suy ra phạm vi ngoài công việc này |
| Bản kết quả | Đang chờ duyệt, chưa `APPROVED` hoặc `RELEASED`; phải dùng trạng thái tương ứng trong bộ mã nội bộ đã chốt |
| Giao nhận | Chưa có bằng chứng đã giao bản kết quả; không tự gán `DELIVERED` từ trạng thái công việc |
| Tài chính | Ghi riêng khoản người bệnh đã nộp và phía bảo hiểm chưa phản hồi/chưa trả. Cần giá, phân bổ, trạng thái chấp nhận và quy tắc ghi nhận công nợ để xác định số tiền; phân bổ dự kiến không thay cho khoản đã được bảo hiểm chấp nhận |

**Bài 2.** Không áp dụng nhánh `CANCELLED` trước thực hiện; giữ đề nghị hủy ở trạng thái chờ rà soát hoặc chuyển nhánh theo mô hình đã duyệt, vì sự kiện bắt đầu thực tế sớm hơn làm mất căn cứ “chưa thực hiện”. Đối chiếu mã chỉ định/công việc, phiên bản, thời điểm thực tế, thời điểm trung tâm nhận, nguồn/mã sự kiện và phần đã làm. Người có thẩm quyền quyết định hủy/dừng cùng người phụ trách đơn vị thực hiện phải kết luận theo quy trình. Nếu dừng phần còn lại được chấp thuận thì giữ sự kiện bắt đầu, phần đã làm và căn cứ dừng; chỉ đóng một phần khi mọi công việc đã có kết luận, không hồi tố thành chưa làm.

**Bài 3.**

| Chỉ tiêu | Đã duyệt hoàn, chưa chi | Sau khi chi đủ 200.000 đ |
|---|---:|---:|
| Giá trị thuần sau điều chỉnh | 0 | 0 |
| Công nợ bảo hiểm | 0 | 0 |
| Tiền thuần cơ sở còn giữ của người bệnh | 200.000 | 0 |
| Khoản phải hoàn chưa chi | 200.000 | 0 |

Chưa chi thì chưa có dòng tiền ra; phê duyệt chỉ xác lập việc được phép hoàn và khoản phải hoàn cần xử lý. Ở thời điểm đầu, 200.000 đ đang giữ có nghĩa vụ hoàn tương ứng, không phải doanh thu thuần hay công nợ người bệnh. Không áp dụng máy móc đẳng thức cuối mục 10 khi còn khoản phải hoàn treo. Giữ phiếu thu gốc, chứng từ điều chỉnh, phê duyệt hoàn và bổ sung chứng từ chi khi thực tế chi trả.

**Bài 4.** Bộ tiêu chí mẫu:

| Nhánh | Given–When–Then rút gọn |
|---|---|
| (a) | Given lần gửi gốc hợp lệ đã tạo `CD-M413`; When cổng truyền lại cùng nguồn/khóa/nội dung trong phạm vi ủy quyền; Then trả cùng mã/trạng thái, giữ một công việc số lượng 1, ghi lần truyền lại và không thêm khoản tính phí |
| (b) | Given khóa đã gắn số lượng 1; When cổng gửi cùng khóa với số lượng 2; Then báo xung đột, không ghi đè hoặc tạo yêu cầu mới, giữ phiên bản đang có để người có quyền xử lý sửa đổi riêng |
| (c) | Given nhân viên hỗ trợ không có quyền áp dụng hủy; When người này thử hủy; Then từ chối hành động, ghi sự kiện từ chối theo quyền và không làm đổi yêu cầu hoặc công việc |
| (d) | Given người yêu cầu có quyền đề nghị hủy; When lập đề nghị nhưng chưa duyệt/chưa có xác nhận đơn vị thực hiện; Then lưu đề nghị `PENDING`, chưa ghi `CANCELLED` và chưa tự chặn/dừng công việc nếu chưa có lệnh chặn hợp lệ |

Sau chuỗi, yêu cầu vẫn `ACCEPTED` kèm đề nghị hủy `PENDING`; công việc vẫn `READY`; bản kết quả `NOT_CREATED`; giao nhận `NOT_SENT`; tài chính chưa ghi tính phí/thu/hoàn, không tự sinh công nợ do hành động hủy. Lịch sử lưu đối tượng, phiên bản, tác nhân/nguồn, vai trò và đơn vị, hành động, kết quả cho phép/từ chối/xung đột, khóa/mã sự kiện, thời điểm thực tế và thời điểm nhận. Lý do phải tách quyền với chống gửi lặp: lần truyền đúng khóa không cấp thêm quyền nghiệp vụ cho người xem trạng thái hoặc người dùng lại khóa đã lộ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao yêu cầu `COMPLETED/ALL_PERFORMED`, bản kết quả `DRAFT` và công nợ bảo hiểm còn mở có thể cùng đúng?
2. Xác nhận thông điệp đã tới cổng khác xác nhận tiếp nhận công việc ở điểm nào? Chủ thể nào chịu trách nhiệm với xác nhận thứ hai?
3. `REJECTED`, `CANCELLED` và `STOPPED` khác nhau thế nào trong mô hình của bài?
4. Vì sao cùng người bệnh, dịch vụ và lượt nhưng hai khóa gửi khác nhau chưa đủ để tự gộp hai chỉ định?
5. Khi v2 thay thế bản kết quả v1 đã giao, những liên kết và bằng chứng nào phải giữ? Có tự tính thêm một dịch vụ không?
6. Vì sao được duyệt hủy không đồng nghĩa được hoàn tiền, và quản trị kỹ thuật không mặc nhiên được quyết định cả hai?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. Ba nhãn thuộc các trục khác nhau: phạm vi yêu cầu đã làm đủ, bản thông tin chưa phát hành và nghĩa vụ tiền chưa tất toán. Tách riêng giúp không bỏ sót hàng chờ kết quả hoặc gán sai bảo hiểm đã trả.
2. Cổng nhận chỉ chứng minh mức giao nhận thông điệp mà cổng xác nhận; tiếp nhận công việc là đơn vị đích có quyền xác nhận nhận trách nhiệm, đúng mã và phiên bản. Bộ phận tiếp nhận/điều phối được phân công chịu trách nhiệm theo mô hình cơ sở, không phải mọi tài khoản gửi được phản hồi kỹ thuật.
3. `REJECTED` là đơn vị đích từ chối trước khi chấp nhận; `CANCELLED` của yêu cầu chỉ dùng khi chưa bắt đầu phần nào và hủy đã đủ căn cứ áp dụng; `STOPPED` của công việc giữ sự thật đã bắt đầu nhưng không tiếp tục hết phạm vi. Chúng không dùng thay nhau vì báo cáo số lượng và nhánh xử lý tiếp khác nhau.
4. Có thể tồn tại hai nhu cầu hợp lệ khác nhau. Các trường giống nhau chỉ tạo nghi ngờ trùng cần người có quyền xem xét; tự gộp có thể làm mất nhu cầu hoặc đổi phạm vi đã được xác nhận.
5. Giữ liên kết chỉ định/công việc nguồn, quan hệ v1 → v2, người duyệt/phát hành, thời điểm hiệu lực, các lần giao từng bản và bên được phép nhận/thông báo thay thế. Không tự tăng dịch vụ hoặc phí vì đây là phiên bản thông tin, không phải bằng chứng của lần thực hiện mới.
6. Hủy xác định kết luận về yêu cầu/công việc, còn hoàn tiền cần căn cứ điều chỉnh nghĩa vụ, phân bổ từng bên, quyền duyệt và chứng từ chi riêng. Quyền quản trị kỹ thuật không thay cho thẩm quyền nghiệp vụ và phân nhiệm thu ngân/kế toán, nên không được dùng nó để tự quyết định hủy hoặc chi hoàn.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi chỉ định có mã ổn định, nguồn gửi, phiên bản phạm vi và liên kết đúng hồ sơ/lượt; lịch hẹn được để tùy chọn đúng quy tắc, không tạo liên kết giả.
- [ ] Bảng chuyển yêu cầu ghi rõ người có quyền, điều kiện trước/sau và bằng chứng cho nháp, gửi, nhận, từ chối, hoàn thành và hủy.
- [ ] Năm trục yêu cầu, thực hiện, bản kết quả, giao nhận và tài chính được hiển thị/đối soát riêng; không dùng thu tiền để suy ra đã thực hiện.
- [ ] Kiểm thử cùng nguồn/khóa/nội dung không tạo thêm chỉ định, công việc hoặc khoản tính phí; cùng khóa khác nội dung có kết quả xung đột.
- [ ] Kiểm thử hủy trước bắt đầu yêu cầu cả phê duyệt và xác nhận thực tế/chặn bắt đầu mới; sự kiện đến muộn không bị bỏ qua theo thứ tự nhận tin.
- [ ] Nhánh đã bắt đầu hoặc hoàn thành giữ phần đã làm, không hồi tố `CANCELLED` chưa thực hiện; dừng/đóng một phần có người có quyền kết luận.
- [ ] Mọi thay thế/thu hồi bản kết quả giữ phiên bản trước, phạm vi người nhận và từng lần giao, không tự sinh dịch vụ hoặc phí mới.
- [ ] Bảng đối soát tách giá trị thuần, nghĩa vụ người bệnh/bảo hiểm, tiền thực thu/hoàn và công nợ; khoản phải hoàn treo không bị coi là đã chi.
- [ ] Nhật ký có tác nhân, vai trò, đơn vị, trước/sau, phiên bản, lý do, nguồn/mã sự kiện và hai mốc thời gian; quyền xem nhật ký không lộ nội dung ngoài nhiệm vụ.
- [ ] Toàn bộ ví dụ dùng dữ liệu giả lập và chỉ mô tả nghiệp vụ; bảng ánh xạ liên thông được kiểm chứng theo phiên bản chuẩn thay vì suy từ nhãn nội bộ.

## Tài liệu tham khảo

Bộ trạng thái và chính sách trong bài là thiết kế vận hành giả lập. Các tài liệu chính thức sau hỗ trợ việc tách đối tượng, **không chứng minh mô hình nội bộ đã tương thích FHIR**:

- [HL7 FHIR R4 ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html): mô tả tài nguyên yêu cầu dịch vụ và quan hệ với các tài nguyên phục vụ thực hiện/đầu ra. Trạng thái yêu cầu không thay thế tất cả trạng thái của các đối tượng liên quan.
- [HL7 FHIR R4 Task](https://hl7.org/fhir/R4/task.html): mô tả hoạt động được theo dõi qua các trạng thái xử lý, hữu ích để phân biệt yêu cầu với công việc hoàn thành yêu cầu.
- [HL7 FHIR R4 DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html): mô tả thông tin bản báo cáo và liên kết tới yêu cầu nguồn; chỉ tham chiếu cấu trúc quản lý thông tin, không hướng dẫn diễn giải nội dung chuyên môn.

Khi triển khai, BA phải chốt phiên bản chuẩn, phạm vi tích hợp, hệ thống sở hữu từng sự thật, bảng ánh xạ mã và cách bảo toàn lịch sử. Một trạng thái nội bộ như `ACCEPTED` không được gán sang mã chuẩn chỉ vì có tên gần giống.
