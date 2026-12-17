# Theo dõi lịch sử giường bệnh khi chuyển khoa hoặc chuyển buồng

> **Trọng tâm bài học:** dựng lại chuỗi mã khoa, buồng, giường của một lượt từ các phân đoạn có mốc hiệu lực, đồng thời xác định bản dữ liệu đã được chấp nhận tại mốc tra cứu. **Nguyên tắc cốt lõi:** điều chỉnh một ranh giới phải giữ được phiên bản cũ, nguồn và dấu vết chấp nhận; không để bản lịch sử mới tự ghi đè chứng từ tiền hoặc mở rộng quyền đọc.

## Mục tiêu học tập

- Phân biệt định danh lượt nội trú, địa điểm theo từng thời đoạn và phiên bản ghi nhận.
- Dựng lại lịch sử ở một mốc hiệu lực, đồng thời giải thích hệ thống đã biết gì tại một mốc ghi nhận khác.
- Phát hiện khoảng chồng lấn, khoảng thiếu và thông điệp gửi lặp trong bộ dữ liệu giả lập.
- Truy nguyên ảnh hưởng của một điều chỉnh lịch sử tới bản đối chiếu viện phí, mà không ghi đè chứng từ cũ hoặc tự thay đổi quyền truy cập.
- Thiết kế tiêu chí nghiệm thu báo cáo có phiên bản, giới hạn trường được xem và kiểm tra quyền hiện hành khi mở bản cũ.

## 1. Phạm vi của lịch sử giường

Trong phân tích vận hành nội trú, câu hỏi cần trả lời không chỉ là “hồ sơ lượt này đang hiển thị mã giường nào?”, mà còn là “ở mỗi khoảng thời gian, hệ thống đã ghi nhận mã khoa, buồng, giường nào; thông tin đó đến từ đâu; đã được sửa bao nhiêu lần; báo cáo và viện phí đang dùng phiên bản nào?”. Nếu chỉ lưu một cột `current_bed_id`, mỗi lần thay đổi sẽ làm mất căn cứ giải thích các khoảng trước đó.

Bài này thiết kế **lịch sử dữ liệu** phục vụ tra cứu, đối chiếu và giải trình. Toàn bộ mã, thời điểm, tài khoản, đơn giá và chứng từ dưới đây là giả lập. Khoa A, khoa B chỉ là đơn vị báo cáo giả lập, không mang ý nghĩa chuyên khoa.

**Giới hạn:** không thực hiện hoặc hướng dẫn di chuyển người bệnh, chọn khoa hay xếp giường; không đưa tiêu chí tiếp nhận, phân loại ưu tiên, chẩn đoán, điều trị hoặc ý kiến pháp lý. Việc một dòng lịch sử hợp lệ về dữ liệu không xác nhận tình trạng thực tế hoặc sự phù hợp của một vị trí. Những quyết định đó nằm ngoài mô hình học tập này.

### 1.1. Không dùng chung một mã cho mọi đối tượng

| Đối tượng | Ý nghĩa trong phạm vi bài | Không được suy diễn |
|---|---|---|
| Hồ sơ người bệnh `NB-GD-071` | Định danh giả lập để liên kết các lượt | Một người chỉ có một lượt; tên giống nhau là cùng người |
| Lịch hẹn `LH-GD-071` | Thông tin dự kiến của lịch hẹn | Lịch hẹn xác nhận đã có một phân đoạn lịch sử giường |
| Lượt nội trú `NT-GD-071` | Đơn vị liên kết chuỗi lịch sử được khảo sát | Mỗi lần thay mã buồng bắt buộc là một lượt độc lập |
| Phân đoạn lịch sử `LS-01` | Một khoảng hiệu lực cùng bộ mã khoa, buồng, giường | Một phân đoạn tự sinh quyền hưởng bảo hiểm |
| Chỉ định `YC-GD-011` | Đối tượng nghiệp vụ dịch vụ tham chiếu lượt | Đổi giường tạo một chỉ định mới |
| Kết quả `KQ-GD-011/v2` | Phiên bản của một kết quả, liên kết chỉ định gốc | Phiên bản kết quả bằng phiên bản lịch sử giường |
| Dòng phí, phân bổ và phiếu thu | Căn cứ tiền, bên chịu và tiền thực nhận | Có dòng phí tức là đã thu; có bảo lãnh tức là đã nhận tiền |

Thay đổi mã khoa trong lịch sử địa điểm cũng không mặc nhiên thay đổi đơn vị chịu trách nhiệm của mọi dịch vụ trước đó. Mỗi dòng dịch vụ cần giữ đơn vị thực hiện hoặc đơn vị hạch toán của chính nó theo quy ước nghiệp vụ đã được xác định riêng.

## 2. Hai trục thời gian và hai loại lịch sử

### 2.1. Thời gian hiệu lực khác thời gian ghi nhận

- **Thời gian hiệu lực** (`valid_from`, `valid_to`): khoảng mà bản ghi khai báo áp dụng trong tình huống giả lập.
- **Thời gian ghi nhận** (`recorded_at`): thời điểm hệ thống tiếp nhận, lưu bản ghi hoặc phiên bản.
- **Thời điểm phê duyệt dữ liệu** (`approved_at`): mốc chấp nhận phiên bản theo quy trình quản trị dữ liệu giả lập. Mốc này không thay cho mốc hiệu lực.
- **Thời điểm xuất báo cáo** (`generated_at`): lúc tạo sản phẩm đầu ra. Báo cáo còn phải chỉ rõ phiên bản dữ liệu đã chọn, không chỉ in giờ xuất.

Ví dụ, ngày 17/04/2030 lúc 09:10, người dùng được phân quyền ghi nhận rằng ranh giới giữa hai phân đoạn trong ngày 16/04 phải là 13:30 thay vì 14:00. Hệ thống cần giữ được cả thông tin “hiệu lực giả lập từ 13:30 ngày 16” và “được biết vào 09:10 ngày 17”. Không sửa `recorded_at` thành 13:30 để làm cho dữ liệu trông như đã được nhập đúng lúc.

### 2.2. Lịch sử vị trí khác lịch sử sửa dữ liệu

**Lịch sử vị trí** trả lời chuỗi các phân đoạn nào được chấp nhận trong một phiên bản. **Lịch sử sửa dữ liệu** trả lời bản nào đã thay thế bản nào, ai sửa, vì sao, căn cứ nào và đầu ra nào bị ảnh hưởng.

Một dòng bị thay thế không còn đóng góp vào tổng của phiên bản mới, nhưng vẫn cần truy được khi mở báo cáo phiên bản cũ. Vì vậy, không cộng tất cả dòng của tất cả phiên bản để tính thời lượng hoặc viện phí.

Hai chế độ tra cứu nên được đặt tên rõ:

1. **Theo bản được chấp nhận mới nhất:** dùng để xem diễn giải lịch sử hiện đang được công nhận trong bộ dữ liệu.
2. **Theo bản đã biết tại thời điểm X:** dùng để tái hiện đầu ra trước khi có điều chỉnh. Cần lưu mốc công bố hoặc chấp nhận phiên bản; chỉ lọc theo thời điểm nhập nháp là chưa đủ.

Các quy ước hai trục thời gian, phiên bản toàn chuỗi và khoảng nửa kín trong bài là **lựa chọn thiết kế của tình huống học tập**, không phải khẳng định mọi hệ thống y tế hoặc chuẩn trao đổi đều bắt buộc triển khai như vậy.

## 3. Mô hình dữ liệu tối thiểu

### 3.1. Phân đoạn lịch sử và ảnh chụp phiên bản

| Nhóm | Trường gợi ý | Câu hỏi cần trả lời |
|---|---|---|
| Phạm vi | `facility_id`, `encounter_id`, `subject_ref` | Dòng thuộc cơ sở và lượt nào? |
| Định danh | `segment_id`, `segment_version`, `history_revision` | Đây là phân đoạn nào, phiên bản nào, nằm trong bản lịch sử nào? |
| Địa điểm | `unit_id`, `room_id`, `bed_id`, `location_catalog_version` | Bộ mã có đúng quan hệ tại thời điểm khai báo không? |
| Thời gian | `valid_from`, `valid_to`, `timezone`, `time_precision` | Khoảng áp dụng và độ chính xác là gì? |
| Nguồn | `source_system`, `source_event_id`, `source_ref` | Bản ghi đến từ đâu, có trùng lần gửi không? |
| Quản trị | `record_state`, `recorded_at`, `recorded_by`, `approved_at`, `approved_by` | Ai tạo, ai chấp nhận, bản đã được công bố chưa? |
| Sửa đổi | `supersedes_ref`, `correction_reason`, `correction_batch_id` | Thay phần nào, vì sao, có các dòng liên quan nào? |
| Đối chiếu | `finance_snapshot_ref`, `policy_version`, `reconciliation_state` | Bảng tiền dùng bản lịch sử và quy tắc nào? |

`subject_ref` là tham chiếu có kiểm soát, không phải nơi chép tên, số giấy tờ hoặc nội dung sức khỏe vào nhật ký. Trong bài chỉ dùng mã giả lập.

Một `history_revision` liệt kê chính xác các phiên bản phân đoạn thành viên. Bản R2 có thể dùng lại `LS-01/v1` không đổi và thay `LS-02/v1`, `LS-03/v1` bằng các bản v2. Đây là cách tránh diễn giải sai rằng mọi phân đoạn đều được tạo mới mỗi khi điều chỉnh một ranh giới.

### 3.2. Danh mục khoa, buồng và giường cũng có lịch sử

Tên “Buồng 01” có thể xuất hiện ở nhiều khoa. Không dùng tên hiển thị làm khóa; cũng không chỉ tra quan hệ hiện tại của danh mục để giải thích quá khứ.

Trong danh mục giả lập `DM-GD-v1`:

| Mã giường | Mã buồng | Mã khoa | Nhãn hiển thị giả lập |
|---|---|---|---|
| `G-A11` | `B-A1` | `K-A` | Giường A11 |
| `G-A21` | `B-A2` | `K-A` | Giường A21 |
| `G-B11` | `B-B1` | `K-B` | Giường B11 |

Giả sử phiên bản danh mục sau này đổi nhãn `G-A11`, xuất lại báo cáo R1 vẫn phải giải thích được nhãn và quan hệ đã dùng trong R1. Có thể lưu tham chiếu phiên bản danh mục cùng nhãn tại thời điểm xuất. Không đổi khóa lịch sử chỉ để làm khớp tên hiển thị mới.

### 3.3. Trạng thái bản ghi không phải trạng thái vận hành thực tế

Có thể dùng trạng thái quản trị dữ liệu sau trong mô hình giả lập:

| Trạng thái | Ý nghĩa đối với dữ liệu |
|---|---|
| `DRAFT` | Đề xuất ghi nhận, chưa dùng cho lịch sử được chấp nhận |
| `ACCEPTED` | Đã qua kiểm tra và được chấp nhận vào một bản lịch sử |
| `SUPERSEDED` | Đã bị phiên bản khác thay thế trong cách nhìn mới nhất; vẫn truy được trong bản cũ |
| `VOIDED` | Đã được xác định là bản ghi sai và có căn cứ vô hiệu hóa; không bị xóa khỏi dấu vết |

Các tên này do bài học định nghĩa. Chúng không có nghĩa “giường trống”, “sẵn sàng”, “đã chuyển người” hoặc “đủ điều kiện tiếp nhận”, và không tự ánh xạ sang mã trạng thái của một chuẩn khác.

## 4. Quy tắc đọc và kiểm tra chuỗi lịch sử

### 4.1. Quy ước khoảng `[bắt đầu, kết thúc)`

Trong bộ dữ liệu này, mốc đầu được tính vào khoảng, mốc cuối không tính. Hai khoảng `[08:00,12:00)` và `[12:00,14:00)` không trùng nhau. Tại đúng 12:00, truy vấn thuộc khoảng thứ hai.

Với hai khoảng A và B hữu hạn, có chồng lấn khi:

```text
A.valid_from < B.valid_to
và
B.valid_from < A.valid_to
```

Chỉ so các khoảng trong cùng cách nhìn phiên bản và cùng loại quan hệ. Nếu mô hình lưu đồng thời dòng khoa, dòng buồng và dòng giường theo cấp cha con, không được coi ba dòng đó là ba giường độc lập rồi kết luận chồng lấn. Trong bài này mỗi phân đoạn giữ một bộ mã khoa, buồng, giường, nên không phát sinh cách đếm đó.

Đối với khoảng chưa có mốc cuối, cần phân biệt “chưa xác định mốc kết thúc” với “hiệu lực vô hạn đã được xác nhận”. Khi làm báo cáo ở mốc chốt T, có thể dùng T để cắt cửa sổ tính toán, nhưng phải ghi rõ đó là mốc cắt báo cáo, không ghi T trở lại thành mốc kết thúc nghiệp vụ.

### 4.2. Bộ bất biến cho tình huống giả lập

1. Mỗi phân đoạn liên kết một lượt hợp lệ; không suy lượt từ tên người bệnh.
2. Với khoảng đã đóng, `valid_from < valid_to`; mốc không có múi giờ hoặc độ chính xác chưa đủ phải được đánh dấu cần làm rõ.
3. Mỗi phân đoạn thuộc cửa sổ lịch sử được cung cấp. Phần ngoài cửa sổ không được tự điền bằng vị trí gần nhất.
4. Trong cùng bản lịch sử, một lượt có tối đa một mã giường chi tiết tại cùng một thời điểm theo giả định của bài.
5. Trong cùng cơ sở và bản dữ liệu đã chọn, hai lượt không có khoảng hiệu lực trùng nhau trên cùng mã giường theo giả định một giường/một lượt của bài. Vi phạm là **mâu thuẫn dữ liệu cần đối chiếu**, không phải lệnh xếp giường hoặc kết luận về hiện trạng.
6. Quan hệ giường, buồng và khoa khớp phiên bản danh mục đã tham chiếu.
7. Khoảng thiếu được nêu rõ, không tự nối dài hai bên. Chỉ yêu cầu chuỗi liên tục nếu dữ kiện của tình huống xác nhận cửa sổ đó được phủ liên tục.
8. Bản điều chỉnh nhiều dòng chỉ được công bố khi cả tập thay đổi nhất quán; không công bố một nửa ranh giới đã sửa và một nửa ranh giới cũ.
9. Bản đã dùng cho chứng từ hoặc báo cáo giữ được định danh bất biến. Bản thay thế không làm mất khả năng đọc bản cũ.
10. Một thông điệp lặp không tạo thêm phân đoạn hoặc dòng phí. Cùng khóa nguồn nhưng khác nội dung là xung đột, không phải bản lặp an toàn.

### 4.3. Khoảng thiếu không đồng nghĩa không phát sinh phí

Nếu lịch sử thiếu `[12:00,12:20)`, kết luận đúng ở mức dữ liệu là “chưa có căn cứ lịch sử trong khoảng này”. Không tự kết luận người bệnh không có mặt, giường còn trống, khoản tiền bằng 0 hoặc bên bảo hiểm từ chối. Những cách hiểu đó cần căn cứ riêng và nằm ngoài phép kiểm tra khoảng thời gian.

## 5. Luồng xử lý bản ghi, không phải luồng chuyển người bệnh

```mermaid
flowchart TD
    A["Tiếp nhận bộ metadata giả lập"] --> B["Đối chiếu lượt và định danh nguồn"]
    B --> C{"Đã có khóa nguồn?"}
    C -->|Không| E["Kiểm tra khoảng; danh mục; phiên bản nền"]
    C -->|Có| D{"Nội dung giống bản đã ghi?"}
    D -->|Có| L["Ghi nhận gửi lặp; trả tham chiếu kết quả cũ"]
    D -->|Không| G["Giữ bản nháp; lập mục đối chiếu"]
    E --> F{"Có mâu thuẫn dữ liệu?"}
    F -->|Có| G
    F -->|Không| H["Tạo bản lịch sử ứng viên và dấu vết"]
    H --> I["Người có quyền chấp nhận dữ liệu"]
    I --> J["Công bố phiên bản lịch sử"]
    J --> K["Đánh dấu đầu ra liên quan cần đối chiếu lại"]
```

Khóa chống gửi lặp trong mô hình là bộ `source_system + facility_id + source_event_id`; chỉ xem là bản lặp an toàn khi nội dung nghiệp vụ cũng giống nhau.

Sơ đồ chỉ thể hiện vòng đời của metadata. Không nút nào là xác nhận thực hiện chuyển khoa, chuyển buồng hoặc thay đổi vị trí thực tế.

Khi hai người cùng sửa R1, không để người lưu sau âm thầm ghi đè người lưu trước. Yêu cầu mỗi đề xuất nêu `base_revision=R1`. Nếu R2 đã được chấp nhận, đề xuất còn dựa trên R1 phải được đối chiếu lại hoặc hợp nhất có kiểm soát thành bản ứng viên mới, có lưu quyết định. Người xử lý xung đột không được sửa dấu thời gian nguồn để làm mất xung đột.

Bản ghi nhập muộn được đưa vào vị trí theo **mốc hiệu lực**, không theo thứ tự đến. Nếu thông điệp ngày 17 có hiệu lực trong ngày 16, toàn bộ các phân đoạn bị ảnh hưởng trong ngày 16 cần được kiểm tra lại trong bản ứng viên, thay vì chỉ nối thêm dòng cuối danh sách.

## 6. Sản phẩm mẫu: hai ranh giới và một điều chỉnh

### 6.1. Dữ kiện đã cho

Cơ sở giả lập `CS-GD-01` có lượt `NT-GD-071`, liên kết hồ sơ `NB-GD-071`. Cửa sổ lịch sử dùng cho bài tập là **16/04/2030 từ 08:00 đến 20:00, múi giờ UTC+07:00**. Đây là cửa sổ báo cáo được cấp sẵn, không phải chỉ dẫn về thời điểm tiếp nhận hoặc kết thúc một hoạt động thực tế.

Bản R1 được chấp nhận lúc **20:05 ngày 16/04/2030**, cùng múi giờ:

| Thành viên R1 | Mốc đầu | Mốc cuối | Khoa | Buồng | Giường | Thời lượng |
|---|---|---|---|---|---|---:|
| `LS-01/v1` | 08:00 | 12:00 | `K-A` | `B-A1` | `G-A11` | 4 giờ |
| `LS-02/v1` | 12:00 | 14:00 | `K-A` | `B-A2` | `G-A21` | 2 giờ |
| `LS-03/v1` | 14:00 | 20:00 | `K-B` | `B-B1` | `G-B11` | 6 giờ |

Bộ dữ liệu mô tả một ranh giới đổi buồng trong cùng khoa ở 12:00 và một ranh giới đổi cả khoa, buồng, giường ở 14:00. Các nhãn này chỉ phân loại thay đổi giữa các dòng lịch sử.

Ngày 17/04/2030:

- 09:10: nhận bộ metadata đính chính giả lập `DC-GD-01`, đề nghị sửa ranh giới 14:00 thành 13:30.
- 09:15: tài khoản giả lập có quyền chấp nhận bản dữ liệu R2 sau khi đối chiếu nguồn mô phỏng.
- Mốc 12:00 và cửa sổ báo cáo 08:00–20:00 không đổi.
- R1 đã được dùng cho bản đối chiếu tiền `TC-GD-v1` lúc 20:30 ngày 16/04; không được ghi đè bản này.

### 6.2. Bản R2 cần chứa gì?

| Thành viên R2 | Mốc đầu | Mốc cuối | Khoa / buồng / giường | Thời lượng | Quan hệ phiên bản |
|---|---|---|---|---:|---|
| `LS-01/v1` | 08:00 | 12:00 | `K-A / B-A1 / G-A11` | 4 giờ | Dùng lại, không sửa |
| `LS-02/v2` | 12:00 | 13:30 | `K-A / B-A2 / G-A21` | 1,5 giờ | Thay `LS-02/v1` |
| `LS-03/v2` | 13:30 | 20:00 | `K-B / B-B1 / G-B11` | 6,5 giờ | Thay `LS-03/v1` |

Cả R1 và R2 đều có tổng 12 giờ. Tổng không đổi chưa đủ chứng minh dữ liệu đúng; còn phải kiểm tra đúng bộ mã và ranh giới từng phân đoạn.

Nếu chỉ sửa mốc đầu `LS-03` về 13:30 mà vẫn để mốc cuối `LS-02` là 14:00, khoảng 13:30–14:00 bị tính hai lần. Nếu chỉ sửa `LS-02` mà giữ `LS-03` bắt đầu 14:00, khoảng đó bị bỏ trống. Do đó, hai dòng v2 cần thuộc cùng `correction_batch_id=DC-GD-01` và cùng bản R2 đã chấp nhận.

Ví dụ một bản ghi minh họa, **không phải thông điệp thực thi hoặc JSON chuẩn FHIR**:

```json
{
  "facility_id": "CS-GD-01",
  "encounter_id": "NT-GD-071",
  "segment_id": "LS-03",
  "segment_version": 2,
  "history_revision": "R2",
  "unit_id": "K-B",
  "room_id": "B-B1",
  "bed_id": "G-B11",
  "location_catalog_version": "DM-GD-v1",
  "valid_from": "2030-04-16T13:30:00+07:00",
  "valid_to": "2030-04-16T20:00:00+07:00",
  "recorded_at": "2030-04-17T09:10:00+07:00",
  "approved_at": "2030-04-17T09:15:00+07:00",
  "recorded_by": "USER-GD-ENTRY",
  "approved_by": "USER-GD-REVIEW",
  "source_event_id": "EVT-GD-DC-01",
  "supersedes_ref": "LS-03/v1",
  "correction_batch_id": "DC-GD-01",
  "correction_reason": "Dinh chinh moc hieu luc theo nguon gia lap",
  "record_state": "ACCEPTED"
}
```

### 6.3. Bốn phép tra cứu có kết quả khác nhau

| Câu hỏi | Kết quả cần thể hiện |
|---|---|
| Theo R1, lúc 13:45 ngày 16/04 thuộc phân đoạn nào? | `LS-02/v1`, giường `G-A21` |
| Theo R2, cùng mốc 13:45 thuộc phân đoạn nào? | `LS-03/v2`, giường `G-B11` |
| Bản đã công bố tính đến 09:12 ngày 17/04 là gì? | R1; đề xuất R2 đang được ghi nhận nhưng chưa chấp nhận lúc 09:15 |
| Theo R2, đúng 13:30 thuộc phân đoạn nào? | `LS-03/v2`; không thuộc cả hai phân đoạn |

Báo cáo phải hiển thị “theo R1” hoặc “theo R2”, mốc chấp nhận và múi giờ. Không dùng nhãn mơ hồ “lịch sử chính xác” rồi bỏ định danh phiên bản.

### 6.4. Bộ đầu ra và quyết định thiết kế

Sản phẩm đầu-cuối của ca này gồm bảng thành viên R2 ở mục 6.2, bốn kết quả truy vấn ở mục 6.3 và bản đối chiếu tiền v2 ở mục 7.2–7.3. Nguồn vào là R1 cùng bộ đính chính được cấp sẵn; bước ra là R2 được chấp nhận lúc 09:15, kèm đầu ra tiền có trạng thái chấp nhận riêng. Bộ đính chính chỉ là đầu vào quản trị dữ liệu đã được cho trong tình huống; bài không đánh giá hay thực hiện quyết định chuyển vị trí thực tế.

| Điểm thiết kế | Lựa chọn và lý do |
|---|---|
| Danh sách thành viên của bản lịch sử | R2 chỉ dùng ba thành viên đã liệt kê; giữ lại LS-01/v1 giúp không tạo lịch sử sửa giả cho phân đoạn không đổi. |
| Chấp nhận nguyên tập ranh giới | Hai dòng v2 cùng DC-GD-01 phải nhất quán trước công bố, vì mỗi dòng đúng riêng vẫn có thể gây trùng hoặc thiếu 30 phút khi ghép. |
| Hai trục thời gian | Giữ riêng mốc hiệu lực và mốc chấp nhận để báo cáo lúc 09:12 không nhìn thấy trước một bản chỉ được chấp nhận lúc 09:15. |
| Tài chính và quyền truy cập tách riêng | R2 chỉ đánh dấu cần đối chiếu tiền; chấp nhận lịch sử không tự thu tiền, sửa phiếu thu hoặc cấp quyền xem lại R1. |

Bộ tiêu chí nghiệm thu dưới đây là yêu cầu cho sản phẩm mô phỏng, không phải lệnh thực thi trên hệ thống y tế:

| Mã | Given — dữ kiện | When — yêu cầu kiểm tra | Then — đầu ra đạt |
|---|---|---|---|
| AC-01 | R1 đã chấp nhận, DC-GD-01 sửa 14:00 thành 13:30 | Rà bản ứng viên R2 | Có LS-01/v1, LS-02/v2, LS-03/v2; tổng 720 phút, không hở hoặc trùng trong cửa sổ. |
| AC-02 | 09:12 ngày 17/04, R2 chưa được chấp nhận | Tra bản đã chấp nhận tại mốc đó, hiệu lực 13:45 ngày 16/04 | Trả R1, LS-02/v1, G-A21; không dùng bản nháp R2. |
| AC-03 | R2 đã chấp nhận, quy ước khoảng nửa kín | Tra đúng 13:30 ngày 16/04 theo R2 | Chỉ trả LS-03/v2; đầu ra ghi R2 và UTC+07:00. |
| AC-04 | Cùng khóa nguồn EVT-GD-DC-01 và nội dung giống hệt | Đối chiếu lần gửi lại | Trả tham chiếu kết quả cũ; số phân đoạn, bản lịch sử và dòng phí không tăng. |
| AC-05 | LS-02 còn kết thúc 14:00 nhưng LS-03 bắt đầu 13:30 | Kiểm tra toàn chuỗi ứng viên | Báo chồng lấn 30 phút; giữ bản ứng viên chưa công bố, R1 vẫn tra được. |
| AC-06 | TC-GD-v1 và tiền nhận 352.000 đồng đã có | Đối chiếu tác động R2 theo QP-GD-v1 | Tính thử 385.000 đồng, chênh +5.000; chờ chấp nhận tiền riêng, không sửa hai chứng từ nhận cũ. |

Nhánh biên AC-05 không được “sửa nhanh” bằng cách tự chọn một giường. Đầu ra đối chiếu ghi hai phiên bản xung đột, khoảng 13:30–14:00 và DC-GD-01 để người có quyền xử lý dữ liệu; không xác nhận hiện trạng hoặc phát sinh chỉ dẫn xếp giường.

## 7. Từ lịch sử đến viện phí: chỉ đối chiếu trên quy tắc được khai báo

### 7.1. Không đồng nhất thời gian lịch sử với thời gian tính tiền

Lịch sử cung cấp căn cứ thời đoạn. Việc có tính tiền, đơn vị tính, cắt ngày, làm tròn, bên chịu và loại trừ phụ thuộc quy tắc tài chính đã được xác định riêng. Tên khoa hoặc mã giường không đủ để suy ra quyền lợi bảo hiểm.

**Chỉ trong ví dụ này**, áp dụng bộ quy tắc mô phỏng `QP-GD-v1`:

- Dùng đúng số phút trong các khoảng, quy đổi thành giờ bằng số phút chia 60.
- Không làm tròn lên ngày hoặc block giờ; không có thuế, giảm giá, phụ thu hay khoản loại trừ trong phép tính này.
- Đơn giá giả lập: `G-A11` là 20.000 đồng/giờ; `G-A21` là 30.000 đồng/giờ; `G-B11` là 40.000 đồng/giờ.
- Phân bổ đã được cho sẵn trong đề: người bệnh giả lập chịu 40%, bên chi trả bảo hiểm giả lập chịu 60% cho toàn bộ ba dòng này. Đây **không phải tỷ lệ quyền lợi hoặc mức giá thực tế**.
- Phân bổ trách nhiệm trả tiền, tiền đã nhận và công nợ là ba lớp riêng.

### 7.2. Đối chiếu hai phiên bản

| Mã giường | Số giờ R1 | Thành tiền R1 | Số giờ R2 | Thành tiền R2 | Chênh lệch |
|---|---:|---:|---:|---:|---:|
| `G-A11` | 4 | 80.000 | 4 | 80.000 | 0 |
| `G-A21` | 2 | 60.000 | 1,5 | 45.000 | -15.000 |
| `G-B11` | 6 | 240.000 | 6,5 | 260.000 | +20.000 |
| **Tổng, đồng** | **12** | **380.000** | **12** | **385.000** | **+5.000** |

| Bên chịu giả lập | Theo `TC-GD-v1`, dùng R1 | Theo `TC-GD-v2`, dùng R2 | Điều chỉnh trách nhiệm |
|---|---:|---:|---:|
| Người bệnh, 40% | 152.000 | 154.000 | +2.000 |
| Bên bảo hiểm, 60% | 228.000 | 231.000 | +3.000 |
| **Tổng, đồng** | **380.000** | **385.000** | **+5.000** |

Đã có phiếu thu giả lập từ người bệnh 152.000 đồng và chứng từ nhận từ bên bảo hiểm 200.000 đồng theo bản v1. Sau khi chấp nhận bản đối chiếu v2, chưa có khoản thu mới:

```text
Tiền đã nhận và giữ nguyên chứng từ: 152.000 + 200.000 = 352.000 đồng
Còn phải thu người bệnh:            154.000 - 152.000 =   2.000 đồng
Còn phải thu bên bảo hiểm:          231.000 - 200.000 =  31.000 đồng
Tổng công nợ:                        2.000 + 31.000 =  33.000 đồng
Kiểm tra:                           352.000 + 33.000 = 385.000 đồng
```

Bản lịch sử R2 không tự thu 5.000 đồng, không biến 3.000 đồng phân bổ thêm thành tiền bảo hiểm đã trả và không tự chuyển công nợ từ bên này sang bên kia.

### 7.3. Dấu vết đối chiếu tài chính

Bản v2 giữ liên kết `supersedes=TC-GD-v1`, `history_revision=R2`, `policy_version=QP-GD-v1`, danh sách phiên bản dòng nguồn, số tiền cũ, số tiền mới, chênh lệch và tài khoản chấp nhận. Nếu chưa được phép chấp nhận tác động tài chính, đánh dấu `PENDING_RECONCILIATION`; không trình bày tổng tiền tính thử là tổng đã xác nhận.

Đối với đầu ra đã chốt, dùng chứng từ điều chỉnh theo thiết kế nghiệp vụ được phê duyệt, không sửa số tiền trên phiếu thu cũ. Bài này chỉ mô hình hóa tham chiếu và quan hệ điều chỉnh, không hướng dẫn phát hành hóa đơn hoặc xác định nghĩa vụ pháp lý.

Một phép so sánh trước/sau phải dùng cùng bộ quy tắc nếu mục tiêu là đo tác động riêng của ranh giới lịch sử. Nếu đơn giá hoặc tỷ lệ bên chịu cũng thay đổi, cần tách các nguyên nhân hoặc ít nhất ghi rõ phép so sánh đang chứa nhiều tác động; không gán toàn bộ chênh lệch cho việc sửa thời điểm.

## 8. Ngoại lệ tại ranh giới với các nghiệp vụ khác

| Tình huống giả lập | Cách thể hiện trong lịch sử và đối chiếu | Điều phải tránh |
|---|---|---|
| `EVT-GD-DC-01` được gửi lại, nội dung giống hệt | Nhận diện cùng khóa nguồn và cùng nội dung; trả tham chiếu kết quả đã có | Tạo R3 và thêm phí chỉ vì mạng gửi lặp |
| Cùng khóa nguồn nhưng mốc 13:30 đổi thành 13:20 | Giữ vết xung đột; cần nguồn và đề xuất phiên bản rõ ràng | Âm thầm thay nội dung sự kiện đã ghi nhận |
| Thiếu mã buồng hoặc quan hệ danh mục không khớp | Giữ bản nháp hoặc cờ chưa đủ dữ kiện; không đưa vào đầu ra đã chấp nhận | Tự đoán buồng từ tên giường |
| Hai phân đoạn có khoảng chồng lấn | Nêu cả dòng, phiên bản, khoảng và nguồn mâu thuẫn để đối chiếu | Tự chọn dòng đến sau là đúng |
| Có hồ sơ `NB-GD-072` nghi trùng với `NB-GD-071` | Liên kết vụ việc đối chiếu định danh; giữ lượt và lịch sử gốc trong lúc chờ | Gộp hồ sơ vì hai dòng cùng giường hoặc cùng tên |
| Có lịch hẹn gửi trùng | Xử lý định danh lịch hẹn riêng; chỉ liên kết nếu có căn cứ | Dùng lịch hẹn lặp để tạo thêm lượt hoặc phân đoạn giường |
| Hủy một dịch vụ đã thu tiền | Liên kết dòng hủy, dòng điều chỉnh và chứng từ hoàn tiền riêng nếu đã được phê duyệt | Xóa khoảng giường để làm tổng tiền giảm |
| Kết quả được đính chính v1 thành v2 | Giữ chuỗi phiên bản kết quả và chỉ định gốc; sửa metadata vị trí chỉ khi có căn cứ riêng | Chép kết quả sang chỉ định mới hoặc đổi phiên bản kết quả do đổi khoa |

**Minh họa dịch vụ bị hủy:** dòng `DV-GD-50` giá giả lập 50.000 đồng, người bệnh chịu toàn bộ, đã có phiếu thu riêng `PT-GD-50`. Bộ chứng từ học tập cấp sẵn quyết định hủy và cho hoàn đủ 50.000 đồng, kèm phiếu hoàn `PH-GD-50` đã ghi nhận. Tiền ròng của riêng nhánh dịch vụ này là `50.000 - 50.000 = 0`; dòng gốc, dòng đảo và hai chứng từ vẫn truy được. Nhánh này **độc lập**, không nằm trong tổng 380.000/385.000 đồng của tiền giường và không được cộng thêm lần nữa. Không suy điều kiện hủy hoặc hoàn từ lịch sử giường.

Nếu sau đối chiếu và phê duyệt có gộp hồ sơ trùng, cần giữ ánh xạ mã cũ, mã đích, người duyệt và mốc hiệu lực của quyết định định danh. Liên kết đó không được làm biến mất phiên bản lịch sử hoặc khiến người chưa được phép tự nhiên đọc được toàn bộ lượt của cả hai hồ sơ. Nội dung bài không đưa ra tiêu chí quyết định hai hồ sơ là cùng một người.

## 9. Phân quyền và dấu vết sử dụng

Lịch sử vị trí gắn với lượt có thể tiết lộ hành trình của một người trong cơ sở. Quyền xem không nên được suy đơn giản từ việc “đã từng thuộc khoa này”. Trong mô hình giả lập, kiểm tra đồng thời vai trò, cơ sở, phạm vi lượt, mục đích sử dụng và quyền trên phiên bản cần tra cứu.

| Vai trò giả lập | Được làm trong phạm vi cấp quyền | Giới hạn |
|---|---|---|
| Nhân sự nhập metadata | Nhập đề xuất, xem các trường cần đối chiếu của lượt được giao | Không tự chấp nhận điều chỉnh hồi tố ngoài quyền |
| Người rà soát dữ liệu | So sánh trước/sau, xem nguồn mô phỏng, chấp nhận bản ứng viên phù hợp phạm vi | Không sửa chứng từ tiền hoặc nội dung kết quả bằng quyền lịch sử giường |
| Nhân sự đối chiếu viện phí | Xem mã lượt, thời đoạn cần tính, dòng tiền và phiên bản quy tắc liên quan | Không cần mở nội dung kết quả hoặc toàn bộ hồ sơ |
| Người kiểm tra dấu vết | Đọc chuỗi phiên bản, lý do, chủ thể và thời điểm theo nhiệm vụ | Không có quyền sửa chỉ vì được xem nhật ký |
| Tài khoản báo cáo tổng hợp | Đọc số liệu đã giảm định danh theo phạm vi | Không xuất danh sách hành trình cá nhân nếu không được cấp quyền |

Các vai trò này là phân công học tập, không phải quy định nhân sự bắt buộc. Một mô hình có thể yêu cầu người nhập khác người chấp nhận với điều chỉnh nhạy cảm; phải ghi rõ quy tắc đó trong cấu hình nghiệp vụ thay vì suy từ tên chức danh.

Nhật ký nên lưu chủ thể, vai trò hiệu lực, hành động đọc/sửa/xuất, đối tượng và phiên bản, mốc thời gian, mục đích hoặc mã vụ việc, kết quả cho phép/từ chối và mã tương quan. Nhật ký không cần chép nội dung kết quả hoặc dữ liệu nhận dạng thật. Truy cập hoặc xuất bản cũ vẫn cần kiểm tra quyền hiện hành; khả năng tái hiện lịch sử dữ liệu không có nghĩa khôi phục quyền truy cập đã bị thu hồi.

## 10. Màn hình tra cứu và báo cáo cần giữ những gì?

Màn hình một lượt nên cho thấy:

- Bản lịch sử đang xem, trạng thái chấp nhận, múi giờ và mốc chốt dữ liệu.
- Các khoảng theo thứ tự hiệu lực, bộ mã vị trí và phiên bản danh mục.
- Điểm đã đính chính, liên kết bản cũ, lý do và nguồn; không chỉ tô màu mà thiếu giải thích.
- Cờ khoảng thiếu, chồng lấn hoặc thiếu độ chính xác; không che cờ bằng cách tự nối dòng.
- Bản đối chiếu tài chính đang dùng lịch sử nào, bản nào đã cũ, có chênh lệch đang chờ chấp nhận hay không.

Bộ lọc “khoa” cần ghi rõ lọc theo khoa của **phân đoạn lịch sử** hay khoa của một đối tượng khác. Một lượt xuất hiện ở hai nhóm khoa không có nghĩa có hai người bệnh; báo cáo đếm lượt toàn cơ sở cần quy tắc khử trùng và mẫu số được khai báo. Tổng số phân đoạn cũng không phải số lượt hoặc số người bệnh.

Đầu ra tối thiểu để tái hiện gồm `report_id`, `history_revision`, `generated_at`, `data_cutoff`, `timezone`, phiên bản danh mục, bộ lọc và phiên bản quy tắc tổng hợp. Báo cáo tiền thêm phiên bản đơn giá và phân bổ bên chịu. Tất cả tham chiếu cần trỏ đến bản cụ thể, không chỉ một liên kết “mới nhất” có thể thay đổi sau này.

Chỉ số giám sát chất lượng dữ liệu phù hợp gồm số khoảng chồng lấn, tổng phút chưa có căn cứ trong cửa sổ đã cho, số đề xuất hồi tố, số bản đối chiếu tiền đang dùng bản lịch sử cũ và số lần gửi lặp đã được loại trùng. Không dùng các chỉ số này để suy ra hiệu quả điều trị hoặc đưa khuyến nghị xếp giường.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ cập nhật current_bed_id rồi bỏ các dòng trước | Không còn căn cứ giải thích báo cáo dùng R1 hoặc ranh giới cũ | Lưu phân đoạn có phiên bản và danh sách thành viên; G-A21 trong R1 vẫn tra được sau khi có R2. |
| Đổi recorded_at thành 13:30 ngày 16/04 khi nhập lúc 09:10 ngày 17/04 | Trộn thời gian hiệu lực với ghi nhận, làm sai cách nhìn “đã biết tại thời điểm X” | Giữ recorded_at=09:10 ngày 17; valid_from=13:30 ngày 16 và approved_at=09:15 ngày 17. |
| Chỉ sửa mốc đầu LS-03, không sửa mốc cuối LS-02 | Hai dòng hợp lệ riêng nhưng chồng lấn 30 phút; có thể tính trùng | Rà toàn chuỗi và chấp nhận cả hai dòng v2 trong DC-GD-01, không công bố một nửa thay đổi. |
| Cộng LS-02/v1 với LS-02/v2 vì đều còn trong kho lịch sử | Bản cũ được giữ để truy nguyên bị tính như phát sinh mới | Chọn thành viên của đúng R1 hoặc R2 trước khi tổng hợp; không xóa bản v1 để chữa phép cộng sai. |
| Cùng khóa nguồn nhưng khác nội dung vẫn bị bỏ qua như bản gửi lặp | Mất một xung đột đính chính cần làm rõ | So cả khóa và nội dung; khác 13:30 với 13:20 phải giữ vết xung đột, không tự tạo bản đúng. |
| Suy rằng tăng phân bổ bảo hiểm 3.000 đồng là đã thu thêm 3.000 | Nhầm trách nhiệm trả với giao dịch nhận, khiến công nợ thiếu | Giữ tiền nhận bảo hiểm 200.000; trách nhiệm mới 231.000 nên còn phải thu 31.000 đồng. |
| Cho mở R1 vì tài khoản từng được xem lượt ở quá khứ | Bỏ qua quyền hiện hành sau thu hồi; lộ lịch sử hành trình | Kiểm tra lại quyền lúc đọc hoặc xuất, từ chối nếu đã thu hồi và ghi nhật ký không kèm nội dung bị từ chối. |

## Bài thực hành

Bốn bài độc lập; không dùng kết quả bài trước làm dữ kiện cho bài sau. Chỉ sử dụng dữ liệu giả lập, không cần hồ sơ hoặc hệ thống y tế thật.

### Bài 1. Phân biệt hai trục thời gian

R1 được chấp nhận lúc 20:05 ngày 16/04/2030; theo R1, lúc 13:45 ngày đó thuộc G-A21. Đề xuất R2 ghi nhận lúc 09:10 ngày 17/04, chấp nhận lúc 09:15; theo R2 cùng mốc 13:45 thuộc G-B11. Mọi mốc dùng UTC+07:00. Tại 09:12 ngày 17/04, một báo cáo cần tái hiện bản đã được chấp nhận ở thời điểm đó cho mốc hiệu lực 13:45 ngày 16/04. Nêu bản lịch sử và mã giường trả về; so sánh với báo cáo tạo lúc 09:20 chọn bản mới nhất đã chấp nhận. Đầu ra là hai dòng gồm mốc tra cứu, bản và mã giường, kèm lý do.

### Bài 2. Phát hiện lỗi sửa một nửa

Một bản ứng viên cho cùng lượt giữ LS-02/v1 là [12:00,14:00) và dùng LS-03/v2 là [13:30,20:00), cùng ngày và múi giờ. Căn cứ đính chính giả lập đã cho yêu cầu ranh giới chung là 13:30. Chỉ ra khoảng mâu thuẫn, số phút trùng và lý do không thể chỉ kiểm tra trường của từng dòng độc lập. Đầu ra gồm mô tả lỗi, trạng thái chưa công bố của bản ứng viên và cặp khoảng nhất quán cần có trong bản sửa được rà soát.

### Bài 3. Đối chiếu trách nhiệm và dòng tiền

Đơn giá giả lập A11/A21/B11 lần lượt 20.000/30.000/40.000 đồng mỗi giờ, tính phút thực chia 60, không làm tròn. Số giờ R1 lần lượt 4/2/6; R2 lần lượt 4/1,5/6,5. Người bệnh chịu 40%, bảo hiểm giả lập 60% toàn bộ; đã nhận tương ứng 152.000 và 200.000 đồng, chưa có thu mới. Dùng đúng các quy tắc QP-GD-v1 này, lập bảng tiền từng giường trước/sau, chênh từng bên chịu và công nợ sau điều chỉnh. Giải thích vì sao tổng giờ không đổi mà tiền tăng, và vì sao chưa thể đánh dấu phần tăng là đã thu. Không cộng nhánh hủy DV-GD-50 độc lập vào bài này.

### Bài 4. Biên tập yêu cầu báo cáo

Đầu ra đối chiếu của NT-GD-071 có thể dùng R1 hoặc R2, danh mục DM-GD-v1 và quy tắc tiền QP-GD-v1. Tài khoản USER-GD-FIN chỉ cần đối chiếu thời đoạn và dòng tiền; quyền xem lượt bị thu hồi lúc 10:00 ngày 17/04/2030, sau đó tài khoản yêu cầu mở R1 lúc 10:05. Viết năm nhóm thông tin bắt buộc trên bản xuất để phân biệt R1 với R2, nêu hai loại trường không cần đưa cho vai trò này và một tiêu chí Given–When–Then cho yêu cầu lúc 10:05. Tiêu chí phải nêu cả kết quả đọc và dấu vết từ chối; không dùng quyền đã từng có để cho phép lại.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** lúc 09:12 ngày 17/04 trả R1, G-A21; lúc 09:20 chọn mới nhất đã chấp nhận thì trả R2, G-B11. Cả hai cùng tra mốc hiệu lực 13:45 ngày 16/04, nhưng mốc chấp nhận R2 là 09:15 nên chưa thể xuất hiện trong cách nhìn lúc 09:12. Giờ xuất và giờ hiệu lực không được đổi chỗ.
2. **Bài 2:** khoảng [13:30,14:00) trùng 30 phút. Mỗi dòng đều có đầu nhỏ hơn cuối nhưng cặp dòng không nhất quán; giữ ứng viên chưa công bố. Theo căn cứ đã cho, bộ sửa cần LS-02/v2=[12:00,13:30) và LS-03/v2=[13:30,20:00), cùng đợt DC-GD-01 sau rà soát; không tự suy ra vị trí thực tế từ mâu thuẫn.
3. **Bài 3:** A11: 80.000 → 80.000, chênh 0; A21: 60.000 → 45.000, chênh -15.000; B11: 240.000 → 260.000, chênh +20.000. Tổng 380.000 → 385.000, tăng 5.000. Người bệnh 152.000 → 154.000, tăng 2.000; bảo hiểm 228.000 → 231.000, tăng 3.000. Công nợ mới tương ứng 154.000−152.000=2.000 và 231.000−200.000=31.000, tổng 33.000; kiểm tra 352.000+33.000=385.000 đồng. Nửa giờ chuyển nhóm đơn giá cao hơn trong dữ liệu nên tổng giờ bằng nhau nhưng tiền khác nhau. Trách nhiệm tăng không phải giao dịch thu; chứng từ cũ giữ nguyên.
4. **Bài 4:** năm nhóm có thể là (1) report_id và mã lượt, (2) history_revision kèm danh sách phiên bản nguồn, (3) mốc chấp nhận, data_cutoff và generated_at, (4) timezone cùng cửa sổ/bộ lọc, (5) DM-GD-v1 và QP-GD-v1. Hai loại trường không cần là nội dung kết quả và giấy tờ nhận dạng thật vì không phục vụ phép đối chiếu. Given quyền lượt đã bị thu hồi lúc 10:00, When USER-GD-FIN xin đọc R1 lúc 10:05, Then từ chối trả nội dung, ghi chủ thể, đối tượng R1, thời điểm, hành động đọc và kết quả từ chối theo phạm vi nhật ký. Quyền đọc bản cũ được kiểm tra tại lúc yêu cầu, không chỉ tại lúc tạo R1.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao NB-GD-071, NT-GD-071 và LS-01 không thể thay thế nhau làm khóa của một báo cáo lịch sử?
2. Dòng LS-02/v1 bị thay trong R2 có phải bị xóa khỏi mọi cách nhìn không? Vì sao?
3. Một khoảng thiếu trong lịch sử có đủ căn cứ kết luận phí bằng 0 hoặc giường đang trống không?
4. Vì sao chỉ lưu generated_at chưa đủ tái hiện một báo cáo đã xuất?
5. Cùng khóa nguồn nhưng nội dung khác nhau có được coi là lần gửi lặp an toàn không?
6. Nhật ký ai đã đọc dữ liệu khác gì dấu vết vì sao dữ liệu có phiên bản mới? Hai loại này có thay thế nhau không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. NB là hồ sơ liên kết nhiều lượt, NT là một lượt, LS là một phân đoạn trong lượt và còn có phiên bản. Đổi lẫn khóa làm sai phạm vi đếm và không xác định được khoảng hoặc bản đang tra.
2. Không. LS-02/v1 không thuộc R2 nhưng vẫn là thành viên R1, cần để tái hiện báo cáo cũ; trạng thái bị thay không đồng nghĩa xóa dấu vết.
3. Không. Khoảng thiếu chỉ cho biết thiếu căn cứ dữ liệu trong cửa sổ đã cho; trạng thái thực tế, phí và trách nhiệm chi trả cần nguồn và quy tắc riêng.
4. generated_at chỉ là giờ tạo đầu ra, không chỉ rõ history_revision, mốc chốt hay quy tắc. Cùng giờ xuất vẫn có thể chọn R1 hoặc R2 và nhận hai kết quả khác nhau.
5. Không. Khóa giống nhưng nội dung khác là xung đột cần giữ vết và đối chiếu; nếu âm thầm bỏ qua hoặc ghi đè sẽ mất căn cứ giải thích điều chỉnh.
6. Nhật ký sử dụng ghi chủ thể, hành động đọc/xuất và kết quả quyền; dấu vết nguồn gốc giải thích nguồn, hoạt động và người tạo/sửa một phiên bản. Chúng bổ sung nhau, không dùng dấu vết sửa để thay nhật ký đọc hoặc ngược lại.

</details>

## Checklist trước khi xuất bản

- [ ] Tách mã hồ sơ, lịch hẹn, lượt, phân đoạn, chỉ định và phiên bản kết quả; không dùng một mã thay tất cả.
- [ ] Mỗi phân đoạn chỉ rõ khoảng hiệu lực, múi giờ, mốc ghi nhận và mốc chấp nhận; không tráo các mốc.
- [ ] Khóa giường/buồng/khoa khớp DM-GD-v1; bản cũ vẫn đọc được quan hệ và nhãn đã dùng.
- [ ] Chỉ tổng hợp thành viên của một history_revision; R2 giữ LS-01/v1 và dùng đúng hai dòng v2.
- [ ] Kiểm thử biên đúng 13:30 chỉ trả một phân đoạn theo quy ước nửa kín; không gán quy ước này thành yêu cầu bắt buộc của chuẩn trao đổi.
- [ ] Ca sửa một nửa phải báo chồng lấn 30 phút; khoảng thiếu được nêu rõ, không tự lấp hoặc suy ra trạng thái giường.
- [ ] Lần gửi lại cùng khóa và nội dung không tăng dòng lịch sử hoặc phí; cùng khóa khác nội dung được giữ để đối chiếu.
- [ ] Tái hiện lúc 09:12 trả R1 và lúc 09:20 chọn mới nhất trả R2; các bản đã dùng cho đầu ra không bị ghi đè.
- [ ] Đối chiếu tiền R2 ra 385.000, nhận 352.000, công nợ 33.000 đồng; tách trách nhiệm 154.000/231.000 và trạng thái chấp nhận tiền riêng.
- [ ] Nhánh hủy dịch vụ 50.000 hoàn đủ có chứng từ riêng, không cộng vào tổng tiền giường và không xóa lịch sử để giảm tiền.
- [ ] Thử yêu cầu đọc R1 sau thu hồi quyền phải bị từ chối; đầu ra và nhật ký không chép nội dung kết quả hoặc nhận dạng thật không cần thiết.
- [ ] Báo cáo ghi phiên bản, cửa sổ, bộ lọc và quy tắc; không chứa chỉ dẫn chọn giường, chuyển vị trí thực tế, phân loại ưu tiên, chẩn đoán hoặc điều trị.

## Ghi nhớ

**Điểm cần giữ:** bảo toàn định danh lượt, phân đoạn theo thời gian và phiên bản sửa đổi; luôn biết đầu ra đang dùng bản nào. Thay đổi lịch sử giường không tự đổi chỉ định, kết quả, quyền truy cập, quyền lợi bảo hiểm hoặc tiền thực nhận.

## Tài liệu tham khảo

- [HL7 FHIR R4: Encounter, phần mô tả chi tiết](https://hl7.org/fhir/R4/encounter-definitions.html#Encounter.location): tra nhóm Encounter.location, tham chiếu địa điểm, trạng thái và khoảng thời gian gắn với lượt. Bài không coi một trường trạng thái Encounter là đủ để tái hiện mọi phiên bản địa điểm.
- [HL7 FHIR R4: Location](https://hl7.org/fhir/R4/location.html): tra định danh địa điểm, cấu trúc partOf và phân biệt địa điểm vật lý với tổ chức quản lý; không dùng nhãn khoa thay khóa địa điểm hoặc suy ra quyền lợi chi trả.
- [HL7 FHIR R4: Provenance, phần mô tả chi tiết](https://hl7.org/fhir/R4/provenance-definitions.html): tra occurred, recorded, target và agent để phân biệt thời điểm hoạt động/ghi nhận và truy nguồn phiên bản; Provenance không mặc nhiên thay nhật ký mọi lần đọc.
- [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tra nhật ký sử dụng dữ liệu, chủ thể, đối tượng và kết quả sự kiện liên quan kiểm soát truy cập; bổ sung cho dấu vết nguồn gốc khi mở hoặc xuất lịch sử lượt.

Các tài liệu là tham khảo cấu trúc thông tin của phiên bản R4 đã chỉ định. Mô hình history_revision, các trạng thái quản trị, khoảng nửa kín, quy trình chấp nhận dữ liệu và toàn bộ quy tắc tiền trong bài là thiết kế giả lập, không được gán thành yêu cầu bắt buộc của FHIR hoặc quy định viện phí thực tế.
