# Theo dõi số lượng yêu cầu, đã cấp và còn chưa cấp theo dòng đơn

> **Trọng tâm bài học:** Tái dựng số yêu cầu, số ròng và chênh lệch của từng dòng từ phiên bản nguồn và bằng chứng trong một ảnh chụp lịch sử. **Nguyên tắc cốt lõi:** Chỉ công bố số đã đối chiếu khi khóa dòng, cơ sở đếm và phạm vi chốt nhất quán; giữ riêng trạng thái hành chính và chất lượng dữ liệu để không biến chênh lệch báo cáo thành quyền thực hiện công việc.

> **Phạm vi bài học:** Phân tích báo cáo nghiệp vụ của chương Cấp phát thuốc bằng **ảnh chụp sổ đã khóa trong quá khứ**. Mọi mã, con số và đơn vị dưới đây đều giả lập. “Đã cấp” chỉ là nhãn báo cáo cho số đếm ròng đã ghi nhận từ các bút toán lịch sử có tham chiếu; bài không chứng minh việc giao nhận thực tế. Đơn vị sổ `U` hoàn toàn trừu tượng, không tương ứng với bất kỳ thuốc, dạng đóng gói, liều, tần suất hay đơn vị lâm sàng nào. Chênh lệch tính được không phải chỉ dẫn cấp thêm, thu hồi, thay thế hay quyết định chuyên môn.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Xác định đúng khóa dòng đơn và phiên bản yêu cầu dùng cho một ảnh chụp báo cáo lịch sử.
- Giải thích sự khác nhau giữa số yêu cầu trên phiên bản được chọn, số ròng có bằng chứng ghi sổ và phần chênh chưa được giải thích trên sổ.
- Tái dựng số đếm từ những sự kiện đã hạch toán, không đếm lại thông điệp truyền trùng.
- Phát hiện dòng vượt số yêu cầu, sai đơn vị sổ, thiếu nguồn hoặc thiếu phiên bản thay vì che lỗi bằng một số bằng không.
- Tách số đếm dòng đơn khỏi tồn kho, thu tiền, quyền lợi bảo hiểm và trạng thái hồ sơ người bệnh.

## 1. Bối cảnh và câu hỏi nghiệp vụ

Bài tập trung vào nghiệp vụ y tế trong `BUSINESS_DOMAIN_HEALTHCARE`, không giảng lại kỹ thuật BA cơ bản. Câu hỏi trung tâm là: **“Tại mốc lịch sử đang xem, số liệu của từng dòng được giải thích bởi phiên bản yêu cầu và bằng chứng sổ nào?”** Không phải: “Cần cấp gì hoặc cấp bao nhiêu cho người bệnh?”.

Một con số tổng theo đầu đơn thường không đủ để trả lời. Một dòng có thể đã có đủ bằng chứng sổ, dòng khác còn chênh lệch, còn dòng thứ ba đã kết thúc hành chính nhưng vẫn giữ nguyên khoảng chênh trong lịch sử. Nếu chỉ dùng nhãn “xong/chưa xong” ở đầu đơn, báo cáo sẽ làm mất những khác biệt này.

## 2. Phân biệt các đối tượng liên quan

| Đối tượng | Vai trò trong bài | Không được suy ra từ đối tượng này |
|---|---|---|
| Hồ sơ người bệnh | Đầu mối định danh và phân quyền truy cập | Không phải một lần đến cơ sở hoặc một dòng đơn |
| Lịch hẹn | Một dự kiến về thời gian trong hệ thống lịch | Không chứng minh đã có lượt khám hay bút toán cấp phát |
| Lượt khám | Ngữ cảnh hành chính của lần tiếp nhận | Không đồng nghĩa mọi dòng đơn đã có đủ bằng chứng ghi sổ |
| Chỉ định/đơn | Tài liệu nghiệp vụ có định danh và phiên bản | Không dùng trạng thái đầu đơn thay cho số đếm từng dòng |
| Dòng đơn | Đơn vị đối chiếu số đếm trong phạm vi bài | Không được nhận diện chỉ bằng tên hiển thị hoặc vị trí trên màn hình |
| Kết quả dịch vụ | Tài liệu có phiên bản và quyền truy cập riêng | Không phải sự kiện làm tăng hoặc giảm số đếm của dòng đơn |
| Bút toán lịch sử | Một bằng chứng nguồn đã có trước mốc báo cáo | Không tự chứng minh tồn kho, giao nhận vật lý hoặc tính đúng đắn chuyên môn |

Khóa đối chiếu phải dẫn được từ dòng về đúng đơn và lượt khám. Trường hợp hai lịch hẹn bị trùng không cho phép gộp những dòng trông giống nhau. Trường hợp hai hồ sơ được gộp sau phê duyệt phải giữ ánh xạ định danh nguồn, người phê duyệt và dấu vết thay đổi; không sửa khóa dòng cũ để xóa lịch sử.

Tương tự, một kết quả dịch vụ được điều chỉnh cần giữ phiên bản gốc và phiên bản thay thế. Việc đổi phiên bản kết quả **không tự sinh** bút toán cho số đếm dòng đơn. Mỗi miền dữ liệu phải có bằng chứng và trách nhiệm riêng.

## 3. Hợp đồng số liệu của ảnh chụp lịch sử

### 3.1. Chọn đúng hạt dữ liệu

Mỗi bản ghi báo cáo có hạt dữ liệu:

`cơ_sở + đơn_nguồn + dòng_nguồn + phiên_bản_yêu_cầu + ảnh_chụp`

Ví dụ giả lập: `CS-M / DON-M04 / D01 / R3 / SNAP-K01`.

Không dùng `mã người bệnh + nhãn danh mục` làm khóa: một người có thể có nhiều lượt, nhiều đơn và nhiều dòng cùng nhãn. Cũng không dùng số thứ tự “dòng 1” nếu nguồn có thể sắp xếp lại các dòng.

Nếu hệ thống nguồn tạo một định danh dòng mới khi sửa đơn, báo cáo cần quan hệ kế thừa minh bạch. Không nối hai dòng chỉ vì tên hiển thị giống nhau. Nếu chưa có bằng chứng về quan hệ đó, trình bày là “chưa xác định dòng kế thừa”.

### 3.2. Định nghĩa bốn số đếm

Tất cả phép tính dưới đây chỉ áp dụng cho **cùng một dòng, cùng cơ sở đơn vị sổ và cùng ảnh chụp lịch sử**:

| Ký hiệu | Nhãn báo cáo | Định nghĩa |
|---|---|---|
| `R` | Số lượng yêu cầu | Số đếm trên phiên bản yêu cầu hợp lệ đã được chọn cho ảnh chụp |
| `D` | Đã cấp, theo sổ | Tổng ròng các tác động số đếm lịch sử được chấp nhận của dòng |
| `U` | Còn chưa cấp, theo sổ | `max(R − D, 0)`, chỉ khi dữ liệu đầu vào đủ và hợp lệ |
| `O` | Vượt yêu cầu trên sổ | `max(D − R, 0)`, một chỉ báo bất nhất cần giải thích |

Ký hiệu cột `U` trong công thức là **chênh lệch**, còn hậu tố `U` sau một con số là **đơn vị sổ trừu tượng**. Khi trình bày cho người dùng, ưu tiên tên cột đầy đủ và hiển thị `count_basis_id` để tránh lẫn hai nghĩa; không quy đổi đơn vị này sang bất kỳ lượng lâm sàng nào.

Trong giao diện, nên ghi đầy đủ “theo sổ” hoặc cung cấp chú giải luôn truy cập được. Người xem không được hiểu `U` là số được phép thực hiện tiếp. Một dòng đã kết thúc hành chính có thể vẫn có `U > 0`; đó là lịch sử chưa khớp hoàn toàn, không phải nhu cầu đang chờ xử lý.

`D` được hình thành từ các tác động đã có trong dữ liệu nguồn, ví dụ `+a` hoặc `−b` đơn vị sổ. Đây là các bút toán **opaque**: bài chỉ sử dụng định danh, tham chiếu và ảnh hưởng đến số đếm, không diễn giải chúng thành thao tác thực tế. Một bút toán âm phải truy được đến bằng chứng hiệu chỉnh lịch sử tương ứng. Không tự tạo bút toán âm để làm báo cáo cân bằng.

### 3.3. Khi nào chưa được tính chênh lệch?

Không xuất `U = 0` khi gặp một trong các trường hợp sau:

- Không xác định được phiên bản yêu cầu dùng tại mốc báo cáo.
- Chưa có bản ghi yêu cầu, nhưng đã thấy sự kiện của dòng.
- Đơn vị sổ hoặc cơ sở đếm của các bản ghi không khớp.
- Dữ liệu nguồn còn thiếu đoạn hoặc nguồn đã báo ảnh chụp chưa đầy đủ.
- Bút toán hiệu chỉnh không có tham chiếu cần thiết, hoặc các thông điệp mang cùng khóa nguồn/sự kiện nhưng nội dung khác nhau.
- Số yêu cầu âm hoặc tổng ròng âm, trái với hợp đồng dữ liệu giả lập của bài.

Khi đó, `U` và `O` phải là “chưa xác định”, kèm mã lý do. Số không là một kết luận; dữ liệu chưa đủ không phải số không.

Nếu dữ liệu đầy đủ và `D > R`, vẫn trình bày số gốc cùng chỉ báo `O`. Không cắt `D` xuống bằng `R`. Công thức có `max` chỉ tạo hai cột chênh lệch để dễ đọc, không cho phép che phần vượt.

### 3.4. Phiên bản và hai mốc thời gian

Một ảnh chụp cần ghi rõ:

- **Mốc hiệu lực nghiệp vụ:** ranh giới quá khứ mà báo cáo mô tả.
- **Mốc chốt tiếp nhận:** giới hạn dữ liệu đã được hệ thống báo cáo biết khi dựng ảnh chụp.

Sự kiện có hiệu lực trước mốc nghiệp vụ nhưng được nhận sau mốc chốt không xuất hiện trong ảnh chụp ban đầu. Nếu tạo ảnh chụp tái lập sau đó, phải có mã mới và nêu lý do chênh. Không thay nội dung ảnh chụp đã khóa rồi vẫn giữ nguyên mã cũ.

Từ “phiên bản mới nhất” phải gắn với cả phạm vi thời gian và quy tắc nguồn. Phiên bản được biết ở hôm nay không đương nhiên là phiên bản đã được biết ở mốc lịch sử đang xét.

Để tra cứu cách tham chiếu một phiên bản và lịch sử thay đổi trong hệ thống y tế, xem các mục `vread` và `history` của [HL7 FHIR R4 — RESTful API](https://hl7.org/fhir/R4/http.html#history). Chuẩn này không tự bảo đảm ảnh chụp của bài là bất biến hoặc đầy đủ; đó là yêu cầu báo cáo minh họa cần xác minh riêng với nguồn.

## 4. Dữ liệu tối thiểu và nguồn trách nhiệm

| Nhóm dữ liệu | Trường gợi ý | Điều cần kiểm chứng |
|---|---|---|
| Ngữ cảnh | `facility_id`, `encounter_ref`, `order_id`, `line_id` | Không lẫn cơ sở, lượt hoặc dòng |
| Yêu cầu | `request_revision`, `request_count`, `count_basis_id` | Có phiên bản được nguồn xác nhận; số không âm |
| Bút toán | `source_system`, `event_id`, `source_sequence`, `line_ref`, `signed_count` | Có định danh bất biến; tác động thuộc đúng dòng |
| Liên kết lịch sử | `correction_of`, `supersedes_ref`, `source_evidence_ref` | Không xóa quan hệ thay thế, hiệu chỉnh |
| Phạm vi ảnh chụp | `snapshot_id`, `effective_cutoff`, `recorded_cutoff` | Có thể giải thích một bản ghi được tính hay không |
| Độ đầy đủ | `source_completeness`, `validation_flags` | Không suy “đủ” chỉ vì tổng đang khớp |
| Kiểm toán | người/tiến trình nhập, thời điểm ghi, lý do thay đổi | Truy được nguồn và trách nhiệm |

Các tên trường là một thiết kế minh họa, không phải định dạng chuẩn hay hợp đồng tích hợp thực tế. Không đưa tên thuốc, thông tin liều hoặc nội dung chuyên môn vào bộ dữ liệu bài tập.

Nguồn quản lý yêu cầu chịu trách nhiệm cho phiên bản `R`. Nguồn sổ chịu trách nhiệm cho bằng chứng tạo `D`. Bộ phận báo cáo chịu trách nhiệm cho phạm vi chốt, tính nhất quán khóa và cách trình bày. Bộ phận viện phí chịu trách nhiệm cho số tiền, người chi trả, khoản đã thu và hoàn tiền. Không nguồn nào được âm thầm sửa dữ liệu của nguồn khác chỉ để hai màn hình giống nhau.

## 5. Luồng dựng báo cáo, không phải luồng cấp phát

```mermaid
flowchart TD
    A[Ảnh chụp yêu cầu đã khóa] --> C[Kiểm tra khóa dòng và phiên bản]
    B[Bút toán lịch sử cùng phạm vi chốt] --> D[Kiểm tra định danh và nguồn bằng chứng]
    C --> E{Đủ dữ liệu và cùng cơ sở đếm?}
    D --> E
    E -->|Không| F[Báo chưa xác định và lý do]
    E -->|Có| G[Tổng hợp số ròng trên sổ]
    G --> H[Tính chênh lệch báo cáo và phần vượt]
    H --> I[Gắn trạng thái hành chính và cờ chất lượng]
    I --> J[Báo cáo lịch sử chỉ đọc có truy vết]
```

Đầu ra của sơ đồ là báo cáo chỉ đọc. Sơ đồ không tạo lệnh cấp, không cập nhật thiết bị, không thay đổi tồn kho, không mở hoặc đóng một hoạt động chuyên môn.

### 5.1. Không đếm thông điệp truyền trùng

Một `event_id` nguồn có thể được truyền nhiều lần. Khóa chống trùng tối thiểu cần bao gồm cả hệ thống nguồn; hai nguồn độc lập có thể dùng cùng chuỗi mã sự kiện.

- Cùng khóa sự kiện, cùng nội dung: giữ một tác động đối với số ròng; lưu được dấu vết truyền lại nếu hợp đồng yêu cầu.
- Cùng khóa sự kiện, nội dung khác: đánh cờ xung đột; không âm thầm lấy bản đến sau.
- Hai sự kiện khác mã nhưng có vẻ giống nhau: không tự loại chỉ vì giống số đếm. Cần bằng chứng trùng từ nguồn hoặc kết luận đối soát có lưu vết.

Đây là kiểm soát tổng hợp dữ liệu, không phải đánh giá tính hợp lệ của hoạt động cấp phát ngoài đời.

### 5.2. Hiệu chỉnh phải giữ lịch sử

Nếu dữ liệu nguồn đã có một hiệu chỉnh hợp lệ, báo cáo áp dụng ảnh hưởng của nó trong phạm vi ảnh chụp và vẫn cho người có quyền xem quan hệ với bản gốc. Không sửa trực tiếp con số của sự kiện gốc, không xóa sự kiện cũ rồi đưa vào một sự kiện không có liên hệ.

Một ảnh chụp có thể bao gồm bản gốc mà chưa bao gồm hiệu chỉnh được tiếp nhận muộn. Hai ảnh chụp vì vậy có thể khác nhau mà không phải do tính toán sai. Điều kiện là mỗi ảnh chụp giải thích được phạm vi chốt, dữ liệu nguồn và bằng chứng thay đổi.

Khía cạnh nguồn gốc và tác nhân làm thay đổi một phiên bản có thể tra cứu trong [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html). Liên kết nguồn gốc giúp giải thích số liệu, nhưng không thay cho xác nhận tính đầy đủ của sổ hay cho phép thực hiện một hoạt động chuyên môn.

### 5.3. Phân biệt độ đầy đủ số liệu và trạng thái hành chính

Không nên gói mọi điều kiện vào một trường trạng thái duy nhất. Báo cáo nên có ba trục:

1. **Mức khớp số đếm:** khớp, còn chênh, vượt, chưa xác định.
2. **Trạng thái hành chính lịch sử:** còn hiệu lực tại mốc chốt, đã kết thúc, hoặc trạng thái khác do nguồn định nghĩa.
3. **Chất lượng bằng chứng:** đầy đủ, thiếu, xung đột hoặc đang chờ xác minh nguồn.

“Khớp số đếm” không có nghĩa là không thể còn lỗi nguồn. “Đã kết thúc” không có nghĩa là phải sửa `R` bằng `D`. “Còn chênh” không có nghĩa là có việc được phép thực hiện tiếp.

## 6. Sản phẩm mẫu: đối chiếu một ảnh chụp đã khóa

### 6.1. Đề bài và giả định

Cơ sở giả lập `CS-M` cung cấp ảnh chụp lịch sử `SNAP-K01` của đơn `DON-M04`, thuộc lượt `LK-M04`. Không có dữ liệu người thật. Toàn bộ bản ghi được liệt kê dưới đây đã có trước các mốc chốt; nguồn xác nhận đầy đủ. Cả ba dòng dùng cùng cơ sở đếm trừu tượng `BASIS-U`.

Thông tin chốt giả lập để tái dựng đúng phạm vi sản phẩm mẫu:

| Thuộc tính ảnh chụp | Giá trị |
|---|---|
| Mốc hiệu lực nghiệp vụ | `2026-01-15T17:00:00+07:00` |
| Mốc chốt tiếp nhận | `2026-01-15T18:00:00+07:00` |
| Phạm vi lọc | `CS-M / DON-M04 / LK-M04`, giữ cả dòng đã kết thúc |
| Độ đầy đủ được nguồn xác nhận | Đủ các phiên bản yêu cầu và sự kiện thuộc phạm vi trên |
| Đầu ra | Báo cáo lịch sử chỉ đọc gồm ba dòng, số đếm, ba trục trạng thái và liên kết bằng chứng theo quyền |

| Dòng | Phiên bản yêu cầu được chọn | `R` | Trạng thái hành chính trong ảnh chụp |
|---|---|---:|---|
| `D01` | `R3` | 12 U | Còn hiệu lực tại mốc lịch sử |
| `D02` | `R1` | 8 U | Đã kết thúc |
| `D03` | `R2` | 6 U | Đã kết thúc hành chính khi chưa khớp số đếm |

Danh sách đầu vào sổ đã khóa:

| Nguồn | Sự kiện | Dòng | Tác động số đếm | Tham chiếu bằng chứng |
|---|---|---|---:|---|
| `SRC-M` | `EV-01` | `D01` | +5 U | `REF-01` |
| `SRC-M` | `EV-02` | `D01` | +4 U | `REF-02` |
| `SRC-M` | `EV-02` truyền lại | `D01` | +4 U | Cùng khóa và cùng nội dung `EV-02` |
| `SRC-M` | `EV-03` | `D01` | −2 U | Hiệu chỉnh lịch sử, liên kết `EV-02`, `REF-03` |
| `SRC-M` | `EV-04` | `D02` | +8 U | `REF-04` |
| `SRC-M` | `EV-05` | `D03` | +2 U | `REF-05` |

Các sự kiện chỉ là bằng chứng số đếm opaque. Không suy ra tên vật phẩm, hành động giao nhận hoặc lý do chuyên môn từ dấu cộng/trừ. Bản truyền lại của `EV-02` không phải một sự kiện nguồn mới.

Yêu cầu phân tích:

1. Tính bốn cột `R`, `D`, `U`, `O` cho từng dòng.
2. Nêu dòng nào có chênh lệch nhưng không được tự diễn giải thành công việc đang chờ.
3. Nêu bằng chứng cần xem để giải thích số ròng của `D01`.
4. Thiết kế cách hiển thị để người xem không hiểu nhầm số đếm thành số tiền hoặc quyết định cấp phát.

### 6.2. Kết quả đối chiếu

| Dòng | `R` | `D` theo sổ | `U` theo sổ | `O` | Diễn giải |
|---|---:|---:|---:|---:|---|
| `D01` | 12 U | 7 U | 5 U | 0 U | `5 + 4 − 2 = 7`; bản truyền lại không làm tăng số |
| `D02` | 8 U | 8 U | 0 U | 0 U | Khớp số đếm trong ảnh chụp; không tự chứng minh mọi miền dữ liệu đều hoàn tất |
| `D03` | 6 U | 2 U | 4 U | 0 U | Còn chênh lịch sử nhưng đã kết thúc hành chính |

`D03` là ví dụ quan trọng: không sửa yêu cầu từ 6 xuống 2 chỉ vì đã kết thúc, và không đưa khoảng chênh 4 vào danh sách “cần cấp tiếp”. Đầu ra đúng là giữ số, trạng thái và bằng chứng kết thúc theo đúng phạm vi báo cáo.

Để giải thích `D01`, người xem có quyền cần truy được phiên bản `R3`, `EV-01`, `EV-02`, `EV-03`, liên kết hiệu chỉnh và thông tin chốt của `SNAP-K01`. Tổng 7 không đủ nếu không thể giải thích vì sao bản truyền lại bị loại hoặc vì sao hiệu chỉnh được tính.

Một thống kê kỹ thuật trên cùng cơ sở `BASIS-U` có thể cho biết toàn bộ ảnh chụp có `R = 26`, `D = 17`, `U = 9`, `O = 0`. Không gắn tên “nhu cầu cần cấp” cho tổng 9: nó bao gồm cả khoảng chênh của dòng đã kết thúc. Không cộng các đơn vị sổ khác cơ sở đếm để tạo một tổng tương tự.

Bổ sung ba trục trạng thái cho đầu ra, không thay thế các số trong bảng trên:

| Dòng | Mức khớp số đếm | Trạng thái hành chính nguồn | Chất lượng bằng chứng |
|---|---|---|---|
| `D01` | Còn chênh | Còn hiệu lực tại mốc lịch sử | Đầy đủ trong `SNAP-K01` |
| `D02` | Khớp | Đã kết thúc | Đầy đủ trong `SNAP-K01` |
| `D03` | Còn chênh | Đã kết thúc hành chính | Đầy đủ trong `SNAP-K01` |

Người phân tích chỉ xem khóa đã giảm định danh và các cột được giao. Tham chiếu `REF-01` đến `REF-05` chỉ mở khi có quyền xem bằng chứng; quyền xem tổng hợp không tự cấp quyền xem chi tiết nguồn hoặc thông tin tài chính.

### 6.3. Tiêu chí chấp nhận báo cáo

- `EV-02` được truyền lại không làm thay đổi `D01` hoặc tổng ảnh chụp.
- Liên kết hiệu chỉnh của `EV-03` xem lại được bởi vai trò có quyền; sự kiện gốc không bị mất.
- Nhãn của cột số đếm nêu rõ đơn vị sổ `U` và mã ảnh chụp.
- `D03` không biến mất chỉ vì bộ lọc mặc định ưu tiên dòng còn hiệu lực; nếu lọc ẩn phải cho biết phạm vi và số dòng bị loại.
- Người xem thấy riêng trạng thái hành chính, mức khớp và cờ chất lượng dữ liệu.
- Báo cáo không cung cấp nút biến khoảng chênh thành yêu cầu cấp phát, thay đổi số nguồn hoặc tự quyết định bồi hoàn.

Ba phép kiểm thử nghiệm thu đầu-cuối của sản phẩm chỉ đọc:

| Mã | Cho trước (Given) | Khi (When) | Thì (Then) |
|---|---|---|---|
| `AC-01` | Dữ liệu đầy đủ của `SNAP-K01`, cùng `BASIS-U` | Tái dựng báo cáo từ đúng danh sách sự kiện nguồn | Trả ba dòng với `D = 7; 8; 2`, `U = 5; 0; 4`, tổng `D = 17`, tổng `U = 9`; bản truyền lại không làm tăng số |
| `AC-02` | `D03` đã kết thúc hành chính và `U = 4` | Người có quyền xem đầy đủ phạm vi đơn mở báo cáo | Hiển thị nguyên chênh lệch và trạng thái; không có lệnh biến 4 đơn vị sổ thành yêu cầu thực hiện |
| `AC-03` | Một vai trò được xem số tổng hợp nhưng không được xem bằng chứng chi tiết | Vai trò đó yêu cầu mở `REF-03` từ dòng tổng hợp | Không hiển thị nội dung bằng chứng; ghi nhận truy cập theo chính sách, không làm mất quyền xem phần tổng hợp vốn được phép |

### 6.4. Những nhánh ngoại lệ độc lập

Các nhánh sau là tình huống kiểm tra riêng, **không cộng dồn vào ca mẫu**:

| Thay đổi giả lập | Kết quả báo cáo mong đợi |
|---|---|
| Thiếu phiên bản yêu cầu của `D01` | `R`, `U`, `O` chưa xác định; nếu giữ số ròng thì ghi rõ đó chỉ là phần sổ đã biết |
| Cùng khóa `EV-02` nhưng hai nội dung khác nhau | Cờ xung đột; không lấy bản cuối và không công bố tổng là đã kiểm chứng |
| Một dòng độc lập có `R = 3`, `D = 5` | Hiển thị `U = 0`, `O = 2` cùng cờ vượt, không cắt `D` thành 3 |
| Một bút toán dùng `BASIS-V` trong dòng `BASIS-U` | Không tự quy đổi; báo khác cơ sở đếm và chưa xác định chênh lệch |
| Hiệu chỉnh được nhận sau mốc chốt | Giữ ảnh chụp cũ; nếu cần tái lập thì tạo ảnh chụp khác có giải thích phạm vi |

### 6.5. Vì sao chọn thiết kế này?

| Điểm phân tích thiết kế | Lý do và điều kiểm chứng được |
|---|---|
| Khóa dòng đi cùng phiên bản và mã ảnh chụp | Giữ được ý nghĩa lịch sử dù định danh người bệnh được gộp hoặc yêu cầu có bản mới; truy lại được `D01 / R3 / SNAP-K01` |
| Tách sự kiện nguồn khỏi bản truyền lại | Bảo đảm `EV-02` chỉ có một tác động; vẫn giữ được dấu vết truyền lại thay vì xóa bằng chứng giao tiếp |
| Giữ riêng ba trục trạng thái | Giải thích được trường hợp `D03` vừa có chênh lệch vừa đã kết thúc mà không sửa số nguồn hoặc tạo việc mới |
| Tách quyền xem và miền tài chính | Người có quyền xem báo cáo không mặc nhiên xem hồ sơ nguồn hay ra quyết định hoàn tiền; liên kết chỉ phục vụ truy vết trong phạm vi được cấp |

## 7. Tách đối chiếu số đếm khỏi viện phí và quyền lợi

Số đếm của dòng đơn không tự cho biết người bệnh đã trả bao nhiêu, bên bảo hiểm chịu bao nhiêu hoặc có được hoàn tiền hay không. Một bút toán hiệu chỉnh số đếm cũng không tự là chứng từ hoàn tiền.

Ví dụ tài chính giả lập, độc lập với các phép đếm trong ca mẫu: một hồ sơ viện phí có tổng nghĩa vụ dự kiến 900.000 đơn vị tiền giả lập, trong đó người bệnh 300.000 và bên bảo hiểm 600.000. Dòng tài chính phải nêu riêng căn cứ phân bổ, khoản đã thu và trạng thái xác nhận. Không nhân khoảng chênh sổ `U` với một giá hiển thị để suy ra khoản phải thu hoặc khoản được hoàn.

Nếu một dịch vụ đã thu tiền rồi bị hủy, phải theo dõi riêng hồ sơ hủy, nghĩa vụ từng bên, chứng từ điều chỉnh/hoàn đã được phê duyệt và dấu vết đối chiếu. Không dùng thao tác xóa dòng đơn để làm biến mất khoản thu. Việc hủy hành chính, điều chỉnh sổ và hoàn tiền có thể có những bằng chứng và mốc ghi nhận khác nhau.

Báo cáo số đếm chỉ liên kết đến hồ sơ tài chính theo khóa nguồn được phép. Không phát lệnh thu hoặc hoàn tiền, không suy ra quyền lợi thực tế của người bệnh từ dữ liệu đếm giả lập.

## 8. Quyền truy cập và khả năng giải thích

Nguyên tắc là hiển thị dữ liệu vừa đủ cho công việc. Tên vai trò dưới đây minh họa trách nhiệm, không thay cho phân quyền của một cơ sở thực tế:

| Vai trò | Phạm vi xem gợi ý trong báo cáo lịch sử |
|---|---|
| Phân tích vận hành | Khóa đã giảm định danh, số đếm, ảnh chụp, cờ chất lượng trong phạm vi được giao |
| Đối soát nguồn sổ | Bằng chứng sự kiện và liên kết hiệu chỉnh thuộc cơ sở/phạm vi phụ trách |
| Viện phí | Liên kết tài chính và phần chi trả cần thiết, không mặc nhiên có quyền xem mọi dữ liệu chuyên môn |
| Kiểm toán được ủy quyền | Lịch sử nguồn, mốc chốt, quan hệ phiên bản và nhật ký truy cập theo nhiệm vụ |

Xuất báo cáo cần giữ mã ảnh chụp, đơn vị sổ, bộ lọc và chú giải số liệu. Không đính kèm toàn bộ hồ sơ người bệnh chỉ để giải thích một khoảng chênh. Nhật ký truy cập cũng phải ghi được việc xem hoặc xuất các bằng chứng nhạy cảm theo chính sách của cơ sở.

Các thông báo lỗi nên dùng khóa nghiệp vụ đã giảm định danh. Thông báo “Dòng D01 thiếu bằng chứng hiệu chỉnh trong SNAP-K01” thường đủ cho bước phân luồng nội bộ; không cần đưa dữ liệu định danh cá nhân vào tiêu đề thông báo.

Nhật ký truy cập là miền khác với sổ tác động số đếm. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html) mô tả nhật ký kiểm toán bảo mật; một sự kiện có thể được nhiều tác nhân ghi lại. Vì vậy không dùng số dòng nhật ký làm `D`, và không áp dụng quy tắc loại bản truyền lại của sổ để tùy tiện xóa các nhật ký độc lập.

## 9. Lỗi thường gặp và cách sửa

| Sai sót | Hệ quả | Cách diễn đạt yêu cầu tốt hơn |
|---|---|---|
| Dùng một tổng ở đầu đơn | Che dòng còn chênh hoặc vượt | Mọi tổng phải truy xuống đúng dòng và phạm vi ảnh chụp |
| Đếm thông điệp thay vì sự kiện nguồn | Số ròng tăng khi gửi lại | Một khóa sự kiện cùng nội dung chỉ có một tác động |
| Chỉ lưu số cuối cùng | Không giải thích được hiệu chỉnh | Giữ nguồn, phiên bản và tham chiếu lịch sử |
| Đưa thiếu dữ liệu về số không | Báo cáo trông như đã khớp | Phân biệt “0” và “chưa xác định” bằng kiểu dữ liệu và nhãn |
| Đồng nhất kết thúc hành chính với khớp số | Mất khoảng chênh lịch sử | Giữ ba trục trạng thái độc lập |
| Đổi yêu cầu để bằng số đã ghi | Xóa ý nghĩa phiên bản nguồn | Chỉ nhận phiên bản yêu cầu có bằng chứng từ nguồn có trách nhiệm |
| Gộp dòng sau khi gộp hồ sơ | Đếm sai hoặc mất nguồn gốc | Giữ khóa dòng gốc và ánh xạ định danh được phê duyệt |
| Dùng trạng thái thanh toán để suy số đếm | Lẫn tiền với lịch sử sổ | Đối chiếu bằng liên kết, không thay thế định nghĩa của nhau |
| Coi chênh lệch là quyền thực hiện tiếp | Biến báo cáo thành quyết định ngoài phạm vi | Đầu ra chỉ đọc, chú giải rõ và không tạo lệnh thực hiện |

## 10. Bài thực hành

Chỉ dùng các con số trừu tượng sau; không quy đổi sang thuốc, vật phẩm hay đơn vị lâm sàng.

### Bài thực hành 1: bản ghi truyền lại

Ảnh chụp `SNAP-A` đã khóa, dữ liệu đầy đủ, cùng cơ sở đếm. Dòng `A01` có `R = 10 U`. Sổ gồm `E-A1: +6 U`, `E-A2: +3 U`, một bản truyền lại nguyên vẹn `E-A2`, và `E-A3: −1 U` có liên kết hiệu chỉnh hợp lệ đến `E-A2`.

Hãy tính `D`, `U`, `O`; nêu dữ kiện phải giữ để người khác tái dựng kết quả; cho biết việc gửi lại `E-A2` lần nữa có được làm số thay đổi không.

### Bài thực hành 2: kết thúc hành chính

Ảnh chụp độc lập `SNAP-B`, dòng `B01` có `R = 9 U`, `D = 4 U`, dữ liệu đầy đủ và nguồn ghi đã kết thúc hành chính. Một đề xuất muốn đổi `R` thành 4 để báo cáo không còn chênh lệch.

Hãy đánh giá đề xuất, mô tả cách hiển thị đúng và nêu hai điều không được suy ra từ khoảng chênh.

### Bài thực hành 3: bằng chứng chưa đủ

Ảnh chụp độc lập `SNAP-C` nhận được các sự kiện của dòng `C01`, nhưng thiếu phiên bản yêu cầu tại mốc chốt. Một đồng nghiệp đề xuất coi yêu cầu bằng tổng sổ để có kết quả `U = 0`.

Hãy nêu kết quả nên hiển thị, dữ kiện cần xác minh từ nguồn và lý do không thể dùng số khớp làm bằng chứng rằng dữ liệu đủ.

### Bài thực hành 4: tài chính là miền độc lập

Một hồ sơ có khoảng chênh sổ và một khoản thu đã ghi nhận. Chỉ có hai dữ kiện đó, chưa có chứng từ hủy hay điều chỉnh tài chính. Có đủ cơ sở kết luận phải hoàn tiền không? Hãy liệt kê các liên kết và trạng thái tài chính còn thiếu, không suy ra số tiền từ số đếm.

Đầu ra cần có bảng bốn cột **dữ kiện đã biết / dữ kiện còn thiếu / bên chịu trách nhiệm xác minh / giới hạn quyền xem**, cùng hai tiêu chí nghiệm thu để ngăn suy diễn hoàn tiền từ chênh lệch và ngăn việc mở rộng quyền chỉ vì có liên kết tài chính. Đây là bài thiết kế yêu cầu báo cáo, không yêu cầu thực hiện bất kỳ giao dịch nào.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

1. **Bài 1:** `D = 6 + 3 − 1 = 8 U`; `U = 2 U`; `O = 0 U`. Bản truyền lại không được đếm lại, kể cả khi được gửi thêm lần nữa, vì không tạo sự kiện nguồn mới. Cần giữ khóa nguồn/sự kiện, phiên bản yêu cầu, cơ sở đếm, tham chiếu hiệu chỉnh, bằng chứng và phạm vi chốt.
2. **Bài 2:** Không chấp nhận việc sửa yêu cầu chỉ để số khớp. Giữ `R = 9`, `D = 4`, `U = 5`, `O = 0`, đồng thời ghi rõ đã kết thúc hành chính. Không suy ra có quyền thực hiện tiếp và không suy ra có nghĩa vụ hoàn tiền, vì số đếm, trạng thái hành chính và tài chính có bằng chứng độc lập.
3. **Bài 3:** Yêu cầu và chênh lệch chưa xác định. Có thể trình bày phần sổ đã biết với cờ dữ liệu chưa đủ. Cần xác minh đúng phiên bản yêu cầu, cơ sở đếm và tính đầy đủ trong phạm vi chốt. Không tự đặt yêu cầu bằng số ròng: làm vậy chỉ tạo ra số khớp giả, không bổ sung bằng chứng bị thiếu.
4. **Bài 4:** Chưa đủ cơ sở. Cần liên kết hồ sơ tài chính, phần từng bên chịu, khoản đã thu, hồ sơ hủy nếu có, quyết định điều chỉnh được phê duyệt và chứng từ hoàn nếu đã phát sinh. Không coi thiếu chênh lệch hay còn chênh lệch là một quyết định tài chính. Bảng yêu cầu mẫu:

| Dữ kiện đã biết | Dữ kiện còn thiếu | Bên chịu trách nhiệm xác minh | Giới hạn quyền xem |
|---|---|---|---|
| Báo cáo có chênh lệch sổ | Khóa liên kết đến đúng hồ sơ viện phí và phạm vi chốt | Đối soát nguồn báo cáo | Chỉ xem bằng chứng sổ trong cơ sở được giao |
| Có khoản thu đã ghi nhận | Chứng từ, bên nộp, số tiền, phần người bệnh/bảo hiểm chịu và tình trạng xác nhận | Bộ phận viện phí | Chỉ xem trường tài chính cần cho nhiệm vụ, không kéo theo quyền xem mọi hồ sơ chuyên môn |
| Chưa có chứng từ hủy hay điều chỉnh trong dữ kiện được cung cấp | Trạng thái hủy đã được phê duyệt, điều chỉnh nghĩa vụ và chứng từ hoàn nếu có | Đơn vị sở hữu hồ sơ hủy và bộ phận viện phí theo thẩm quyền | Chỉ mở liên kết được phép; việc chưa thấy chứng từ không chứng minh chứng từ không tồn tại |

Hai tiêu chí nghiệm thu: **(i)** Với đúng đầu vào đang thiếu căn cứ, báo cáo ghi “chưa đủ cơ sở kết luận hoàn tiền”, không đưa số tiền hoặc lệnh hoàn; **(ii)** khi người chỉ có quyền xem sổ mở liên kết tài chính, hệ thống không hiện phần bị hạn chế, vì liên kết không phải một quyền truy cập.

</details>

## 11. Câu hỏi tự kiểm tra

1. Vì sao hai dòng cùng nhãn danh mục và cùng người bệnh không thể tự gộp?
2. Số không và “chưa xác định” khác nhau thế nào trong cột chênh lệch?
3. Khi nào bản truyền lại không làm thay đổi số ròng?
4. Vì sao cần giữ cả mốc hiệu lực nghiệp vụ và mốc chốt tiếp nhận?
5. Một dòng đã kết thúc hành chính nhưng còn chênh lệch có phải là mâu thuẫn bắt buộc sửa số không?
6. Có thể suy khoản người bệnh phải trả hoặc được hoàn từ `U` không?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Chúng có thể thuộc các lượt, đơn, phiên bản hoặc quan hệ kế thừa khác nhau. Gộp hồ sơ định danh không xóa khóa nghiệp vụ dòng.
2. Số không là kết luận từ dữ liệu đủ theo hợp đồng; “chưa xác định” cho biết chưa đủ cơ sở tính hoặc đang có xung đột.
3. Khi cùng khóa sự kiện nguồn và cùng nội dung, chỉ giữ một tác động đối với số ròng. Nội dung khác nhau phải được đánh cờ xung đột.
4. Để phân biệt lịch sử nghiệp vụ với thông tin đã được biết lúc dựng ảnh chụp, từ đó giải thích các bản ghi tiếp nhận muộn.
5. Không. Cần giữ số, trạng thái và bằng chứng; không tự biến khoảng chênh thành công việc đang chờ hoặc sửa yêu cầu cho bằng số đã ghi.
6. Không. Cần dữ liệu tài chính và căn cứ phân bổ/điều chỉnh riêng, với phần trách nhiệm từng bên và chứng từ có lưu vết.

</details>

## 12. Checklist nghiệm thu báo cáo lịch sử

- [ ] Hạt dữ liệu dừng ở đúng dòng và phiên bản, không chỉ ở đầu đơn.
- [ ] Chỉ dùng dữ liệu giả lập với đơn vị sổ trừu tượng, không có thông tin liều hay quy đổi lâm sàng.
- [ ] Mã ảnh chụp và cả hai mốc chốt đều rõ ràng.
- [ ] `R` có phiên bản nguồn, `D` có danh sách bằng chứng tái dựng được.
- [ ] Bản truyền lại và sự kiện xung đột được xử lý khác nhau.
- [ ] Hiệu chỉnh giữ tham chiếu; không xóa hoặc sửa đè lịch sử.
- [ ] Thiếu dữ liệu không bị thay bằng số không; phần vượt không bị che mất.
- [ ] Trạng thái hành chính không bị đồng nhất với mức khớp số đếm.
- [ ] Tổng hợp không cộng các cơ sở đếm khác nhau và không được gắn nhãn thành nhu cầu thực hiện.
- [ ] Hồ sơ người bệnh, lịch hẹn, lượt khám, dòng đơn và kết quả được phân biệt rõ.
- [ ] Các liên kết viện phí giữ riêng phần từng bên chịu, trạng thái thu/hoàn và bằng chứng.
- [ ] Quyền xem và xuất báo cáo phù hợp nhiệm vụ, không lộ thừa dữ liệu cá nhân.
- [ ] Đầu ra là báo cáo lịch sử chỉ đọc, không phải quy trình hoặc quyết định cấp phát.

**Điểm chốt:** Một báo cáo tốt không chỉ đưa ra số “còn thiếu”. Nó giải thích được số đó thuộc dòng nào, phiên bản nào, phạm vi lịch sử nào, bằng chứng nào và điều gì tuyệt đối không được suy ra từ nó.

## 13. Tài liệu tham khảo

Các nguồn dưới đây thuộc bản phát hành FHIR R4 cố định, dùng để tra cứu nguồn gốc, lịch sử và kiểm toán dữ liệu y tế. Công thức `R`, `D`, `U`, `O`, hai mốc chốt và quy tắc ảnh chụp của bài là hợp đồng báo cáo giả lập, không phải công thức hay bảo đảm do FHIR quy định; bài không hướng dẫn quy trình kê đơn hoặc cấp phát.

1. [HL7 FHIR R4 — RESTful API: vread và history](https://hl7.org/fhir/R4/http.html#history). Tra cứu sự khác nhau giữa đọc một phiên bản và xem lịch sử tài nguyên, phục vụ yêu cầu truy lại phiên bản của dòng nguồn.
2. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html). Tra cứu thông tin về hoạt động, tác nhân và nguồn gốc của một phiên bản để thiết kế liên kết giải thích hiệu chỉnh.
3. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html). Tra cứu mục đích nhật ký kiểm toán bảo mật và ranh giới với nguồn gốc dữ liệu; không coi mỗi dòng nhật ký là một tác động số đếm nghiệp vụ.
