# Cân điện tử và thiết bị đo kích thước trong việc chốt dữ liệu kiện

> **Trọng tâm bài học:** Đặc tả cách gắn kết quả cân và đo kích thước với đúng kiện, đúng phiên đo và đúng phiên bản đóng gói trước khi chốt cho vận hành. **Nguyên tắc cốt lõi:** Số đo chỉ là bằng chứng đầu vào; quyết định chốt phải giữ nguồn gốc, kiểm soát hiệu lực và không tự thay thế xác nhận bàn giao, giao hàng hay thu hộ.

## Mục tiêu học tập

- Phân biệt bản ghi đo, bộ dữ liệu đã chốt và trạng thái vận chuyển của kiện trong một vận đơn nhiều kiện.
- Thiết kế điều kiện ghép kết quả cân và kích thước bằng mã kiện, phiên đo, phiên bản đóng gói và nguồn được phép.
- Tính khối lượng quy đổi và khối lượng tính cước theo chính sách giả định mà không ghi đè số đo gốc hoặc COD.
- Xác định kết quả nghiệp vụ khi gặp quét trùng, bản tin đến muộn, xung đột nội dung hoặc dữ liệu ngoại tuyến.
- Viết quy tắc và tiêu chí nghiệm thu cho mở lại số đo, giao một phần và đối soát COD có chênh lệch.

## 1. Chốt dữ liệu kiện là một quyết định vận hành

Một kiện đã được quét mã không có nghĩa là trọng lượng và kích thước của nó đã đủ tin cậy để chuyển sang bước tiếp theo. Mã quét trả lời câu hỏi **đang xử lý kiện nào**; cân và thiết bị đo kích thước cung cấp bằng chứng cho câu hỏi **kiện đó có đặc tính vật lý nào ở lần đóng gói này**. Chốt dữ liệu là quyết định gắn một bộ thông tin đã được kiểm tra với đúng kiện, đúng phiên bản đóng gói và đúng mục đích sử dụng.

Trong kho và mạng lưới giao nhận, bộ dữ liệu này có thể phục vụ:

- Xác định điều kiện tiếp nhận theo giới hạn của tuyến, dịch vụ hoặc phương tiện.
- Lập kế hoạch vị trí chứa, tải khai thác và phân luồng kiện theo quy tắc đã được doanh nghiệp phê duyệt.
- Tính một đầu vào tính cước khi dịch vụ sử dụng khối lượng thực tế, khối lượng quy đổi hoặc cả hai.
- Đối chiếu chênh lệch khi nhận hàng từ người gửi, bàn giao giữa hai điểm hoặc phát hiện kiện bị thay đổi bao bì.
- Cung cấp dấu vết giải thích vì sao một kiện bị giữ lại hoặc vì sao một dữ liệu tính cước được sửa.

Không nên thiết kế một nút “Chốt cân” vừa xác nhận số đo, vừa xác nhận đủ hàng của cả đơn, vừa tự động tạo kết quả bàn giao. Đó là các quyết định khác nhau, có bằng chứng và người chịu trách nhiệm khác nhau.

### Phân biệt các đối tượng

| Đối tượng | Ý nghĩa trong bài | Quan hệ với phép đo |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại hoặc yêu cầu thực hiện cho một tập hàng | Một đơn có thể đóng thành nhiều kiện; không lấy số cân của một kiện làm số cân cả đơn |
| Kiện hàng | Đơn vị vật lý được đóng gói, nhận diện và di chuyển | Đối tượng trực tiếp được cân, đo, tái đóng gói và bàn giao |
| Vận đơn | Hồ sơ vận chuyển theo mô hình của doanh nghiệp | Có thể liên kết một hoặc nhiều kiện; số đo phải giữ được nguồn gốc về từng kiện |
| Lần giao | Một lần tổ chức giao nhận theo kế hoạch hoặc phát sinh | Dùng dữ liệu kiện phù hợp để tác nghiệp; không tạo lại số đo chỉ vì có lần giao mới |
| Bản ghi đo | Một lần thu nhận số cân, kích thước và ngữ cảnh | Là bằng chứng đầu vào; chưa mặc nhiên là bộ dữ liệu đã chốt |
| Phiên bản đóng gói | Một cấu hình vật lý cụ thể của kiện, gồm bao bì và hàng bên trong | Thay đổi cấu hình có thể làm bộ số đo cũ không còn áp dụng |

Bài học chỉ xét hàng hóa thông thường và quy trình cân, đo được cho phép tại cơ sở. Các ngưỡng, phương pháp và công thức trong ví dụ là chính sách học tập giả định, không phải tuyên bố về yêu cầu pháp lý hay độ phù hợp đo lường của một thiết bị.

## 2. Cân và thiết bị đo kích thước đóng góp dữ liệu gì?

### 2.1. Khối lượng không tách rời đối tượng được cân

Cân điện tử có thể gửi một giá trị cùng đơn vị, thời điểm, mã thiết bị và tín hiệu trạng thái. Về nghiệp vụ, cần biết giá trị đó mô tả điều gì:

- Khối lượng của kiện đã đóng gói hoàn chỉnh, gồm hàng và bao bì.
- Khối lượng của một tập nhiều kiện trên cùng một lần cân.
- Khối lượng của một đơn vị chứa như thùng lớn hoặc pallet.
- Một kết quả mà hệ thống chưa xác định được đối tượng chính xác.

Nếu quy trình yêu cầu cân từng kiện hoàn chỉnh, số cân một xe đẩy chứa ba kiện không thể tự động chia đều cho ba mã kiện. Tương tự, một số đo chưa rõ có tính bao bì hay chưa không được âm thầm dùng thay cho khối lượng kiện.

BA phải ghi rõ khái niệm nghiệp vụ mà trường `gross_weight` đại diện. Quy trình xác nhận trạng thái sẵn sàng của thiết bị và cách xử lý kết quả không hợp lệ phải theo hướng dẫn được cơ sở cho phép. Phần mềm không được hướng dẫn nhân viên can thiệp vào thiết bị hoặc bỏ qua kiểm soát để lấy được một con số.

### 2.2. Kích thước là bộ số đo theo một quy ước

Thiết bị đo kích thước thường cung cấp ba chiều. BA cần xác nhận cách gọi dài, rộng, cao trong quy trình: theo hướng đặt kiện, theo thứ tự cạnh, hay theo quy ước của dịch vụ. Cùng một bộ cạnh nhưng khác thứ tự có thể không đổi thể tích, song vẫn ảnh hưởng điều kiện giới hạn một cạnh hoặc khả năng phân luồng.

Quy định cần trả lời:

- Đo kiện sau khi đã đóng gói xong hay ở một thời điểm khác?
- Phần nhô ra, bao bì mềm hoặc hình dạng không đều được xử lý bằng quy trình nào?
- Thiết bị có trả về trạng thái không đo được, ngoài phạm vi hoặc kết quả cần kiểm tra không?
- Trường hợp nào chuyển sang trạm khác hoặc quy trình đo thay thế được phê duyệt?

Không mặc định mọi kiện đều là một khối hộp cứng đo tự động được. Với kiện không phù hợp, kết quả đúng của quy trình có thể là **giữ kiện để xác minh**, không phải điền ba số ước lượng cho đủ biểu mẫu.

### 2.3. Số đo gốc, số đo chuẩn hóa và số dùng tính toán

Nên phân biệt ba lớp dữ liệu:

1. **Kết quả nhận được:** giá trị, đơn vị, tín hiệu chất lượng và nguồn cung cấp như lúc thu nhận.
2. **Giá trị chuẩn hóa:** đổi về đơn vị thống nhất để kiểm tra và so sánh, không làm mất nguồn gốc.
3. **Giá trị dẫn xuất:** thể tích, khối lượng quy đổi, khối lượng tính cước hoặc nhóm phân luồng theo chính sách.

Ví dụ, `8.40 kg` và `8400 g` có thể biểu diễn cùng một khối lượng sau chuẩn hóa. Không được so sánh hai số thuần `8.40` và `8400` rồi kết luận chênh lệch nghiêm trọng. Đổi đơn vị cũng không tạo ra độ chính xác bổ sung cho kết quả ban đầu.

Nếu hệ thống cần làm tròn để tính cước, vẫn phải giữ số đo đã nhận và quy tắc đã áp dụng. Không ghi đè số cân gốc thành số khối lượng tính cước.

## 3. Luồng nghiệp vụ từ quét mã đến chốt

Một luồng tham chiếu cho trạm cân, đo từng kiện:

```mermaid
flowchart TD
    A["Nhận diện kiện và phiên bản đóng gói"] --> B["Kiểm tra trạm, thiết bị và quyền thao tác"]
    B --> C["Thu nhận cân và kích thước trong cùng phiên"]
    C --> D{"Đủ trường, đúng đơn vị, đúng liên kết và kết quả được chấp nhận?"}
    D -->|Không| E["Giữ kiện và chuyển xác minh có lý do"]
    E --> F["Đo lại hoặc dùng quy trình thay thế được duyệt"]
    F --> C
    D -->|Có| G["Đối chiếu dữ liệu trước và quy tắc dịch vụ, tuyến"]
    G --> H{"Có chênh lệch cần xác minh?"}
    H -->|Có| E
    H -->|Không| I["Chốt bộ dữ liệu có phiên bản và dấu vết"]
    I --> J{"Đạt giới hạn tuyến và các điều kiện xuất khác?"}
    J -->|Có| K["Cung cấp dữ liệu cho bước sau và tác nghiệp tiếp"]
    J -->|Không| L["Giữ bộ đo hợp lệ, xử lý tuyến hoặc điều kiện còn thiếu"]
```

### Bước 1: Nhận diện đúng kiện

Nhân viên hoặc cơ chế nhận diện được cho phép xác định mã kiện tại trạm. Hệ thống kiểm tra mã tồn tại, thuộc luồng tác nghiệp này và chưa bị thay thế bởi một mã kiện khác. Việc quét mã vận đơn cần giải quyết rõ nếu vận đơn đang có nhiều kiện: không cho trạm đo đoán kiện nào trong số đó.

Một phiên đo cần có định danh riêng để liên kết phép cân và phép đo kích thước. Trạm phải ngăn việc ghép số cân của kiện trước với kích thước của kiện sau. Chỉ việc hai bản tin đến sát nhau theo thời gian chưa đủ chứng minh chúng cùng thuộc một kiện.

### Bước 2: Thu nhận bằng chứng

Lưu kết quả kèm mã kiện, phiên bản đóng gói, phiên đo, thiết bị, trạm và thời điểm. Nếu hai thiết bị cung cấp dữ liệu tách biệt, phải có quy tắc ghép đã được kiểm chứng trong quy trình: cùng phiên đo, cùng kiện và cùng cấu hình đóng gói. Các kết quả không ghép chắc chắn được phải chờ xác minh.

Trạng thái thiết bị báo lỗi, quá phạm vi, chưa sẵn sàng hoặc kết quả chưa đạt điều kiện chấp nhận không được bỏ đi chỉ để giữ số đo. Không cần đưa toàn bộ chẩn đoán kỹ thuật lên màn hình tác nghiệp, nhưng phải diễn đạt được nhân viên cần giữ kiện, đo lại hay chuyển xử lý.

### Bước 3: Kiểm tra nghiệp vụ

Kiểm tra bắt buộc gồm mã kiện hợp lệ, phiên bản đóng gói còn hiệu lực, đủ trường, đơn vị được hỗ trợ, số đo phù hợp và nguồn được phép. Tùy chính sách, kiểm tra thêm chênh lệch với lần đo trước, điều kiện tuyến và giới hạn tiếp nhận của trạm.

Cần tách hai câu hỏi:

- **Kết quả có đủ điều kiện sử dụng không?** Ví dụ bản ghi không thiếu đơn vị và thuộc đúng kiện.
- **Kiện có đủ điều kiện đi tuyến này không?** Ví dụ một cạnh vượt giới hạn dịch vụ.

Kiện vượt giới hạn tuyến vẫn có thể có kết quả đo hợp lệ. Nếu gộp thành “cân lỗi”, kho sẽ mất dữ liệu hữu ích và không biết phải đổi tuyến hay đo lại.

### Bước 4: Chốt và phát hành dữ liệu

Một bộ chốt phải chỉ rõ bản ghi nào được chấp nhận. Khi chốt thành công, bên tiêu thụ nhận được phiên bản dữ liệu, trạng thái và các giá trị cần thiết, không chỉ nhận một con số không nguồn gốc.

Được chốt số đo không có nghĩa là tự động được xuất kho. Kiện có thể còn thiếu chứng từ, chưa khớp bảng kê, đang có tranh chấp bàn giao hoặc chờ điều kiện khác. Ngược lại, việc có người quét xuất kho không phải bằng chứng cho phép tự điền số đo còn thiếu.

## 4. Bộ dữ liệu cần thống nhất với kho, vận chuyển và tính cước

| Nhóm | Trường nghiệp vụ gợi ý | Lý do cần có |
|---|---|---|
| Nhận diện | Mã kiện, mã vận đơn liên quan, mã đơn liên quan | Truy vết mà không đánh đồng các đối tượng |
| Cấu hình vật lý | Phiên bản đóng gói, trạng thái bao bì | Ngăn áp dụng số đo trước khi thay bao bì |
| Phiên thu nhận | Mã phiên đo, mã bản ghi cân, mã bản ghi kích thước | Ghép đúng bằng chứng cho một lần xử lý |
| Giá trị gốc | Khối lượng, dài, rộng, cao và đơn vị từng trường | Giữ được ý nghĩa trước chuẩn hóa |
| Nguồn | Mã trạm, mã thiết bị, phương thức tự động hoặc quy trình thay thế | Biết số đo được tạo ở đâu, theo luồng nào |
| Thời gian | Thời điểm đo, thời điểm nhận bản tin, thời điểm chốt | Xử lý cập nhật muộn và giải thích lịch sử |
| Chất lượng | Tín hiệu kết quả, lỗi hoặc lý do cần xác minh | Không biến dữ liệu lỗi thành dữ liệu hợp lệ |
| Quyết định | Chấp nhận, từ chối, chờ xác minh; người hoặc cơ chế quyết định | Phân định trách nhiệm |
| Chốt | Mã bộ chốt, phiên bản, bộ số đo được chọn, phiên bản quy tắc | Tái hiện quyết định đã xảy ra |
| Điều chỉnh | Lý do mở lại, người duyệt, liên kết phiên bản thay thế | Không xóa dấu vết của dữ liệu đã sử dụng |

Tùy bối cảnh, ảnh kiện hoặc tài liệu bàn giao có thể là bằng chứng bổ sung nếu được phép thu thập. Chỉ giữ nội dung cần cho việc xác minh, phân quyền người xem và quy định thời hạn lưu; không thu thập thêm dữ liệu người nhận chỉ vì trạm có camera.

Ví dụ một bộ bằng chứng trước quyết định chốt, các tên trường chỉ để minh họa hợp đồng dữ liệu:

```json
{
  "package_id": "KIEN-001",
  "packaging_revision": 2,
  "measurement_session_id": "DO-001-R2",
  "weight_record_id": "CAN-001-R2",
  "dimension_record_id": "KTH-001-R2",
  "gross_weight": { "value": "8.70", "unit": "kg" },
  "dimensions": {
    "length": "62", "width": "42", "height": "32", "unit": "cm"
  },
  "source_station": "TRAM-02",
  "result_state": "READY_FOR_REVIEW",
  "rule_version": "QUY-TAC-NOI-BO-01"
}
```

Giá trị `READY_FOR_REVIEW` ở đây là trạng thái của **bộ dữ liệu đo**, không phải trạng thái vận chuyển của kiện. Bản ghi chốt thực tế còn cần ngữ cảnh thời gian, nguồn và quyết định như trong bảng trên. Các trường minh họa không thay thế việc thống nhất định nghĩa dữ liệu với từng hệ thống.

## 5. Quy tắc chốt, mở lại và điều chỉnh

### 5.1. Một mô hình trạng thái riêng cho dữ liệu đo

| Trạng thái dữ liệu | Ý nghĩa | Hành động tiếp theo điển hình |
|---|---|---|
| Chưa có dữ liệu | Chưa đủ bằng chứng cân, đo của phiên bản hiện hành | Thu nhận dữ liệu |
| Đang thu nhận | Đã xác định kiện nhưng chưa đủ bộ | Chờ phần còn thiếu hoặc hủy phiên có lý do |
| Chờ xác minh | Có kết quả cần người có quyền giải quyết | Giữ kiện hoặc chuyển luồng được phê duyệt |
| Đã chốt | Có một bộ dữ liệu được chấp nhận cho phiên bản đóng gói | Cho phép sử dụng theo mục đích đã quy định |
| Mất hiệu lực | Bộ chốt không còn áp dụng cho cấu hình hiện tại | Mở phiên mới, giữ lịch sử cũ |

“Không dùng cho tính cước” và “không dùng cho phân tuyến” có thể là các điều kiện sử dụng khác nhau. Nếu doanh nghiệp có nhiều mục đích, mô hình cần diễn đạt rõ hiệu lực theo mục đích, tránh một cờ `valid` che giấu sự khác biệt.

### 5.2. Quy tắc tham chiếu cần đặc tả

- Mỗi kiện, phiên bản đóng gói và mục đích chỉ có một bộ chốt hiện hành; các bản cũ giữ ở lịch sử.
- Chỉ chốt khi bộ cân và kích thước đáp ứng các trường bắt buộc của dịch vụ. Dịch vụ không yêu cầu kích thước phải được khai báo rõ, không coi giá trị rỗng là số không.
- Không chấp nhận giá trị không dương, đơn vị không hỗ trợ hoặc kết quả ngoài điều kiện sử dụng của thiết bị theo cấu hình được phê duyệt.
- Đo lại không mặc nhiên thay thế bộ chốt. Phải biết đó là phép đo kiểm tra, ứng viên thay thế hay phép đo cho một phiên bản đóng gói mới.
- Thay bao bì, thêm hàng, rút hàng hoặc tách/gộp kiện phải tạo thay đổi có kiểm soát. Không giữ nguyên hiệu lực bộ chốt cũ chỉ vì mã kiện chưa đổi.
- Nếu tách kiện thành các mã mới, các kiện mới có hồ sơ và số đo riêng; giữ liên kết với kiện nguồn. Không phân bổ kích thước của kiện nguồn theo tỷ lệ hàng hóa.
- Chỉ người hoặc vai trò được giao quyền mới được duyệt kết quả thay thế, với lý do và bằng chứng theo quy trình. Không cho sửa số cũ mà mất dấu vết.
- Nếu đã phát hành dữ liệu cho bước sau, việc điều chỉnh phải thông báo bằng phiên bản mới và xác định phần việc bị ảnh hưởng. Không âm thầm sửa lịch sử của một bảng kê đã ký nhận.

Ngưỡng chênh lệch cần có chủ sở hữu nghiệp vụ và phiên bản chính sách. BA không tự đặt một tỷ lệ “chuẩn” cho mọi loại kiện, mọi trạm và mọi dịch vụ. Nếu có cả ngưỡng tuyệt đối và tương đối, phải định nghĩa rõ dùng điều kiện nào, xử lý mốc bằng ngưỡng ra sao và giá trị gốc nào được so sánh.

## 6. Khối lượng thực tế, khối lượng quy đổi và dữ liệu tính cước

Không phải dịch vụ nào cũng sử dụng cùng công thức. Giả sử riêng tình huống học tập này, doanh nghiệp phê duyệt:

```text
Đơn vị kích thước: cm
Khối lượng thực tế của kiện: kg, gồm bao bì hoàn chỉnh
Khối lượng quy đổi = dài × rộng × cao / 6.000
Khối lượng tính cước = giá trị lớn hơn giữa thực tế và quy đổi,
                       rồi làm tròn lên theo bậc 0,5 kg
Không làm tròn trung gian trong ví dụ
```

Đây là **quy tắc giả định của tình huống**, không phải quy tắc mặc định của ngành. Một dịch vụ khác có thể dùng hệ số, cách làm tròn, cách cộng nhiều kiện hoặc cấu trúc phụ phí khác.

Với kiện có khối lượng thực tế `8,40 kg`, kích thước `60 × 40 × 30 cm`:

- Thể tích: `72.000 cm³`.
- Khối lượng quy đổi: `72.000 / 6.000 = 12 kg`.
- Khối lượng tính cước theo giả định: `12 kg`.

Sau khi thay bao bì, kiện thành `8,70 kg`, kích thước `62 × 42 × 32 cm`:

- Thể tích: `83.328 cm³`.
- Khối lượng quy đổi: `83.328 / 6.000 = 13,888 kg`.
- Khối lượng tính cước sau làm tròn: `14 kg`.

Không được thay trường khối lượng thực tế `8,70` bằng `14`. Hai số phục vụ hai ý nghĩa khác nhau. Mức tiền cước còn phụ thuộc tuyến, dịch vụ, bảng giá và các điều kiện hợp đồng; chỉ phép tính trên chưa cho phép kết luận phải thu khách bao nhiêu.

Khi vận đơn có nhiều kiện, cần xác nhận tính riêng rồi cộng hay cộng giá trị trước rồi làm tròn. Hai cách có thể cho kết quả khác nhau. Không suy cách tính cấp vận đơn từ công thức một kiện.

### Không trộn tiền cước với COD

Số tiền COD là nghĩa vụ thu hộ được xác định theo yêu cầu và thỏa thuận áp dụng. Việc đo lại làm thay đổi dữ liệu tính cước không tự động làm thay đổi COD. Nếu doanh nghiệp có quy tắc thu thêm cước khi giao, phải thể hiện riêng khoản nào là thu hộ, khoản nào là cước, ai được duyệt và chứng từ nào cho phép thu.

Khi lệch tiền thu hộ, đối chiếu vận đơn, kết quả từng lần giao, bằng chứng giao hàng và bảng kê COD. Nhật ký cân, đo chỉ hỗ trợ xác minh kiện và diễn biến vật lý; nó không chứng minh người nhận đã trả tiền.

## 7. Ngoại lệ quyết định chất lượng vận hành

| Tình huống | Rủi ro nếu xử lý đơn giản | Quy tắc nghiệp vụ nên có |
|---|---|---|
| Quét trùng mã kiện trong cùng phiên | Tạo hai lần chốt hoặc hai dòng tính cước | Nhận diện thao tác lặp, trả lại kết quả hiện có; không tạo quyết định mới |
| Gửi lại bản tin đo do mất phản hồi | Nhân đôi bằng chứng hoặc kích hoạt downstream hai lần | Dùng định danh sự kiện ổn định; cùng sự kiện không sinh thêm hiệu lực |
| Cùng định danh nhưng nội dung khác | Ghi đè bằng chứng không rõ nguồn | Đánh dấu xung đột để xác minh; không coi là gửi lại bình thường |
| Số cân của kiện trước đến muộn | Ghép nhầm với kích thước kiện sau | Kiểm tra phiên đo, mã kiện và phiên bản đóng gói; không ghép chỉ theo thứ tự đến |
| Một kiện có hai phiên đang mở | Hai kết quả cùng được coi là hiện hành | Quy tắc sở hữu phiên và xử lý tranh chấp trước khi chốt |
| Thiếu kích thước bắt buộc | Vẫn tính cước bằng khối lượng thực tế | Giữ trạng thái chưa đủ dữ liệu, không thay rỗng bằng số không |
| Nhân viên đổi bao bì sau chốt | Phân tuyến và tính cước theo kích thước cũ | Mở lại có lý do, làm mất hiệu lực bộ cũ cho cấu hình mới |
| Chênh lệch giữa kho gửi và kho nhận | Tự kết luận thất thoát hoặc gian lận | Kiểm tra đúng kiện, cùng cấu hình, đơn vị, nguồn và bằng chứng bàn giao trước |
| Kết quả hợp lệ nhưng vượt giới hạn tuyến | Đo lại nhiều lần để tìm số nhỏ hơn | Giữ số đo hợp lệ, chuyển xử lý tuyến hoặc tiếp nhận theo chính sách |
| Thiết bị không cho kết quả phù hợp | Cho nhập bất kỳ số nào để giải phóng hàng | Dùng luồng thay thế được duyệt hoặc giữ kiện; có phân quyền và dấu vết |

### 7.1. Mất kết nối không biến kết quả tạm thành dữ liệu đã chốt

Nếu trạm được phép làm việc ngoại tuyến, cần phân biệt dữ liệu **đã lưu tại trạm**, **đã gửi**, **đã được hệ thống trung tâm chấp nhận** và **đã chốt**. Màn hình không được hiển thị “Đã chốt toàn hệ thống” chỉ vì lưu cục bộ thành công.

Chính sách vận hành phải nói rõ trong thời gian ngoại tuyến:

- Trạm có được tiếp tục nhận kiện, in nhãn hoặc cho kiện rời trạm không?
- Bằng chứng nào đi theo kiện nếu bước sau chưa nhìn thấy dữ liệu?
- Ai chịu trách nhiệm xử lý hàng chờ và bản ghi chưa được tiếp nhận?
- Điều kiện nào buộc dừng luồng này và chuyển sang quy trình dự phòng đã được duyệt?

Khi kết nối lại, gửi lại cùng sự kiện không được tạo bản đo mới. Hệ thống kiểm tra phiên bản đóng gói hiện hành và các quyết định đã phát sinh trong thời gian mất kết nối. Một kết quả ngoại tuyến hợp lệ tại thời điểm đo có thể đã lỗi thời vì kiện được đóng gói lại ở trạm khác.

### 7.2. Không dùng “bản tin đến sau cùng” làm quy tắc thắng

Cần giữ cả thời điểm đo và thời điểm tiếp nhận. Tuy vậy, thời gian trên thiết bị cũng không thay thế quan hệ phiên bản và liên kết đối tượng. Bản tin có giờ mới hơn nhưng thuộc phiên bản đóng gói cũ vẫn không được ghi đè bộ hiện hành.

Một sự kiện đến muộn có thể được lưu làm lịch sử, bị từ chối áp dụng hoặc chuyển xác minh. Dù chọn cách nào, hệ thống phải giải thích được quyết định. Không sắp xếp lại rồi xóa dấu vết khiến người kiểm tra tưởng kiện luôn có một số đo duy nhất.

## 8. Sản phẩm mẫu: một đơn, hai kiện, một kiện phải đóng lại

### Dữ kiện

Đơn `DH-041` được xử lý thành hai kiện `KIEN-001` và `KIEN-002`, cùng liên kết với vận đơn `VD-041`. Trong mô hình ví dụ, vận đơn cho phép giao nhiều kiện qua các lần giao riêng. Hai kiện là hai đối tượng vật lý độc lập, không phải hai bản ghi của cùng kiện.

Áp dụng công thức và cách làm tròn giả định tại mục 6. Các sự kiện dưới đây xảy ra theo trình tự nghiệp vụ; hệ thống có thể tiếp nhận bản tin không cùng trình tự đó.

| Mốc | Sự kiện |
|---|---|
| T1 | `KIEN-001`, phiên bản đóng gói 1, được đo `8,40 kg`, `60 × 40 × 30 cm`; bộ dữ liệu được chốt |
| T2 | Phát hiện bao bì cần thay trước khi bàn giao; người có quyền mở lại, tạo phiên bản đóng gói 2 |
| T3 | Phiên bản 2 được đo `8,70 kg`, `62 × 42 × 32 cm`; bộ mới được kiểm tra và chốt |
| T4 | Trạm gửi lại bản tin của phiên bản 1 vì trước đó chưa nhận phản hồi |
| T5 | `KIEN-002` đã có dữ liệu hợp lệ nhưng chưa được đưa vào chuyến này; bảng kê chuyến chỉ có `KIEN-001` |
| T6 | Lần giao thứ nhất giao thành công `KIEN-001`; `KIEN-002` vẫn chờ điều phối |

### Các quyết định cần xác định

1. Bộ số đo nào là hiện hành cho `KIEN-001` sau T3?
2. Bản tin đến muộn tại T4 có được đổi lại dữ liệu hiện hành hoặc tạo thêm cước không?
3. Bảng kê tại T5 có được ghi “đã bàn giao đủ hai kiện” không?
4. Bằng chứng nào cần có để đánh dấu giao thành công và xác nhận tiền thu hộ?

### Tự đối chiếu

Sau T3, bộ chốt phiên bản 2 là bộ hiện hành: khối lượng thực tế `8,70 kg`, bộ kích thước `62 × 42 × 32 cm`, khối lượng tính cước giả định `14 kg`. Bộ phiên bản 1 còn được giữ làm lịch sử, không còn áp dụng cho cấu hình hiện tại. Việc T4 đến muộn không đảo ngược quyết định mở lại và chốt phiên bản 2.

Nếu T4 là gửi lại cùng định danh và cùng nội dung đã tiếp nhận, hệ thống xử lý như sự kiện lặp. Nếu đây là bản ghi chưa từng tiếp nhận nhưng thuộc phiên bản 1, hệ thống xử lý theo quy tắc dữ liệu cũ; không cho nó thay bộ hiện hành. Cả hai trường hợp đều không tự phát sinh thêm một lần thu cước.

T5 chỉ chứng minh dự kiến hoặc thực tế bàn giao `KIEN-001` theo trạng thái chứng từ và xác nhận của các bên. Phải lưu danh sách kiện cụ thể, không suy “đủ đơn” từ việc một kiện có số đo đã chốt. Chỉ đánh dấu bàn giao khi có bằng chứng bàn giao theo quy trình; có tên trong bảng kê chưa đủ nếu bảng kê mới ở dạng nháp.

T6 chỉ hoàn tất lần giao với `KIEN-001` theo bằng chứng giao hàng. Đơn và vận đơn vẫn phải phản ánh còn `KIEN-002` chưa giao. Tiền COD phải phân bổ và xác nhận theo chính sách giao một phần đã được duyệt, không suy từ tỷ trọng khối lượng của hai kiện. Nếu chính sách này chưa tồn tại, đó là điểm cần làm rõ trước khi cho phép giao một phần có thu hộ.

### Sản phẩm đầu ra: sổ quyết định và quy tắc phát hành

Bảng dưới là kết quả đặc tả hoàn chỉnh cho T1–T6. Các mã bộ chốt là mã minh họa để truy vết trong sản phẩm mẫu, không phải mã do thiết bị tự suy ra. Với T6, giả định bằng chứng giao hàng hợp lệ đã xác nhận đúng `KIEN-001`; tình huống không cung cấp số tiền hay xác nhận thu tiền nên không kết luận đã thu COD.

| Mốc | Hồ sơ đo và hiệu lực sau xử lý | Đầu ra cho vận hành và đối soát |
|---|---|---|
| T1 | `CHOT-001-R1` hiện hành cho phiên bản 1; thực tế `8,40 kg`, `60 × 40 × 30 cm`, tính cước giả định `12 kg` | Cho phép bên tiêu thụ sử dụng bộ này theo mục đích đã duyệt; chưa có xác nhận bàn giao hoặc giao thành công |
| T2 | Giữ lịch sử `CHOT-001-R1`, đánh dấu không còn dùng cho cấu hình mới; phiên bản 2 đang chờ đủ bằng chứng | Dừng sử dụng bộ cũ cho cấu hình mới, giao tác vụ cân đo lại cho trạm phụ trách; không xóa dữ liệu đã dùng trước đó |
| T3 | `CHOT-001-R2` hiện hành cho phiên bản 2; thực tế `8,70 kg`, `62 × 42 × 32 cm`, quy đổi `13,888 kg`, tính cước giả định `14 kg` | Phát hành phiên bản mới cùng tham chiếu bản cân và kích thước; xác định nhãn hoặc dữ liệu tuyến, cước nào cần cập nhật |
| T4 | Không thay đổi `CHOT-001-R2`; cùng định danh và nội dung thì nhận diện gửi lại, bản ghi mới của phiên bản 1 thì lưu lịch sử có lý do không áp dụng | Không tạo thêm bộ chốt, lần bàn giao hay nghĩa vụ thu; trả kết quả xử lý có thể truy vết cho trạm gửi |
| T5 | Không thay đổi số đo của hai kiện; bảng kê chuyến có đúng một dòng `KIEN-001` | Chỉ xác nhận bàn giao kiện này khi có bằng chứng bên giao, bên nhận theo quy trình; `KIEN-002` chưa lên chuyến, không ghi đủ hai kiện |
| T6 | Bộ đo hiện hành giữ nguyên; nhật ký lần giao gắn `KIEN-001` và bằng chứng giao hàng, không tạo bản đo mới | `KIEN-001` đã giao, `KIEN-002` chưa giao; đơn và vận đơn chưa giao đủ. COD để chưa xác nhận thu/đối soát cho đến khi có khoản phải thu được duyệt và bằng chứng thu tương ứng |

Mỗi dòng quyết định phải truy được mã kiện, phiên bản đóng gói, sự kiện nguồn, thời điểm đo, thời điểm tiếp nhận, chủ thể xử lý, lý do và phiên bản quy tắc. Nếu T4 dùng lại định danh nhưng đổi nội dung, đó là xung đột bằng chứng: mở tác vụ xác minh, giữ lịch sử và không tự ghi đè bộ hiện hành. Đây không phải trường hợp gửi lại hợp lệ.

**Bốn lựa chọn thiết kế và lý do:**

1. **Chốt ở cấp kiện và phiên bản đóng gói:** hai kiện có thể đi các chuyến khác nhau; một cờ chốt ở cấp đơn sẽ che mất kiện chưa đủ dữ liệu. Phiên bản giúp tránh dùng lại số đo trước thay bao bì.
2. **Tách bằng chứng khỏi giá trị dẫn xuất:** `8,70 kg` và `14 kg` cùng tồn tại để giải thích phép tính; khi chính sách tính cước đổi, không sửa bằng chứng đo thành kết quả của chính sách mới.
3. **Tách thời điểm nghiệp vụ khỏi thứ tự nhận:** T4 không thắng T3 chỉ vì đến sau. Bộ chốt hiện hành được xác định bằng quan hệ phiên bản và quyết định có thẩm quyền, không bằng thứ tự bản tin.
4. **Tách chốt đo khỏi giao hàng và tiền:** nhật ký quét xác nhận tác nghiệp, bằng chứng giao hàng xác nhận lần giao và bảng kê COD hỗ trợ đối soát khoản thu. Không nguồn nào tự thay cho hai nguồn còn lại.

Các trường hợp A–H dưới đây là tiêu chí nghiệm thu cho sản phẩm mẫu, bao gồm nhánh trùng lặp, cập nhật sai thứ tự, ngoại tuyến và giao một phần. Khi dùng tại doanh nghiệp, phải gắn từng tiêu chí với quy tắc đã được chủ sở hữu vận hành phê duyệt.

## 9. Tiêu chí nghiệm thu theo các quyết định nghiệp vụ

Các tiêu chí dưới đây là mẫu cho kho có yêu cầu đủ cân và kích thước trước khi chốt. Mỗi tiêu chí cần thực hiện với dữ liệu và phân quyền đã thống nhất của doanh nghiệp.

### Trường hợp A: Chốt đúng một bộ dữ liệu

**Cho trước:** một kiện có phiên bản đóng gói hiện hành, một phiên đo hợp lệ và đủ bằng chứng được chấp nhận.

**Khi:** yêu cầu chốt được thực hiện.

**Thì:** hệ thống tạo một bộ chốt có phiên bản; lưu liên kết tới các bản ghi nguồn, quy tắc, thời điểm và chủ thể quyết định; cung cấp dữ liệu cho đúng kiện. Trạng thái đơn hàng, bàn giao và lần giao không tự động chuyển thành hoàn tất.

### Trường hợp B: Không ghép nhầm hai kiện

**Cho trước:** bản cân của `KIEN-A` và bản kích thước của `KIEN-B` xuất hiện gần nhau tại cùng trạm.

**Khi:** hệ thống kiểm tra bộ dữ liệu.

**Thì:** không chốt bộ ghép; có lý do cụ thể và tác vụ xử lý phù hợp. Không dùng độ gần về thời gian để bỏ qua mã kiện và phiên đo.

### Trường hợp C: Quét trùng và gửi lại

**Cho trước:** một sự kiện đã được chấp nhận.

**Khi:** nhân viên quét lặp trong cùng phiên hoặc trạm gửi lại cùng sự kiện với cùng nội dung.

**Thì:** không tạo thêm bộ chốt, không tạo thêm nghĩa vụ thu và không phát hành một hiệu lực bàn giao mới. Lịch sử có thể ghi nhận thao tác lặp nhưng kết quả nghiệp vụ không đổi.

### Trường hợp D: Cập nhật sai thứ tự

**Cho trước:** kiện đã có bộ chốt phiên bản đóng gói 2.

**Khi:** bản tin đo của phiên bản 1 đến sau.

**Thì:** bộ hiện hành vẫn thuộc phiên bản 2; bản tin cũ được lưu hoặc xử lý theo chính sách dữ liệu muộn có lý do; thông tin cho downstream không bị hạ về phiên bản cũ.

### Trường hợp E: Mất kết nối và đồng bộ lại

**Cho trước:** trạm lưu được dữ liệu ngoại tuyến theo quy trình cho phép nhưng chưa có xác nhận trung tâm.

**Khi:** nhân viên xem kết quả và sau đó kết nối được khôi phục.

**Thì:** trước đồng bộ, màn hình phản ánh rõ trạng thái tạm; sau đồng bộ, hệ thống chỉ chốt khi kiểm tra còn hiệu lực và đủ điều kiện. Gửi lại không nhân đôi dữ liệu; xung đột không bị âm thầm giải quyết bằng lần gửi sau cùng.

### Trường hợp F: Đổi bao bì sau chốt

**Cho trước:** một bộ dữ liệu đã chốt đang được dùng cho phân tuyến hoặc tính cước.

**Khi:** mở lại để thay bao bì theo quyền và lý do hợp lệ.

**Thì:** hệ thống giữ lịch sử, đánh dấu bộ cũ không còn dùng cho cấu hình mới, yêu cầu thu nhận phù hợp và xác định các dữ liệu downstream cần cập nhật. Không tiếp tục sử dụng nhãn hoặc bảng kê cũ nếu thông tin liên quan đã hết hiệu lực theo chính sách.

### Trường hợp G: Nhập thay thế có kiểm soát

**Cho trước:** phép đo tự động không tạo được kết quả được chấp nhận.

**Khi:** một người không có quyền cố nhập số thay thế.

**Thì:** hệ thống từ chối hành động đó. Luồng thay thế hợp lệ phải giữ phương thức đo, lý do, người thực hiện, phê duyệt và bằng chứng cần thiết; không mô tả như dữ liệu tự động ban đầu.

### Trường hợp H: Giao một phần và lệch COD

**Cho trước:** vận đơn có hai kiện, chỉ một kiện được bàn giao và giao thành công ở lần giao hiện tại.

**Khi:** ghi nhận bằng chứng giao hàng và khoản thu thực tế khác khoản phải thu được phê duyệt cho lần giao đó.

**Thì:** hệ thống không đánh dấu cả hai kiện đã giao, không tự phân bổ COD theo khối lượng và không sửa số đo để khớp tiền. Ghi nhận chênh lệch, liên kết bằng chứng giao hàng với bảng kê COD và chuyển đúng người có trách nhiệm đối soát.

## 10. Câu hỏi cần chốt với các bên vận hành

BA nên đi theo một kiện thực tế từ đóng gói đến bàn giao và hỏi theo quyết định, thay vì chỉ hỏi thiết bị có cổng kết nối nào.

**Với kho và người phụ trách trạm**

- Dấu hiệu nào chứng minh hàng và bao bì đã hoàn chỉnh tại lúc đo?
- Làm sao biết số cân và kích thước đang thuộc cùng một kiện khi hàng đi liên tục?
- Kiện nào không phù hợp luồng tự động? Ai được chuyển sang quy trình khác?
- Khi giữ kiện, hàng nằm ở đâu và ai nhận tác vụ xử lý?

**Với vận chuyển và điều phối**

- Trường nào quyết định được đi tuyến, trường nào chỉ để tham khảo?
- Một kích thước vượt giới hạn làm đổi tuyến, từ chối tiếp nhận hay chờ phê duyệt?
- Khi một phần kiện trong vận đơn chưa chốt, phần còn lại có được bàn giao không?
- Bên nhận xác nhận số đo hay chỉ xác nhận số kiện và tình trạng bao bì?

**Với tính cước và đối soát**

- Quy tắc nào áp dụng cho từng dịch vụ, từ ngày nào, ở cấp kiện hay cấp vận đơn?
- Làm tròn tại bước nào? Số đo thay đổi sau bàn giao ảnh hưởng hồ sơ nào?
- Ai được duyệt điều chỉnh và khách hàng được giải thích bằng bằng chứng nào?
- Khi giao một phần, khoản COD được xác định và đối chiếu bằng chính sách nào?

**Với đơn vị quản lý thiết bị và hệ thống**

- Hệ thống nhận biết được những trạng thái kết quả nào; khi nào không được sử dụng?
- Định danh nào giúp nhận biết gửi lại mà không nhầm với một lần đo mới?
- Có đủ dữ liệu phân biệt thời điểm đo, thời điểm nhận và phiên bản đóng gói không?
- Ai chịu trách nhiệm khi dữ liệu thiết bị và hồ sơ kiện không liên kết được?

Không biến các câu hỏi này thành hướng dẫn tự chỉnh thiết bị. Phạm vi BA là làm rõ điều kiện sử dụng kết quả, trách nhiệm, ngoại lệ và bằng chứng; việc kiểm tra thiết bị thuộc người có thẩm quyền theo quy trình của cơ sở.

## 11. Theo dõi hiệu quả sau triển khai

Một trạm xử lý nhanh nhưng tạo nhiều bộ ghép sai không phải là cải tiến. Nên theo dõi đồng thời tốc độ và độ tin cậy:

| Chỉ số | Cách hiểu cần thống nhất | Dùng để làm gì |
|---|---|---|
| Tỷ lệ chốt ngay lần đầu | Số kiện chốt được từ phiên đầu / số kiện đủ điều kiện đi luồng đo này | Nhận biết vấn đề thao tác, bao bì hoặc quy tắc |
| Thời gian từ nhận diện đến chốt | Đo theo từng kiện, tách thời gian chờ xác minh | Thấy rõ nút nghẽn thay vì chỉ đo tốc độ thiết bị |
| Tỷ lệ phải đo lại | Phân biệt đo lại do lỗi với đo mới sau đổi bao bì | Không quy mọi lần đo bổ sung thành lỗi |
| Số xung đột ghép dữ liệu | Bản cân và kích thước không ghép được theo quy tắc | Phát hiện rủi ro nhầm kiện |
| Dữ liệu chưa đồng bộ | Số bản chờ và tuổi bản chờ | Kiểm soát tồn đọng khi mạng không ổn định |
| Điều chỉnh sau bàn giao | Số bộ chốt bị thay thế sau khi đã dùng, kèm lý do | Tìm tác động đến cước, tuyến và đối soát |

Khi so sánh các trạm, cần tách nhóm kiện, mức tự động hóa và quy trình ngoại lệ. Một trạm xử lý nhiều kiện hình dạng khó không nên bị đánh giá kém chỉ bằng tỷ lệ chốt tự động. Cũng không đặt mục tiêu làm giảm số ca xác minh bằng cách vô hiệu hóa cảnh báo.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Quét mã vận đơn nhiều kiện rồi gắn số cân vào toàn bộ vận đơn | Nhầm hồ sơ vận chuyển với đối tượng vật lý; nhiều kiện nhận cùng một số đo và không thể truy nguồn | Sai: cân một kiện rồi đánh dấu đủ đơn. Đúng: yêu cầu xác định mã kiện, phiên đóng gói và phiên đo; tổng hợp cấp vận đơn theo quy tắc riêng |
| Ghép số cân với kích thước bằng bản tin gần nhất | Không có liên kết phiên đo; số cân kiện trước có thể đi cùng kích thước kiện sau | Chỉ ghép khi cùng mã kiện, phiên đóng gói, phiên đo và nguồn được phép; không đủ liên kết thì giữ chờ xác minh thay vì đoán theo thời gian |
| Lưu `14 kg` tính cước vào trường khối lượng thực tế `8,70 kg` | Trộn số đo với kết quả tính toán; mất bằng chứng để giải thích điều chỉnh cước | Giữ riêng số đo gốc, giá trị chuẩn hóa, khối lượng quy đổi và tính cước, kèm phiên bản công thức và cách làm tròn |
| Cho bản tin đến sau ghi đè bất kể phiên bản đóng gói | Chọn thứ tự nhận thay vì hiệu lực nghiệp vụ; dữ liệu cũ có thể phục hồi sau đổi bao bì | So phiên bản đóng gói, định danh sự kiện và quyết định hiện hành trước khi áp dụng; dữ liệu cũ chỉ vào lịch sử, cùng định danh khác nội dung phải xác minh |
| Hiển thị đã chốt khi mới lưu tại trạm mất mạng | Gộp lưu cục bộ với xác nhận trung tâm; bên sau có thể xuất kiện khi chưa thấy bộ dữ liệu hợp lệ | Hiển thị riêng đã lưu tại trạm, chờ gửi, đã tiếp nhận và đã chốt; chỉ cho tiếp tục theo quyền ngoại tuyến đã duyệt, gửi lại cùng định danh |
| Tăng COD theo chênh lệch khối lượng tính cước hoặc báo giao đủ khi mới giao một kiện | Nhầm dữ liệu đo với nghĩa vụ thu hộ và hoàn thành đơn; dễ thu sai và đóng hồ sơ sớm | Đối chiếu danh sách kiện, bằng chứng từng lần giao, khoản COD được duyệt và bảng kê thu thực tế; tách cước, COD và chênh lệch cần xử lý |
| Bỏ cờ lỗi thiết bị hoặc điền kích thước ước lượng để kiện qua trạm | Chạy theo tốc độ xử lý; số không đủ điều kiện bị biến thành bằng chứng hợp lệ | Giữ nguyên trạng thái kết quả, giữ kiện hoặc chuyển quy trình đo thay thế được cho phép, có người chịu trách nhiệm; không can thiệp hay bỏ qua kiểm soát thiết bị |

## Bài thực hành

Bốn bài dưới đây độc lập với nhau và độc lập với tình huống mục 8. Mọi mã, số liệu và chính sách là giả định học tập. Chỉ áp dụng công thức tại mục 6 khi đề bài chỉ rõ; không coi đây là quy định chung của nhà vận chuyển.

### Bài 1. Chuẩn hóa và chọn dữ liệu sử dụng

**Đầu vào:** `KIEN-A`, phiên bản đóng gói 1, phiên đo `DO-A1` đã liên kết đúng nguồn được phép. Bản cân báo `8400 g`; bộ kích thước báo `600 × 400 × 300 mm`. Kết quả đáp ứng điều kiện sử dụng, đủ bằng chứng và không có chênh lệch cần xác minh. Dịch vụ áp dụng công thức và làm tròn ở mục 6.

**Yêu cầu đầu ra:** lập một dòng dữ liệu chuẩn hóa theo kg và cm; tính thể tích, khối lượng quy đổi, tính cước; chỉ ra các giá trị gốc cần giữ và quyết định có thể chốt hay chưa. Nêu một điều không được suy ra về giao hàng hoặc COD từ quyết định này.

### Bài 2. Phân loại gửi lại, dữ liệu cũ và xung đột

**Đầu vào:** `KIEN-B` đang ở phiên bản đóng gói 2, có bộ chốt `CHOT-B2` dùng sự kiện nguồn `EV-B2`, thực tế `5,10 kg`, kích thước `40 × 30 × 20 cm`. Hệ thống lần lượt nhận ba bản tin:

| Bản tin | Định danh và nội dung |
|---|---|
| M1 | `EV-B2`, phiên bản 2, đúng toàn bộ nội dung nguồn đã dùng cho `CHOT-B2` |
| M2 | `EV-B1`, phiên bản 1, `4,90 kg`, `38 × 30 × 20 cm`; chưa từng tiếp nhận |
| M3 | `EV-B2`, phiên bản 2 nhưng khối lượng đổi thành `5,30 kg`, các trường khác giữ nguyên |

**Yêu cầu đầu ra:** lập bảng quyết định cho từng bản tin: phân loại, tác động đến bộ hiện hành, bằng chứng phải lưu và việc có cần người xác minh không. Không suy rằng giờ nhận mới hơn là bằng chứng được thay bộ chốt.

### Bài 3. Ngoại tuyến trong khi kiện được đóng gói lại

**Đầu vào:** trạm `TRAM-C1` được phép lưu bằng chứng ngoại tuyến nhưng không được tự xác nhận chốt trung tâm hay cho kiện rời luồng chỉ vì đã lưu. Tại mốc C1, trạm lưu `EV-C1` cho `KIEN-C`, phiên bản 1, `6 kg`, `50 × 30 × 20 cm`, chưa gửi. Tại C2, kiện được chuyển theo quy trình bàn giao dự phòng được duyệt sang `TRAM-C2`, thay bao bì thành phiên bản 2 và trung tâm chốt `CHOT-C2`: `6,20 kg`, `52 × 32 × 22 cm`. Tại C3, `TRAM-C1` kết nối lại và gửi `EV-C1` hai lần với cùng nội dung.

**Yêu cầu đầu ra:** mô tả trạng thái được hiển thị ở C1, kết quả xử lý hai lần gửi ở C3, dữ liệu nào còn hiện hành và tác vụ cần giao cho người phụ trách trạm. Nêu bằng chứng bàn giao nào phải liên kết để giải thích việc kiện chuyển trạm khi dữ liệu chưa gửi.

### Bài 4. Thiết kế bộ quy tắc cho giao một phần có lệch COD

**Đầu vào:** `DH-D`, vận đơn `VD-D`, gồm `KIEN-D1` và `KIEN-D2`. Chính sách giao một phần đã duyệt phân bổ COD cố định `400.000 đồng` cho D1 và `200.000 đồng` cho D2, không tự đổi theo khối lượng. D1 có bộ chốt phiên bản 1: `3,20 kg`, `30 × 20 × 20 cm`. Trước bàn giao, D1 thay bao bì theo quyền hợp lệ, sang phiên bản 2, đủ bằng chứng `3,40 kg`, `35 × 22 × 20 cm`; áp dụng công thức mục 6. D2 chưa lên chuyến. Bảng kê đã xác nhận bàn giao chỉ có D1. Lần giao `LAN-D1` có bằng chứng giao thành công D1; bảng kê COD ghi thực thu `390.000 đồng`, chưa có phê duyệt miễn/giảm hay chứng từ thu khác. Nhật ký quét xuất D1 bị gửi lại với cùng định danh và nội dung.

**Yêu cầu đầu ra:** lập ít nhất năm quy tắc quyết định bao phủ mở lại số đo, chốt mới, quét lặp, giao một phần và lệch COD. Tính khối lượng tính cước mới, chênh lệch COD của lần giao và trạng thái từng kiện; viết ba tiêu chí Cho trước–Khi–Thì đủ để kiểm thử các ranh giới giữa đo, giao và thu tiền.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

### Bài 1

- Dữ liệu chuẩn hóa: `KIEN-A`, phiên bản 1, `DO-A1`, `8,40 kg`, `60 × 40 × 30 cm`. Chia g cho 1.000 và mm cho 10 để về các đơn vị tương ứng, không so số thuần khác đơn vị.
- Thể tích `60 × 40 × 30 = 72.000 cm³`; quy đổi `72.000 / 6.000 = 12 kg`; tính cước `max(8,40; 12)` làm tròn lên bậc `0,5 kg` vẫn là `12 kg`.
- Giữ bản cân `8400 g`, kích thước `600 × 400 × 300 mm`, định danh nguồn, trạng thái kết quả và phiên đo. Giá trị dẫn xuất `12 kg` không được ghi thay khối lượng đo.
- Có thể chốt vì đề đã cho đủ điều kiện, nhưng phải tạo bộ chốt có phiên bản và dấu vết. Không suy đã giao hay thu COD: hai quyết định này cần bằng chứng khác.

### Bài 2

| Bản tin | Phân loại và quyết định | Lưu gì, ai xử lý? |
|---|---|---|
| M1 | Gửi lại hợp lệ; trả kết quả đã có, không thêm bộ chốt hoặc hiệu lực tính cước | Ghi nhận lần tiếp nhận lặp nếu cần; không cần duyệt lại chỉ vì gửi lại |
| M2 | Bằng chứng đến muộn của phiên bản cũ; không thay `CHOT-B2` | Lưu nguồn, phiên bản 1, thời điểm và lý do không áp dụng; không cần mở lại nếu không có vấn đề khác theo chính sách |
| M3 | Xung đột định danh; không coi là một phép đo mới hợp lệ và không tự thay `5,10` bằng `5,30` | Giữ cả nội dung cũ và nội dung mâu thuẫn, giao người có quyền xác minh nguồn; đánh dấu vấn đề chất lượng, hạn chế sử dụng tiếp theo chính sách chờ xác minh |

Chưa có quyết định thay thế thì `CHOT-B2` vẫn là bộ chốt hiện hành về phiên bản; không xóa dấu vết của nó. Việc có bộ hiện hành không đồng nghĩa được bỏ qua cảnh báo xung đột để tiếp tục xuất kiện.

### Bài 3

- C1 hiển thị đã lưu tại trạm/chưa gửi, chưa chốt trung tâm. Không cho xuất kiện chỉ bằng trạng thái cục bộ vì quyền ngoại tuyến đã nêu không bao gồm việc đó.
- Lần nhận đầu ở C3 lưu `EV-C1` làm bằng chứng lịch sử phiên bản 1 và ghi lý do không áp dụng; lần nhận tiếp theo nhận diện gửi lại, không tạo phép đo hay quyết định mới.
- `CHOT-C2` vẫn hiện hành: `6,20 kg`, `52 × 32 × 22 cm`, phiên bản 2. Thời điểm gửi của C1 đến sau không khôi phục cấu hình cũ.
- Người phụ trách C1 xác nhận hàng chờ gửi đã có kết quả tiếp nhận, xử lý hết tác vụ đồng bộ và liên kết việc chuyển quyền giữ kiện. Cần hồ sơ bàn giao dự phòng có danh sách đúng `KIEN-C`, bên giao/nhận, mốc bàn giao và tham chiếu mở phiên bản 2; không bịa một lần chốt trung tâm ở C1 để lấp lịch sử.

### Bài 4

Thể tích mới `35 × 22 × 20 = 15.400 cm³`; quy đổi `15.400 / 6.000 = 77/30 kg`, nhỏ hơn `3,40 kg`. Chọn thực tế `3,40 kg`, làm tròn lên bậc `0,5 kg` được **`3,50 kg`** tính cước. Giữ nguyên `3,40 kg` ở trường số đo; phân số trên giữ giá trị chính xác, không phải bước làm tròn trung gian.

| Quy tắc | Điều kiện | Kết quả bắt buộc |
|---|---|---|
| D-R1 | Mở lại D1 để đổi bao bì đúng quyền | Tạo phiên bản 2, giữ lịch sử bản 1 nhưng không dùng nó cho cấu hình mới |
| D-R2 | Phiên bản 2 đủ bằng chứng cân, đo và được chấp nhận | Chốt mới `3,40 kg`, `35 × 22 × 20 cm`, tính cước `3,50 kg`; phát hành phiên bản cập nhật |
| D-R3 | Quét xuất gửi lại cùng định danh và nội dung | Không thêm dòng bàn giao, không nhân đôi lần giao hoặc khoản thu |
| D-R4 | Bảng kê xác nhận và bằng chứng giao chỉ có D1 | D1 đã bàn giao và đã giao theo `LAN-D1`; D2 chưa lên chuyến, chưa giao; đơn và vận đơn chưa giao đủ |
| D-R5 | Phải thu D1 `400.000`, thực thu `390.000`, chưa có phê duyệt điều chỉnh | Lệch `390.000 − 400.000 = −10.000 đồng`; mở đối soát, không ghi thu đủ và không đổi số đo để khớp tiền |

COD của D2 `200.000 đồng` chưa đến lần giao này, không gộp thành chênh lệch của `LAN-D1`. Việc hoàn tất giao vật lý D1 không tự giải quyết chênh lệch tài chính.

Ba tiêu chí nghiệm thu mẫu:

1. **Cho trước** D1 đã đổi bao bì hợp lệ và đủ số đo phiên bản 2, **khi** chốt mới, **thì** bộ mới liên kết đúng bằng chứng, khối lượng tính cước là `3,50 kg`, COD D1 vẫn `400.000 đồng` và chưa phát sinh kết quả giao chỉ vì chốt đo.
2. **Cho trước** bảng kê đã xác nhận chỉ có D1, **khi** nhận quét xuất lặp cùng định danh rồi ghi bằng chứng giao D1, **thì** chỉ có một hiệu lực bàn giao, D1 đã giao nhưng D2 vẫn chưa giao và không báo giao đủ vận đơn.
3. **Cho trước** lần giao D1 có khoản phải thu `400.000 đồng`, **khi** đối chiếu bảng kê thực thu `390.000 đồng`, **thì** ghi thiếu `10.000 đồng`, liên kết bảng kê với bằng chứng `LAN-D1` và giao người đối soát; không sửa cước hoặc COD được duyệt để che chênh lệch.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng quét một mã kiện hai lần không đủ để kết luận đã có hai lần đo độc lập?
2. Vì sao một kiện vượt giới hạn một cạnh của tuyến vẫn có thể có bộ số đo hợp lệ?
3. Có thể thay việc quản lý phiên bản đóng gói bằng cách chọn bản tin có thời điểm nhận mới nhất không? Vì sao?
4. Hai số `8,70 kg` và `14 kg` có thể cùng đúng cho một kiện trong trường hợp nào, và phải lưu thế nào?
5. Khi thiết bị đo kích thước không trả kết quả được chấp nhận, vì sao không nên nhập ba số ước lượng để thông luồng?
6. Bằng chứng giao thành công một kiện có đủ để đóng cả vận đơn và xác nhận đã thu đủ COD không? Cần đối chiếu thêm gì?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. Quét mã là thao tác nhận diện, có thể bị lặp trong cùng phiên. Cần phiên đo và định danh bản ghi nguồn để phân biệt gửi lại, quét lặp và một phép đo mới thực sự; không đếm số lần quét thành số bộ chốt.
2. Tính hợp lệ của kết quả đo và điều kiện đi tuyến là hai quyết định. Giữ số đo đúng để điều phối xử lý tuyến hoặc tiếp nhận theo chính sách; đo lại chỉ nhằm tìm con số nhỏ hơn sẽ làm mất tính tin cậy của hồ sơ.
3. Không. Bản tin đến muộn có thể thuộc bao bì cũ; chỉ quan hệ phiên bản và quyết định được phép mới xác định bộ áp dụng. Thời điểm đo và tiếp nhận phục vụ giải thích lịch sử, không thay quyền chốt hoặc hiệu lực cấu hình.
4. `8,70 kg` là khối lượng thực tế, `14 kg` là khối lượng tính cước sau so với quy đổi và làm tròn theo giả định mục 6. Lưu ở các trường riêng, kèm bằng chứng nguồn và phiên bản quy tắc để tái hiện được phép tính.
5. Số ước lượng không phải kết quả được chấp nhận của luồng đã duyệt, có thể gây sai tuyến và sai đầu vào tính cước. Giữ kiện hoặc chuyển quy trình thay thế được phép, có phân quyền, lý do và nguồn; không bỏ cảnh báo hay can thiệp thiết bị.
6. Không. Cần đối chiếu danh sách toàn bộ kiện với kết quả từng lần giao; khoản phải thu đã duyệt với bằng chứng thu và bảng kê COD. Một kiện đã giao không chứng minh kiện còn lại đã giao, và bằng chứng giao hàng không tự chứng minh đã thu đủ tiền.

</details>

## Checklist nghiệm thu

- [ ] Mỗi bộ đo gắn được đúng một mã kiện, phiên bản đóng gói và phiên đo; thử ghép cân và kích thước khác kiện phải bị chặn.
- [ ] Các đơn vị được hỗ trợ và phép đổi được đặc tả; giá trị thiếu, không dương hoặc ngoài điều kiện sử dụng không bị tự thay bằng số không.
- [ ] Số đo gốc, giá trị chuẩn hóa và giá trị dẫn xuất được giữ riêng; từ bộ chốt có thể truy lại nguồn và công thức đã dùng.
- [ ] Công thức cấp kiện/cấp vận đơn và bước làm tròn có phiên bản; kiểm thử được trường hợp bằng đúng một bậc làm tròn và trường hợp phải lên bậc tiếp theo.
- [ ] Mỗi kiện, phiên bản đóng gói và mục đích chỉ có một bộ hiện hành; thử hai phiên cùng xin chốt phải có kết quả không mâu thuẫn.
- [ ] Thay bao bì làm bộ cũ không còn áp dụng cho cấu hình mới, giữ lịch sử và tạo tác vụ cập nhật dữ liệu bên sau đã sử dụng.
- [ ] Cùng sự kiện, cùng nội dung gửi hai lần không tạo thêm bộ chốt, hiệu lực bàn giao hoặc nghĩa vụ thu; cùng định danh khác nội dung chuyển xác minh.
- [ ] Bản tin phiên bản cũ đến muộn không ghi đè bộ hiện hành; có thời điểm đo, thời điểm nhận và lý do không áp dụng.
- [ ] Thử mất mạng cho thấy rõ dữ liệu cục bộ chưa chốt trung tâm; khi nối lại phải kiểm tra hiệu lực và xử lý hàng chờ theo người phụ trách.
- [ ] Người không có quyền không thể nhập hoặc duyệt số thay thế; luồng thay thế được phép giữ lý do, bằng chứng và không che trạng thái lỗi ban đầu.
- [ ] Một kiện đã chốt hoặc đã giao không tự làm cả đơn/vận đơn giao đủ; đối chiếu được nhật ký quét, bảng kê kiện và bằng chứng từng lần giao.
- [ ] Khi COD thực thu lệch khoản phải thu, hệ thống tách cước với thu hộ, ghi chênh lệch và người đối soát; quyền xem bằng chứng chỉ cấp đúng vai trò cần dùng.

## 12. Điểm cần nhớ

Cân và thiết bị đo kích thước tạo bằng chứng về kiện; quy trình nghiệp vụ quyết định bằng chứng nào được dùng. Một thiết kế tốt giữ đúng mã kiện, phiên bản đóng gói, đơn vị, nguồn đo và lịch sử quyết định; xử lý rõ dữ liệu lặp, đến muộn hoặc ngoại tuyến. Dữ liệu đã chốt phải có thể giải thích và thay thế có kiểm soát, nhưng không được đánh đồng với đã bàn giao, đã giao đủ hay đã thu đủ COD.

## Tài liệu tham khảo

Các nguồn dưới đây hỗ trợ tra cứu loại thiết bị và mô hình bằng chứng. Quy tắc chốt, ngưỡng vận hành và công thức của ví dụ là thiết kế giả định của bài, không phải kết luận pháp lý, xác nhận phù hợp đo lường hay hướng dẫn tự kiểm tra/chỉnh thiết bị.

1. [OIML R 76 — Non-automatic weighing instruments](https://www.oiml.org/en/publications/recommendations/76?num%3Aint=76&set_language=en). Tra tên và phạm vi nhóm cân không tự động để đặt đúng câu hỏi với người quản lý thiết bị; không mặc định tài liệu này áp dụng cho mọi trạm cân tự động.
2. [OIML R 129 — Multi-dimensional measuring instruments](https://www.oiml.org/en/publications/recommendations/129/). Tra phạm vi thiết bị đo nhiều chiều phục vụ dữ liệu kích thước/thể tích của vật thể; dùng để phân biệt kết quả đo với quyết định nghiệp vụ sử dụng kết quả.
3. [GS1 — EPCIS and CBV Linked Data Model](https://ref.gs1.org/epcis/). Tra mô hình thông tin sự kiện về đối tượng, nơi chốn, thời gian và bối cảnh trong chuỗi cung ứng để tham khảo thiết kế truy vết bản đo; không coi JSON minh họa trong bài là một thông điệp EPCIS đầy đủ.
