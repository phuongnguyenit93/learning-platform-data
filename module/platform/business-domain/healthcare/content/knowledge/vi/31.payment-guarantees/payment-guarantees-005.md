# Đề nghị tăng bảo lãnh khi tổng chi phí vượt số đã được duyệt

> **Trọng tâm:** Phát hiện một ảnh chụp chi phí có dấu hiệu vượt phạm vi bảo lãnh đã ghi nhận, rồi tạo **bản đề nghị xem xét nội bộ có phiên bản và bằng chứng truy vết**. Trong bài học, hoàn tất kiểm tra bản đề nghị chỉ xác nhận chất lượng dữ liệu nội bộ; không có nghĩa đã được tăng bảo lãnh, đã được thanh toán hoặc người bệnh phải trả phần chênh lệch.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt ít nhất năm đối tượng: hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả khi xác định chi phí cần rà soát.
2. Chỉ ra bằng chứng tối thiểu để một tín hiệu “vượt” trở thành bản đề nghị xem xét nội bộ, thay vì suy từ tổng viện phí trên màn hình.
3. Mô tả vòng đời bản đề nghị có kiểm tra phiên bản, phát hiện trùng và bảo toàn nguồn dữ liệu.
4. Viết điều kiện nghiệm thu cho tình huống nguồn chi phí thay đổi, hủy dịch vụ đã thu tiền, gộp hồ sơ trùng và điều chỉnh kết quả.
5. Tách riêng giới hạn đã ghi nhận, phân bổ trách nhiệm và khoản đã thực thu theo từng nguồn có thẩm quyền.

## 1. Bối cảnh và phạm vi

Bài thuộc nghiệp vụ bảo lãnh thanh toán trong vận hành cơ sở y tế. Người học đã có kiến thức BA nền tảng và chỉ tập trung vào dữ liệu, trạng thái và các điểm bàn giao đặc thù của lịch hẹn, lượt khám, chỉ định dịch vụ, kết quả và viện phí.

**Giới hạn mô phỏng:** Mọi mã và sự kiện trong bài là giả lập. Giá trị giới hạn đã được duyệt được biểu diễn bằng **tham chiếu bất định lượng** như `LIMIT-G7/v1`. Người học không giải mã, suy tính hay tự đặt giá trị cho giới hạn đó. Kết quả so sánh là dữ liệu đầu vào giả lập từ nguồn được phân quyền, không phải công thức quyền lợi do bài học xây dựng.

Bài chỉ thiết kế bản làm việc nội bộ. Không có người nhận, thông tin liên hệ, thương lượng, nộp yêu cầu ra ngoài, sửa hợp đồng, quyết định bảo lãnh thực tế, thu tiền hoặc hoàn tiền. Trạng thái bản đề nghị không được dùng để cho phép, trì hoãn hay từ chối chăm sóc. Bài không hướng dẫn chẩn đoán, điều trị, pháp lý hay quyết định tài chính.

## 2. Vì sao cần một bản đề nghị có phiên bản?

Trong một lượt khám, bảng chi phí có thể thay đổi khi phân hệ nghiệp vụ ghi nhận dịch vụ mới, sửa dòng bị trùng hoặc hủy một dịch vụ. Bản bảo lãnh đang được tham chiếu lại có thể gắn với tập dịch vụ và ảnh chụp khác. Nhìn thấy “tổng hiện tại lớn hơn số đã duyệt” chưa đủ để kết luận cần tăng bảo lãnh, vì hai bên có thể khác phạm vi, thời điểm hoặc cơ sở dữ liệu.

Bản đề nghị nội bộ trả lời bốn câu hỏi:

- **Đang rà soát việc gì?** Đúng lượt khám và đúng phạm vi chi phí nào?
- **Dựa vào đâu?** Phiên bản nguồn bảo lãnh, ảnh chụp chi phí và bằng chứng so sánh nào?
- **Điều gì đã thay đổi?** Thêm, hủy hoặc thay thế dòng nào so với ảnh chụp trước?
- **Ai đã kiểm tra dữ liệu?** Vai trò được phân quyền nào xác nhận tính đầy đủ, ở phiên bản nào?

Nó không trả lời thay nguồn có thẩm quyền rằng bảo lãnh sẽ được tăng bao nhiêu, bên nào phải trả bao nhiêu hoặc khi nào khoản tiền sẽ được chuyển.

### 2.1. Những khái niệm phải để riêng

| Khái niệm | Ý nghĩa trong mô hình học tập | Không được suy ra |
|---|---|---|
| Tổng chi phí hiện trên lượt khám | Ảnh chụp các dòng chi phí do phân hệ nguồn cung cấp | Mọi dòng đều thuộc phạm vi bảo lãnh |
| Tập chi phí được nguồn chọn để so sánh | Tập dòng đã có tham chiếu phạm vi, phiên bản và cơ sở đối chiếu | Quyền lợi thực tế của từng dịch vụ |
| Giới hạn đã ghi nhận | Tham chiếu chỉ đọc đến thông tin đã có từ nguồn được phân quyền | Tiền đã nhận hoặc hạn mức mới được bài đề nghị phê duyệt |
| Kết quả `EXCEEDS` | Nguồn so sánh giả lập xác nhận vượt đối với đúng cặp phiên bản | Tự động tăng giới hạn hoặc tự động tạo khoản thu |
| Bản đề nghị nội bộ | Tài liệu làm việc ghi lý do rà soát và bộ bằng chứng | Hồ sơ đã gửi đi, cam kết hay quyết định chấp thuận |
| Phân bổ trách nhiệm | Ảnh chụp riêng về phần của người bệnh, bên bảo lãnh và phần chưa xác định | Giá trị được tính bằng phép trừ tổng chi phí với giới hạn |
| Khoản đã thu | Bản ghi thực thu do phân hệ thu cung cấp, nếu có | Giá trị giới hạn bảo lãnh hoặc kết quả duyệt đề nghị |

Một trạng thái “đã kiểm tra dữ liệu” phải được hiển thị cùng nhãn **“nội bộ, chưa phải kết quả tăng bảo lãnh”**. Không dùng nhãn ngắn “đã duyệt” cho cả hai ý nghĩa.

## 3. Ranh giới giữa các đối tượng nghiệp vụ

| Đối tượng | Mã giả lập | Quan hệ cần giữ | Lỗi cần tránh |
|---|---|---|---|
| Hồ sơ người bệnh | `PAT-S17/v2` | Đại diện danh tính đã được đối soát; có thể có lịch sử liên kết hồ sơ trùng | Dùng họ tên làm khóa hoặc tự gộp vì giống tên |
| Lịch hẹn | `APT-S41`, `APT-S42` | Kế hoạch tiếp nhận, có thể trùng; không tự sinh hai bộ chi phí | Cộng chi phí chỉ vì có hai lịch hẹn |
| Lượt khám | `ENC-S09` | Đơn vị bối cảnh của bộ chi phí và bản đề nghị trong tình huống này | Gom nhiều lượt khám cùng người thành một bản đề nghị |
| Chỉ định dịch vụ | `ORD-S61/v1` | Định danh nhu cầu dịch vụ đã được phân hệ chuyên trách ghi nhận | Đồng nhất chỉ định với dịch vụ đã hoàn tất hoặc khoản đã thu |
| Kết quả | `RES-S61/v2` | Tham chiếu đầu ra và lịch sử phiên bản của dịch vụ | Chép nội dung lâm sàng vào bản đề nghị hoặc ghi đè kết quả cũ |
| Dòng chi phí | `CHG-S61/v2` | Gắn với sự kiện và đối tượng nghiệp vụ nguồn cụ thể | Gộp hai dòng chỉ vì cùng tên dịch vụ |
| Ảnh chụp bảo lãnh | `GUAR-G7/v1` | Tham chiếu `LIMIT-G7/v1` và phạm vi `SCOPE-K` | Sửa bản nguồn từ màn hình đề nghị |
| Bản đề nghị nội bộ | `REV-Q12/v1` | Khóa bộ bằng chứng của một lần rà soát | Dùng bản đang thay đổi như tài liệu bất biến |

Một người bệnh có thể có nhiều lịch hẹn và nhiều lượt khám. Một lượt khám có nhiều chỉ định; một chỉ định có thể có nhiều phiên bản kết quả. Bản đề nghị phải neo vào đúng **lượt khám + phạm vi + phiên bản nguồn**, không neo chỉ vào tên người bệnh hoặc lịch hẹn.

### 3.1. Khi phát hiện hồ sơ trùng

Bản đề nghị không thực hiện gộp hồ sơ. Nếu nguồn định danh báo quan hệ đang chờ xác minh, bản làm việc chuyển sang thiếu bằng chứng danh tính. Chỉ sau khi có tham chiếu đến quyết định gộp do người có thẩm quyền phê chuẩn và lịch sử mã cũ/mới, người soạn mới lập phiên bản tiếp theo với liên kết đã được xác nhận.

Lưu cả tham chiếu cũ và mới để giải thích nguồn gốc. Không chuyển mọi chi phí từ hồ sơ cũ sang hồ sơ mới chỉ vì đã có quan hệ gộp; vẫn phải kiểm tra lượt khám và tập dòng liên quan.

## 4. Bằng chứng để ghi nhận tín hiệu vượt

### 4.1. Đầu vào tối thiểu

Bản đề nghị nội bộ chỉ có cơ sở khi bộ đầu vào xác định được:

- Định danh hồ sơ và lượt khám đã đối soát.
- Ảnh chụp bảo lãnh gốc, phiên bản và tham chiếu giới hạn chỉ đọc.
- Phạm vi dùng đối chiếu cùng tham chiếu về thời điểm và cơ sở so sánh.
- Ảnh chụp chi phí và danh sách dòng có phiên bản.
- Bằng chứng so sánh chỉ rõ hai ảnh chụp đầu vào.
- Danh sách thay đổi so với ảnh chụp trước, kèm lý do nguồn đã ghi nhận.
- Trạng thái đầy đủ của nguồn và quyền truy cập của vai trò đang thao tác.

Trong bài học, `comparison_basis_ref` là tham chiếu đến cơ sở so sánh đã được nguồn xác thực. Nó không chứa điều khoản hợp đồng, tỷ lệ đồng chi trả, quy tắc khấu trừ, ngưỡng cảnh báo hay mức tăng gợi ý.

### 4.2. Ba kết quả so sánh giả lập

| Kết quả nguồn | Ý nghĩa với bộ phiên bản được chỉ rõ | Cách xử lý tài liệu nội bộ |
|---|---|---|
| `EXCEEDS` | Nguồn xác nhận tập chi phí đang đối chiếu vượt giới hạn tham chiếu | Có thể tạo bản nháp rà soát nếu bằng chứng còn đầy đủ và hiện hành |
| `WITHIN` | Nguồn không ghi nhận vượt trong bộ ảnh chụp này | Không tạo bản đề nghị tăng chỉ từ bộ dữ kiện này; giữ dấu vết đã xem xét |
| `UNKNOWN` | Không có kết luận đối chiếu đủ cơ sở | Ghi rõ thiếu dữ liệu; không diễn giải thành “chưa vượt” |

Không tự áp dụng các phép tính “tổng trừ hạn mức”, “cộng thêm một tỷ lệ dự phòng” hoặc “lấy phần chưa thu làm phần xin tăng”. Trong mô hình này, giới hạn là bất định lượng và vai trò soạn đề nghị không có quyền quyết định mức tiền.

### 4.3. Kiểm tra cùng cơ sở trước khi dùng `EXCEEDS`

Một tín hiệu hợp lệ cần gắn với đúng `patient_link_ref`, `encounter_ref`, `scope_ref`, `cost_snapshot_ref`, `guarantee_snapshot_ref` và `comparison_basis_ref`. So sánh có thể đúng với phiên bản cũ nhưng không dùng được cho phiên bản mới.

Ví dụ: `CMP-C2-G1` tham chiếu `COST-C2` và `GUAR-G7/v1`. Khi nguồn phát hành `COST-C3`, không được thay nhãn tham chiếu trong bản đề nghị rồi giữ nguyên `CMP-C2-G1`. Phải lưu bản cũ và chờ bằng chứng mới gắn với `COST-C3`.

## 5. Bộ dữ liệu và trách nhiệm nguồn

### 5.1. Các nhóm dữ liệu của bản làm việc

| Nhóm | Trường minh họa | Ai chịu trách nhiệm nội dung nguồn? | Người soạn được làm gì? |
|---|---|---|---|
| Danh tính và lượt khám | `patient_link_ref`, `encounter_ref` | Phân hệ định danh và quản lý lượt khám | Chọn tham chiếu đã xác nhận, báo thiếu hoặc xung đột |
| Bảo lãnh gốc | `guarantee_snapshot_ref`, `limit_ref`, `scope_ref` | Nguồn bảo lãnh được phân quyền | Đọc phiên bản được phép; không sửa |
| Chi phí | `cost_snapshot_ref`, `charge_version_refs` | Phân hệ viện phí | Đối chiếu tập dòng và phiên bản; không sửa số liệu nguồn |
| So sánh | `comparison_evidence_ref`, `comparison_result` | Nguồn so sánh giả lập được phân quyền | Dùng đúng bộ tham chiếu; không tự sửa kết luận |
| Lý do rà soát | `change_reason_codes`, `change_refs` | Người soạn dựa trên sự kiện đã xác nhận | Ghi giải thích nghiệp vụ, không thêm lập luận điều trị |
| Trách nhiệm các bên | `responsibility_snapshot_ref` | Nguồn phân bổ trách nhiệm được phân quyền | Hiển thị theo quyền, giữ phần chưa xác định |
| Khoản thu | `collection_snapshot_ref` | Phân hệ thu | Tham chiếu riêng; không cộng vào hay trừ khỏi giới hạn |
| Lịch sử bản làm việc | `revision`, `previous_revision`, `review_evidence_ref` | Phân hệ rà soát nội bộ | Tạo phiên bản mới, ghi vai trò và lý do thay đổi |

### 5.2. Phân bổ trách nhiệm phải có nguồn riêng

Màn hình có thể trình bày ba hàng độc lập: **phần của người bệnh**, **phần của bên bảo lãnh**, **phần chưa được nguồn xác định**. Mỗi hàng phải chỉ rõ phiên bản nguồn và trạng thái xác nhận. Nếu chỉ có giới hạn bảo lãnh mà chưa có ảnh chụp phân bổ, cả phân bổ và số phải thu tiếp theo đều là **chưa xác định**, không phải bằng không.

Trong tình huống giả lập, sử dụng `RESP-R4/v1` để biểu diễn nguồn phân bổ. Các giá trị bên trong là bất định lượng với người học. Không gán phần vượt cho người bệnh, không chia đều cho các bên và không kết luận đã thu đủ từ bản đề nghị này.

Thông tin `COLL-P8/v1` về khoản đã thu, nếu tồn tại, là một tham chiếu khác. Bản đề nghị tăng không tạo, đảo, hoàn hoặc đối trừ khoản thu. Trạng thái nghĩa vụ của một bên và trạng thái tiền đã nhận phải có nhãn riêng.

### 5.3. Dữ liệu tối thiểu cho bản rà soát

Nội dung lâm sàng, ảnh giấy tờ và toàn bộ lịch sử kết quả không phải trường mặc định của bản làm việc. Nếu cần xác định dịch vụ có kết quả sửa đổi, dùng mã dịch vụ và tham chiếu phiên bản kết quả cùng cờ ảnh hưởng do nguồn cung cấp. Vai trò rà soát không tự đọc kết quả để kết luận thay đổi chi phí hoặc quyền lợi.

## 6. Vòng đời chỉ dành cho rà soát nội bộ

Các nhãn dưới đây là quy ước thiết kế của bài, không phải trạng thái chuẩn bắt buộc của ngành hay của FHIR.

| Trạng thái | Nội dung | Điều kiện rời trạng thái |
|---|---|---|
| `DRAFT_INTERNAL` | Bản nháp đang tập hợp bằng chứng | Đủ bộ tham chiếu để kiểm tra hoặc xác định thiếu dữ kiện |
| `NEEDS_DATA` | Thiếu nguồn, sai phạm vi hoặc danh tính chưa rõ | Có bằng chứng bổ sung hợp lệ, tạo phiên bản tiếp theo |
| `READY_FOR_INTERNAL_REVIEW` | Bộ đầu vào đầy đủ và còn hiện hành | Vai trò kiểm tra nội bộ ghi nhận kết quả kiểm tra dữ liệu |
| `DATA_REVIEWED_INTERNAL` | Phiên bản này đã được kiểm tra về dữ liệu | Có nguồn mới thì không sửa bản cũ; tạo bản mới nếu cần rà soát tiếp |
| `STALE` | Bộ bằng chứng không còn hiện hành trước khi hoàn tất kiểm tra | Lập bản tiếp theo với bộ nguồn mới hoặc khép lại có lý do |
| `SUPERSEDED` | Đã có bản kế tiếp thay thế | Giữ để truy vết, không sửa nội dung đã khóa |
| `CLOSED_INTERNAL` | Kết thúc việc chuẩn bị nội bộ theo lý do được ghi | Không có chuyển trạng thái tự động sang bảo lãnh hoặc thanh toán |

`STALE` nói về độ hiện hành; `SUPERSEDED` nói về quan hệ thay thế. Một bản đã được kiểm tra trên dữ liệu cũ vẫn phải giữ được bằng chứng rằng lần kiểm tra ấy đã xảy ra. Nếu có phiên bản mới thay thế, bổ sung sự kiện thay thế thay vì xóa lịch sử kiểm tra.

```mermaid
flowchart TD
    A["Tín hiệu so sánh giả lập"] --> B{"Đúng định danh và cùng bộ nguồn?"}
    B -- "Không rõ" --> C["NEEDS_DATA: ghi thiếu bằng chứng"]
    B -- "Có" --> D{"Nguồn đầy đủ và còn hiện hành?"}
    D -- "Không" --> C
    D -- "Có" --> M{"Kết quả nguồn là gì?"}
    M -- "UNKNOWN" --> C
    M -- "WITHIN" --> E["Lưu kết quả rà soát, không lập đề nghị tăng"]
    M -- "EXCEEDS" --> F["DRAFT_INTERNAL: khóa bộ tham chiếu"]
    F --> G["READY_FOR_INTERNAL_REVIEW"]
    G --> H{"Nguồn thay đổi trước khi kiểm tra xong?"}
    H -- "Có" --> I["STALE: giữ bản cũ"]
    I --> J["Tạo bản kế tiếp với bằng chứng mới"]
    J --> B
    H -- "Không, vai trò còn quyền và kiểm tra đạt" --> K["DATA_REVIEWED_INTERNAL"]
    K --> L["Giữ bản nội bộ và lịch sử"]
    G -- "Mất quyền hoặc còn thiếu dữ liệu" --> C
```

Sơ đồ kết thúc tại tài liệu nội bộ. Không có bước gửi ra ngoài, chấp thuận tăng, thu tiền hoặc điều khiển lịch/chỉ định/cấp phát. Ngay cả `CLOSED_INTERNAL` cũng không làm thay đổi các phân hệ đó.

## 7. Quy trình chuẩn bị bản đề nghị

### Bước 1. Tiếp nhận tín hiệu và xác định phạm vi

Nhận tham chiếu so sánh từ nguồn giả lập. Đối chiếu đúng người bệnh, lượt khám và phạm vi. Nếu màn hình chỉ có một tổng chi phí nhưng không có tập dòng và bằng chứng so sánh, ghi thiếu dữ kiện. Không dùng nhận xét tự do “có vẻ vượt nhiều” làm bằng chứng.

### Bước 2. Đóng băng bộ đầu vào

Tạo bản nháp gắn với phiên bản nguồn cụ thể. Lưu thời điểm ghi nhận, vai trò lập, trạng thái đầy đủ và các tham chiếu. Dùng bản chụp ổn định hoặc liên kết có phiên bản; liên kết “bản mới nhất” đơn thuần không đủ để tái hiện sau này.

### Bước 3. Giải thích thay đổi nghiệp vụ

Ghi lý do như `NEW_SOURCE_CHARGE`, `SOURCE_CANCELLATION` hoặc `SOURCE_CORRECTION`, kèm mã sự kiện. Tách dòng chi phí đã ghi nhận khỏi thông tin dự kiến. Nếu nguồn chỉ mới ghi nhận dự kiến, bản đề nghị phải giữ nhãn đó, không đổi thành chi phí đã thực hiện.

Không tự tạo chỉ định để làm khớp chi phí. Không sửa nội dung kết quả để giải thích nhu cầu tăng. Lý do trong bản đề nghị là lý do **dữ liệu cần rà soát**, không phải biện minh chuyên môn cho dịch vụ.

### Bước 4. Kiểm tra trùng và đủ bằng chứng

Khóa kiểm tra trùng trong mô hình là bộ `encounter_ref + scope_ref + guarantee_snapshot_ref + cost_snapshot_ref + comparison_evidence_ref`. Hai tín hiệu lặp lại có cùng bộ này chỉ trỏ tới một bản nháp đang có. Tín hiệu khác bộ nguồn tạo nhu cầu đánh giá phiên bản mới, không bị loại chỉ vì cùng lượt khám.

Khóa này phục vụ chống lặp bản làm việc, không dùng để gộp người bệnh, gộp chỉ định hay xóa dòng viện phí.

### Bước 5. Kiểm tra độc lập về dữ liệu

Vai trò kiểm tra nội bộ xác nhận đủ tham chiếu, nguồn còn hiện hành, lý do khớp sự kiện và dữ liệu được xem đúng quyền. Kết quả là bằng chứng kiểm tra cho phiên bản cụ thể. Quy ước mô phỏng tách người lập và người kiểm tra để dễ truy trách nhiệm; đây không phải quy tắc phê duyệt hợp đồng.

Nếu bộ nguồn đổi ngay trong lúc kiểm tra, không ghi kết quả như thể đã xem bản mới. Phiên bản cũ được đánh dấu không còn hiện hành; phiên bản tiếp theo phải có lượt kiểm tra riêng.

### Bước 6. Lưu bản nội bộ và kết thúc phạm vi bài

Giữ nội dung đã khóa cùng lịch sử thay thế. Màn hình chỉ có hành động lưu bản làm việc, ghi thiếu dữ kiện và ghi kết quả kiểm tra. Không có chức năng liên hệ, thương lượng, nộp hồ sơ, tự cập nhật giới hạn hoặc tự tạo giao dịch tiền.

## 8. Sản phẩm mẫu: bộ chi phí thay đổi trong khi rà soát

### 8.1. Dữ kiện ban đầu

Cơ sở y tế giả lập `CS-SIM` có bộ dữ liệu sau. `T1` đến `T6` chỉ biểu diễn thứ tự sự kiện, không phải lịch hẹn hay hạn phản hồi thực tế.

| Dữ kiện | Giá trị mô phỏng |
|---|---|
| Hồ sơ đã đối soát | `PAT-S17/v2` |
| Lượt khám | `ENC-S09` |
| Hai lịch hẹn có dấu hiệu trùng | `APT-S41`, `APT-S42`; không phải hai lượt khám |
| Nguồn bảo lãnh chỉ đọc | `GUAR-G7/v1`, có `limit_ref = LIMIT-G7/v1` |
| Phạm vi và cơ sở đối chiếu | `SCOPE-K`, `BASIS-K/v1`; nội dung giới hạn không được giải mã |
| Ảnh chụp chi phí ban đầu | `COST-C1` |
| Kết quả ban đầu | `CMP-C1-G1` trả `WITHIN` đối với `COST-C1` và `GUAR-G7/v1` |
| Ảnh chụp chi phí tiếp theo | `COST-C2`, gồm tập dòng nguồn mới đã có phiên bản |
| Tín hiệu vượt | `CMP-C2-G1` trả `EXCEEDS` đối với `COST-C2` và `GUAR-G7/v1` |
| Phân bổ trách nhiệm | `RESP-R4/v1`, tham chiếu riêng, không suy từ kết quả vượt |
| Khoản đã thu | Có tham chiếu `COLL-P8/v1`; số tiền không hiển thị trong bài |

Không có số tiền đề nghị tăng, công thức phân chia trách nhiệm hoặc cam kết trả tiền trong bộ dữ liệu. Người học chỉ tổ chức bằng chứng nội bộ.

### 8.2. Dòng sự kiện và sản phẩm cần có

| Mốc | Sự kiện được nguồn ghi nhận | Cách phản ánh trong bản làm việc |
|---|---|---|
| `T1` | `CMP-C1-G1 = WITHIN` | Lưu dấu vết đối chiếu ban đầu; không tạo đề nghị tăng từ ảnh chụp này |
| `T2` | Có `COST-C2` và `CMP-C2-G1 = EXCEEDS` | Tạo `REV-Q12/v1` ở `DRAFT_INTERNAL`, gắn đúng bộ nguồn C2/G1 |
| `T3` | Tín hiệu C2/G1 được nhận lại | Trỏ về `REV-Q12/v1`, không tạo đề nghị thứ hai |
| `T4` | Nguồn viện phí ghi dịch vụ `ORD-S62/v1` bị hủy; phát hành `COST-C3` | `REV-Q12/v1` chuyển `STALE`; không sửa nội dung C2 thành C3 |
| `T5` | Có `CMP-C3-G1 = UNKNOWN` vì bộ dữ liệu nguồn chưa đầy đủ | Tạo `REV-Q12/v2` kế tiếp ở `NEEDS_DATA`; liên kết thay thế v1, không giữ kết luận vượt của C2 |
| `T6` | Nguồn hoàn chỉnh bộ C3 và phát hành `CMP-C3-G1B = EXCEEDS` | Tạo `REV-Q12/v3` khóa bộ bằng chứng mới; đưa kiểm tra nội bộ khi đủ điều kiện |

Sau `T6`, nếu vai trò kiểm tra xác nhận dữ liệu của v3 đầy đủ và nguồn chưa đổi, v3 đạt `DATA_REVIEWED_INTERNAL`. `GUAR-G7/v1`, `LIMIT-G7/v1`, `RESP-R4/v1` và `COLL-P8/v1` vẫn giữ nguyên theo nguồn của chúng. Không có bảo lãnh mới hay khoản tiền mới phát sinh từ sự kiện này.

### 8.3. Hủy dịch vụ đã thu tiền

Giả sử nguồn cho biết dòng liên quan `ORD-S62/v1` từng có liên kết tới bản ghi thu trong `COLL-P8/v1`. Việc hủy dịch vụ và việc xử lý khoản đã thu là hai chuỗi sự kiện khác nhau:

- Bản đề nghị chỉ ghi tham chiếu hủy và ảnh chụp chi phí mới.
- Trạng thái xử lý hoàn của phân hệ nguồn được tham chiếu riêng nếu vai trò được phép xem; chưa có bằng chứng hoàn thì giữ “chưa có xác nhận hoàn”.
- Không gọi khoản hủy là khoản đã hoàn; không xóa bản ghi thu để làm tổng nhìn có vẻ khớp.
- Bản đề nghị không thực hiện hoàn, không hướng dẫn số phải hoàn và không tự chuyển phần đó thành trách nhiệm của bên khác.

Nhánh này giải thích vì sao `EXCEEDS` không thể dùng như bằng chứng về dòng tiền.

### 8.4. Điểm thiết kế và điều kiện nghiệm thu

1. Khi mở v1, vẫn thấy đúng `COST-C2` và `CMP-C2-G1` cùng lịch sử mất tính hiện hành, dù v3 đang là bản mới nhất.
2. Khi nhận lại tín hiệu tại `T3`, chỉ có một bản cho cùng khóa nguồn C2/G1.
3. Khi C3 xuất hiện, v1 không thể hoàn tất kiểm tra dựa trên nhãn “hiện hành” cũ.
4. Tại `T5`, `UNKNOWN` được trình bày là thiếu cơ sở, không biến thành `WITHIN` hoặc tiếp tục dùng `EXCEEDS` cũ.
5. Khi v3 đã kiểm tra dữ liệu, giao diện vẫn ghi “nội bộ, chưa phải kết quả tăng bảo lãnh”.
6. Hai lịch hẹn trùng không sinh thêm lượt khám hoặc dòng chi phí trong bản đề nghị.
7. Không có thay đổi đối với nguồn bảo lãnh, phân bổ trách nhiệm, khoản thu hay trạng thái chăm sóc.

### 8.5. Vì sao chọn các điểm thiết kế này?

- **Khóa bộ nguồn theo phiên bản:** mỗi kết luận chỉ có nghĩa với đúng bộ C2/G1 hoặc C3/G1B. Giữ bản cũ giúp tái hiện việc đã xem xét tại thời điểm đó, thay vì làm lịch sử v1 trông như từng dùng C3.
- **Chống lặp theo bộ bằng chứng:** cùng lượt khám vẫn có thay đổi hợp lệ theo thời gian. Khóa chỉ theo lượt khám sẽ chặn v3 cần thiết; bỏ khóa sẽ tạo hai v1 từ sự kiện lặp tại `T3`.
- **Kiểm tra dữ liệu tách khỏi quyền lợi và dòng tiền:** v3 đạt chất lượng dữ liệu không bổ sung bằng chứng nào về giới hạn mới, trách nhiệm các bên hay hoàn tiền. Giữ các tham chiếu riêng tránh một trạng thái tài liệu bị hiểu thành quyết định của nguồn khác.
- **Kiểm tra lại ngay khi ghi kết quả:** đọc được bộ C3 lúc mở màn hình chưa đủ. Cần xác nhận bộ nguồn và quyền tại thời điểm hoàn tất, vì dữ liệu hoặc quyền có thể đổi trong khoảng giữa hai thao tác.

### 8.6. Đầu ra hoàn chỉnh sau kiểm tra nội bộ

Chọn nhánh thành công sau `T6`: bộ C3/G1B đầy đủ, còn hiện hành và vai trò kiểm tra vẫn có quyền. Các mã trong bảng là bằng chứng giả lập đã có trong tình huống, không phải yêu cầu đi xin hay tạo phê chuẩn mới. Bản trước kiểm tra ở mục 11 và bản ghi kết quả dưới đây hợp thành sản phẩm đầu-cuối.

| Thành phần đầu ra | Nội dung phải lưu |
|---|---|
| Bản đã kiểm tra | `REV-Q12/v3`, trạng thái `DATA_REVIEWED_INTERNAL`, nhãn “nội bộ, chưa phải kết quả tăng bảo lãnh” |
| Bộ nguồn | `PAT-S17/v2`; `ENC-S09`; `SCOPE-K`; `BASIS-K/v1`; `GUAR-G7/v1`; `LIMIT-G7/v1`; `COST-C3`; `CMP-C3-G1B = EXCEEDS` |
| Dấu kiểm tra nội bộ | `REVIEW-Q12-V3` trỏ chính xác tới `REV-Q12/v3`, `CHECK-C3-G1B`, vai trò giả lập `ROLE-CHECK-SIM` và mốc thứ tự `T6-REVIEW`; chỉ xác nhận bộ dữ liệu đã xem |
| Lịch sử giữ lại | v1 dùng C2/G1, có sự kiện `STALE` tại `T4`; v2 dùng C3/G1 với `UNKNOWN`; chuỗi thay thế v1 → v2 → v3 không xóa trạng thái từng có |
| Trách nhiệm và khoản thu | `RESP-R4/v1` và `COLL-P8/v1` vẫn là nguồn riêng, không suy số phải trả; với `ORD-S62/v1` vẫn ghi “chưa có xác nhận hoàn” nếu chưa có bằng chứng hoàn |
| Tác động ra ngoài | Không đổi bảo lãnh, khoản thu, phân bổ, lịch hẹn, lượt khám, chỉ định hoặc kết quả; không gửi tài liệu đi |

Điều kiện nghiệm thu dạng Given–When–Then cho sản phẩm:

| Mã | Given: dữ kiện đã có | When: sự kiện trong mô hình | Then: đầu ra kiểm chứng được |
|---|---|---|---|
| AC-01 | v1 khóa bộ C2/G1 và một tín hiệu đã được ghi nhận | Cùng khóa nguồn được nhận lại tại `T3` | Trả tham chiếu v1; số bản cho bộ khóa này vẫn là một |
| AC-02 | Vai trò đang xem v1 trên C2/G1 | C3 xuất hiện trước khi hoàn tất kiểm tra | Không ghi v1 là đã kiểm tra trên nguồn hiện hành; lưu sự kiện `STALE` và giữ nguyên bộ C2/G1 |
| AC-03 | v2 có `CMP-C3-G1 = UNKNOWN` | Hiển thị bản v2 | Ghi rõ thiếu cơ sở; không mượn `EXCEEDS` của C2, không coi là `WITHIN` |
| AC-04 | v3 dùng bộ C3/G1B đầy đủ, vai trò có quyền và nguồn chưa đổi | Hoàn tất kiểm tra dữ liệu | Ghi `REVIEW-Q12-V3` gắn v3, trạng thái `DATA_REVIEWED_INTERNAL`; bảo lãnh, khoản thu và các phân hệ khác không đổi |
| AC-05 | Vai trò đã mở v3 nhưng quyền đọc nguồn bị thu hồi trước khi lưu kiểm tra | Vai trò thử hoàn tất kiểm tra | Không ghi kết quả đạt; lưu sự kiện bị từ chối và báo thiếu quyền, không lộ nội dung nguồn hay dùng bản sao cũ để lách quyền |

## 9. Ngoại lệ phải mô tả trong yêu cầu nghiệp vụ

| Ngoại lệ | Bằng chứng cần giữ | Kết quả với tài liệu nội bộ |
|---|---|---|
| Nguồn bảo lãnh không có phiên bản xác định | Mã lỗi và tham chiếu đã tra cứu | `NEEDS_DATA`; không suy từ ảnh chụp màn hình thiếu nguồn |
| Phạm vi chi phí khác phạm vi bảo lãnh | Hai mã phạm vi và sự kiện phát hiện lệch | Không dùng kết quả so sánh đó cho bản đề nghị |
| Nguồn chưa trả được dữ liệu | Trạng thái truy cập/độ đầy đủ | `UNKNOWN`; không gán giá trị bằng không |
| Hai vai trò cùng lưu trên v2 | Phiên bản cả hai đã xem | Giữ bản đã ghi nhận trước; lần còn lại phải đọc lại và lập thay đổi có căn cứ |
| Quyền xem nguồn bị thu hồi | Sự kiện quyền truy cập thay đổi | Không dùng bản sao để lách quyền; ghi thiếu dữ liệu có thể truy cập |
| Có kết quả `RES-S61/v2` thay `RES-S61/v1` | Quan hệ thay thế và cờ ảnh hưởng nguồn | Nếu nguồn báo ảnh hưởng bộ chi phí thì rà soát lại; không tự suy từ nội dung kết quả |
| Quan hệ hồ sơ trùng chưa phê chuẩn | Tham chiếu vụ việc xác minh | Chờ bằng chứng định danh, không tự gộp |
| Nguồn phân bổ trách nhiệm chưa có | Trạng thái thiếu `responsibility_snapshot_ref` | Giữ phần các bên là chưa xác định; không điền bằng chênh lệch giới hạn |

Nguồn chi phí không bị thay đổi chỉ vì có phiên bản kết quả mới. Ngược lại, nếu phân hệ có thẩm quyền phát hành ảnh chụp chi phí mới sau sửa kết quả, bản đề nghị phải phản ánh ảnh chụp mới với quan hệ truy vết, không ghi đè dòng cũ.

## 10. Quyền truy cập và dấu vết

### 10.1. Ma trận quyền mô phỏng

Các vai trò dưới đây chỉ là vai trò chức năng trong bài học, không phải danh sách người nhận tài liệu.

| Chức năng | Vai trò soạn | Vai trò kiểm tra dữ liệu | Vai trò kiểm toán được cấp quyền |
|---|---|---|---|
| Đọc tham chiếu chi phí đúng lượt/phạm vi | Theo quyền nguồn | Theo quyền nguồn | Theo phạm vi kiểm toán |
| Tạo bản nháp và lý do nội bộ | Có | Không sửa thay bản đã khóa | Không |
| Ghi kết quả kiểm tra dữ liệu | Không tự kiểm tra bản mình theo quy ước mô phỏng | Có, trên phiên bản đã xem | Không |
| Đọc nội dung kết quả lâm sàng mặc định | Không | Không | Không mặc định |
| Sửa bảo lãnh, phân bổ, khoản thu nguồn | Không | Không | Không |
| Đọc nhật ký truy cập thô | Không mặc định | Không mặc định | Có theo phân quyền riêng |
| Gửi ra ngoài hoặc tạo giao dịch tiền | Ngoài phạm vi | Ngoài phạm vi | Ngoài phạm vi |

Có quyền xem bản đề nghị không đồng nghĩa có quyền xem mọi hồ sơ được liên kết. Quyền phải được kiểm tra lại khi truy cập nguồn. Khi thiếu quyền, giao diện hiển thị thiếu dữ liệu được phép xem, không tự lộ nội dung trong thông báo lỗi.

### 10.2. Hai loại dấu vết cần tách

- **Nguồn gốc phiên bản:** Bản v3 được tạo từ nguồn nào, thay v2 vì sao, ai lập và ai kiểm tra. HL7 FHIR R4 `Provenance` mô tả bối cảnh tạo hoặc thay đổi phiên bản tài nguyên, phù hợp để tham khảo cách biểu diễn nguồn gốc. Đây là tham khảo mô hình, không phải yêu cầu biến bản đề nghị thành một tài nguyên FHIR cụ thể. [HL7 FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html)
- **Nhật ký truy cập và hành động:** Vai trò nào đọc hoặc thay đổi bản làm việc, thao tác thành công hay bị từ chối, liên quan phiên bản nào. FHIR R4 `AuditEvent` phục vụ nhật ký kiểm toán, với ranh giới khác nguồn gốc tài liệu. [HL7 FHIR R4 AuditEvent](https://www.hl7.org/fhir/R4/auditevent.html)

Nhật ký nghiệp vụ cho phép người dùng đúng quyền hiểu vì sao bản đề nghị đổi trạng thái. Nhật ký bảo mật thô cần quyền riêng; không đính kèm toàn bộ vào bản đề nghị. Ghi tham chiếu thay cho dữ liệu nhạy cảm dư thừa, và không sửa/xóa lịch sử để che lần truy cập bị từ chối.

## 11. Mẫu bản ghi nội bộ có phiên bản

Mẫu dưới đây là cấu trúc minh họa, không phải thông điệp FHIR, hồ sơ gửi đi hay giao diện tích hợp thực tế. Các mã băm là ký hiệu kiểm tra toàn vẹn trong bài, không phải giá trị băm thực.

```json
{
  "document_type": "MOCK_INTERNAL_GUARANTEE_REVIEW",
  "document_id": "REV-Q12",
  "revision": "v3",
  "previous_revision": "REV-Q12/v2",
  "status": "READY_FOR_INTERNAL_REVIEW",
  "patient_link_ref": "PAT-S17/v2",
  "encounter_ref": "ENC-S09",
  "scope_ref": "SCOPE-K",
  "guarantee_snapshot_ref": "GUAR-G7/v1",
  "opaque_authorized_limit_ref": "LIMIT-G7/v1",
  "comparison_basis_ref": "BASIS-K/v1",
  "cost_snapshot_ref": "COST-C3",
  "comparison_evidence_ref": "CMP-C3-G1B",
  "comparison_result_from_source": "EXCEEDS",
  "source_bundle_check_ref": "CHECK-C3-G1B",
  "change_reason_codes": ["SOURCE_CANCELLATION", "SOURCE_DATA_COMPLETED"],
  "change_refs": ["EVT-CANCEL-S62", "EVT-C3-COMPLETE"],
  "responsibility_snapshot_ref": "RESP-R4/v1",
  "collection_snapshot_ref": "COLL-P8/v1",
  "lineage_ref": "LINEAGE-Q12-v1-v3",
  "integrity_marker": "MOCK-DIGEST-Q12-V3"
}
```

Không có trường người nhận, địa chỉ, kênh gửi, số đề nghị tăng hoặc thao tác thanh toán trong cấu trúc. `opaque_authorized_limit_ref` chỉ mang nghĩa “tham chiếu giới hạn đã có ở nguồn”; ghi trường này không phê chuẩn hay xác nhận lại giới hạn. Kết quả kiểm tra sau đó phải liên kết chính xác tới `REV-Q12/v3`, không chỉ tới `REV-Q12` nói chung.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa trong phạm vi bản làm việc |
|---|---|---|
| Đổi nhãn “đề nghị” thành “đã tăng” sau kiểm tra nội bộ | Biến chất lượng dữ liệu thành cam kết bảo lãnh | Dùng nhãn riêng `DATA_REVIEWED_INTERNAL` và giữ nguồn bảo lãnh chỉ đọc |
| Dùng tổng lượt khám thay tập chi phí đúng phạm vi | Tín hiệu vượt không có cùng cơ sở | Yêu cầu `scope_ref` và bằng chứng so sánh gắn đúng nguồn |
| Xem giới hạn là tiền đã nhận | Báo cáo sai dòng tiền | Tách tham chiếu bảo lãnh và tham chiếu khoản thu |
| Mặc định người bệnh chịu toàn bộ phần vượt | Tự tạo nghĩa vụ không có bằng chứng | Dùng nguồn phân bổ riêng; cho phép chưa xác định |
| Cập nhật số liệu tại chỗ sau khi nguồn đổi | Không tái hiện được bản đã kiểm tra | Khóa phiên bản cũ, lập bản kế tiếp và giữ quan hệ thay thế |
| Ghi nhận tín hiệu lặp thành nhiều đề nghị | Nhiều bản mâu thuẫn trên cùng dữ liệu | Kiểm tra khóa bộ nguồn trước khi tạo bản |
| Hủy chỉ định đồng nghĩa đã hoàn tiền | Lẫn vòng đời dịch vụ và dòng tiền | Tham chiếu hai chuỗi sự kiện độc lập |
| Đính kèm toàn bộ kết quả để “đủ hồ sơ” | Lộ dữ liệu ngoài nhu cầu rà soát | Dùng định danh và phiên bản tối thiểu được phép |
| Dùng trạng thái đề nghị để khóa dịch vụ | Vượt phạm vi phân hệ tài liệu | Không có phụ thuộc điều khiển chăm sóc từ các trạng thái này |

## Bài thực hành

### Bài 1. Phân biệt trách nhiệm và khoản thu

Cho cùng một lượt khám có: tham chiếu giới hạn `LIMIT-EX5/v1`; so sánh nguồn là `EXCEEDS`; chưa có nguồn phân bổ trách nhiệm; có `COLL-EX7/v1` ghi nhận một khoản thu nhưng không hiển thị số tiền.

Hãy viết bốn nhãn giao diện tách biệt: giới hạn, kết quả so sánh, trách nhiệm các bên và khoản thu. Chỉ ra dữ kiện nào chưa xác định. Không tính phần người bệnh hoặc bên bảo lãnh phải trả.

### Bài 2. Nguồn thay đổi trong lúc kiểm tra

Cho `ENC-EX21`, `GUAR-EX2/v1`, `LIMIT-EX2/v1`, `SCOPE-EX`, `BASIS-EX/v1`. Bằng chứng `CMP-EX8` trả `EXCEEDS` cho `COST-EX8` và `GUAR-EX2/v1`. Bản `REV-EX3/v1` đang chờ kiểm tra. Trước khi ghi kết quả, nguồn phát hành `COST-EX9`, nhưng chưa có so sánh mới.

Hãy lập bảng gồm: đối tượng, phiên bản còn giữ, trạng thái hiện tại và bằng chứng còn thiếu. Nêu rõ có thể giữ kết luận vượt từ EX8 cho EX9 hay không. Không đề xuất số tiền hoặc thao tác gửi đi.

### Bài 3. Tín hiệu lặp và sửa kết quả

Cho `ENC-EX33`, `SCOPE-EX33`, `GUAR-EX33/v1`, `COST-EX33` và `CMP-EX33` có kết quả `EXCEEDS`; bộ nguồn đã đủ và đúng quyền. Một bằng chứng so sánh được nhận hai lần với cùng bộ tham chiếu. Sau đó có kết quả dịch vụ v2 thay v1, nhưng nguồn chưa báo thay đổi chi phí. Hãy xác định số bản nháp cần có từ hai tín hiệu lặp, cách lưu quan hệ kết quả v1/v2 và điều kiện cần thêm trước khi thay bộ chi phí của bản đề nghị.

### Bài 4. Thiết kế nghiệm thu cho liên kết danh tính và quyền truy cập

Cho `PAT-EX41` và `PAT-EX42` có dấu hiệu trùng nhưng chưa có bằng chứng gộp được phê chuẩn. Hai lịch `APT-EX41`, `APT-EX42` cùng trỏ tới `ENC-EX41`. Bộ nguồn chi phí `COST-EX41` và so sánh `CMP-EX41 = EXCEEDS` chỉ thuộc `ENC-EX41/SCOPE-EX41`; một dòng khác `CHG-EX99` thuộc `ENC-EX99`. Các giới hạn trong bộ đều là tham chiếu bất định lượng đã có ở nguồn giả lập.

Sau đó bộ dữ liệu bài tập bổ sung bằng chứng gộp đã được người có thẩm quyền phê chuẩn `MERGE-OK-41`, giữ mã cũ/mới và xác nhận nguồn rằng `ENC-EX41` liên kết đúng hồ sơ mới. Cuối cùng, một vai trò đã có quyền xem bản nội bộ nhưng bị từ chối quyền đọc nguồn `COST-EX41`. Đây đều là sự kiện đầu vào giả lập, không yêu cầu thực hiện gộp hay xin cấp quyền thật.

Đầu ra: viết bốn điều kiện Given–When–Then lần lượt kiểm tra (1) thiếu bằng chứng định danh, (2) dùng bằng chứng gộp đã có nhưng không nhập chi phí lượt khác, (3) hai lịch không nhân đôi lượt hoặc bản đề nghị, (4) quyền đọc bản nội bộ không thay quyền đọc nguồn. Mỗi điều kiện phải nêu dữ liệu giữ lại hoặc thao tác nội bộ bị từ chối. Không quyết định chăm sóc, mức bảo lãnh hay dòng tiền.

Sản phẩm thực hành là bảng dữ liệu và điều kiện xử lý nội bộ. Không tạo thư, nội dung thương lượng, kịch bản thu tiền hoặc quyết định thực hiện dịch vụ.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1. Phân biệt trách nhiệm và khoản thu

| Nhãn | Giá trị thể hiện |
|---|---|
| Giới hạn nguồn | `LIMIT-EX5/v1`, chỉ đọc, không có giá trị tiền hiển thị |
| Kết quả so sánh nguồn | `EXCEEDS`, chỉ áp dụng cho đúng bộ nguồn được tham chiếu |
| Trách nhiệm các bên | Phần người bệnh: chưa xác định; phần bên bảo lãnh: chưa xác định; chưa có nguồn phân bổ |
| Khoản đã thu | Có bản ghi `COLL-EX7/v1`; số tiền và mức hoàn thành nghĩa vụ không xác định từ dữ kiện này |

Giới hạn, kết quả so sánh, phân bổ và khoản thu là bốn loại dữ kiện khác nhau. Vì không có ảnh chụp phân bổ nên không được điền phần mỗi bên bằng chênh lệch hoặc bằng không; có bản thu cũng chưa chứng minh đã thu đủ.

### Bài 2. Nguồn thay đổi trong lúc kiểm tra

| Đối tượng | Phiên bản giữ nguyên | Trạng thái hoặc vai trò hiện tại | Bằng chứng còn thiếu |
|---|---|---|---|
| Bản nội bộ | `REV-EX3/v1` gắn EX8 | `STALE`; lưu lịch sử đã chờ kiểm tra | Không hoàn tất kiểm tra trên nguồn hiện hành cho EX9 bằng v1 |
| Bộ nguồn cũ | `COST-EX8`, `CMP-EX8`, `GUAR-EX2/v1` | Giữ để tái hiện; `EXCEEDS` chỉ thuộc `COST-EX8`/`GUAR-EX2/v1` | Không thiếu cho mục đích lịch sử; không thay nhãn thành EX9 |
| Bộ nguồn mới | `COST-EX9`, cùng lượt/phạm vi cần xác minh | Tài liệu kế tiếp ở `NEEDS_DATA` nếu lập bản kế tiếp ngay | So sánh mới gắn EX9 và bảo lãnh đúng phiên bản; xác nhận đầy đủ, hiện hành và quyền đọc |
| Giới hạn và cơ sở | `LIMIT-EX2/v1`, `BASIS-EX/v1` | Tham chiếu chỉ đọc từ nguồn | Không có dữ kiện cho phép tự đặt mức mới |

Không chuyển `EXCEEDS` của EX8 sang EX9, vì bằng chứng gắn với cặp phiên bản cụ thể. Bản kế tiếp phải giữ `previous_revision` trỏ về v1 và được kiểm tra riêng khi nguồn mới đủ.

### Bài 3. Tín hiệu lặp và sửa kết quả

Hai tín hiệu cùng bộ `ENC-EX33 + SCOPE-EX33 + GUAR-EX33/v1 + COST-EX33 + CMP-EX33` chỉ tạo **một bản nháp**. Lần thứ hai trỏ về bản đó; không gộp hay xóa dòng viện phí để chống trùng.

Lưu tham chiếu kết quả v1, v2 và quan hệ “v2 thay v1” theo nguồn, không chép nội dung lâm sàng. Chưa có ảnh chụp chi phí mới hoặc cờ ảnh hưởng được nguồn xác nhận thì không tự thay bộ chi phí từ việc đọc kết quả v2. Nếu sau đó nguồn viện phí phát hành ảnh chụp mới, cần bằng chứng so sánh đúng ảnh chụp, phạm vi, bảo lãnh, mức đầy đủ và phiên bản kế tiếp của tài liệu. Như vậy việc sửa kết quả không tự biến thành thay đổi tài chính.

### Bài 4. Thiết kế nghiệm thu cho liên kết danh tính và quyền truy cập

1. **Given** chỉ có nghi ngờ trùng `PAT-EX41/PAT-EX42`; **When** chuẩn bị bản nội bộ; **Then** ghi `NEEDS_DATA` và tham chiếu vụ xác minh, giữ hai mã riêng, không gộp. Nghi ngờ không phải bằng chứng định danh đã được phê chuẩn.
2. **Given** có `MERGE-OK-41` và nguồn xác nhận liên kết của `ENC-EX41`; **When** lập phiên bản kế tiếp; **Then** giữ tham chiếu cũ/mới, bằng chứng gộp và phiên bản trước, chỉ dùng bộ chi phí đúng `ENC-EX41/SCOPE-EX41`; loại `CHG-EX99` khỏi tập của bản này. Quyết định gộp danh tính không cho phép trộn hai lượt khám.
3. **Given** hai lịch cùng `ENC-EX41` và cùng bộ bằng chứng; **When** nhận tín hiệu từ cả hai lịch; **Then** chỉ một bản cho bộ khóa nguồn, không tạo lượt khám hoặc chi phí mới. Khóa nghiệp vụ neo vào lượt khám và nguồn, không phải số lịch hẹn.
4. **Given** vai trò xem được tài liệu nhưng không đọc được `COST-EX41`; **When** mở nguồn hoặc thử xác nhận đã kiểm tra đầy đủ; **Then** từ chối đọc/ghi kết quả đạt, ghi tham chiếu sự kiện quyền và nhãn thiếu dữ liệu được phép xem, không sao chép nội dung nguồn vào lỗi. Quyền tài liệu không kế thừa thành quyền trên nguồn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `EXCEEDS` chỉ là một đầu vào của bản rà soát, không đủ để ghi “đã tăng bảo lãnh”?
2. Khi một bản đã được kiểm tra rồi có bản kế tiếp thay thế, vì sao không xóa kết quả kiểm tra cũ? `STALE` và `SUPERSEDED` khác nhau thế nào?
3. Cần dùng dấu vết nguồn gốc hay nhật ký truy cập để biết ai đã đọc một phiên bản? Hai loại dấu vết có thay thế nhau không?
4. Vì sao `UNKNOWN` và dữ liệu phân bổ chưa có không được hiển thị lần lượt thành `WITHIN` và “người bệnh trả 0”?
5. Nếu nguồn đổi giữa lúc mở màn hình và lúc lưu kết quả kiểm tra thì chỉ khóa màn hình ở thời điểm mở đã đủ chưa?
6. Người soạn có thể dùng ảnh chụp cũ đã tải về sau khi quyền đọc nguồn bị thu hồi để hoàn tất kiểm tra không? Vì sao?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `EXCEEDS` là kết luận so sánh của đúng bộ nguồn đã định danh. Nó không phải quyết định tăng, không chứa giới hạn mới và không chứng minh đã thu tiền; `DATA_REVIEWED_INTERNAL` chỉ xác nhận chất lượng dữ liệu nội bộ.
2. Kết quả cũ là bằng chứng về việc đã xảy ra trên phiên bản cũ, cần giữ để tái hiện. `STALE` mô tả bộ nguồn không còn hiện hành; `SUPERSEDED` mô tả đã có bản kế tiếp thay thế. Sự kiện thay thế được thêm vào lịch sử thay vì viết lại lần kiểm tra cũ.
3. Câu hỏi “ai đã đọc” thuộc nhật ký truy cập như `AuditEvent`; nguồn gốc tạo/sửa phiên bản thuộc mô hình `Provenance`. Chúng bổ sung nhau nhưng không thay thế nhau, vì biết ai tạo một bản chưa cho biết ai đã đọc bản đó. Đây là cách dùng khái niệm được tham khảo từ [HL7 FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html) và [AuditEvent](https://www.hl7.org/fhir/R4/auditevent.html).
4. `UNKNOWN` là chưa có kết luận so sánh đủ cơ sở, không phải kết luận không vượt. Nguồn phân bổ chưa có nghĩa là chưa xác định phần mỗi bên, không phải xác nhận nghĩa vụ bằng không. Hai cách thay nhãn sai đều làm mất thông tin thiếu dữ liệu.
5. Chưa đủ. Cần kiểm tra bộ tham chiếu và độ hiện hành tại thời điểm ghi kết quả; nếu nguồn đổi thì giữ bản cũ với sự kiện mất tính hiện hành, lập bản kế tiếp nếu còn nhu cầu. Không mang kết luận của ảnh chụp cũ sang ảnh chụp mới.
6. Không. Quyền phải còn hợp lệ tại thời điểm truy cập và kiểm tra; bản sao không phải cách vượt quyền nguồn. Cần ghi sự kiện bị từ chối, nêu thiếu quyền ở mức được phép và không ghi kết quả kiểm tra đạt hoặc tiết lộ dữ liệu đã bị hạn chế.

</details>

## Checklist trước khi xuất bản

- [ ] Tách đúng hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, kết quả và dòng chi phí; không cộng thêm chi phí do lịch trùng.
- [ ] Mỗi tín hiệu `EXCEEDS` có đủ tham chiếu định danh, lượt khám, phạm vi, bảo lãnh, chi phí và cơ sở so sánh đúng phiên bản.
- [ ] Giới hạn là tham chiếu bất định lượng đã có ở nguồn; không có số tăng đề xuất hoặc công thức tự tính quyền lợi.
- [ ] Nhận lại cùng khóa nguồn chỉ trả một bản; bộ nguồn mới được xem xét theo phiên bản mới, không bị chặn chỉ vì cùng lượt khám.
- [ ] Kiểm tra độ hiện hành và quyền ngay khi hoàn tất; nguồn đổi hoặc quyền thiếu không sinh kết quả kiểm tra đạt.
- [ ] Lịch sử cũ và chuỗi thay thế còn đọc được theo quyền; kết quả kiểm tra trỏ đúng phiên bản, không chỉ mã tài liệu chung.
- [ ] Nhánh gộp hồ sơ chỉ dùng bằng chứng đã được người có thẩm quyền phê chuẩn, giữ mã cũ/mới và không trộn chi phí khác lượt.
- [ ] Hủy dịch vụ đã thu tiền giữ chuỗi hủy và chuỗi hoàn riêng; chưa có bằng chứng hoàn thì hiển thị chưa xác nhận hoàn.
- [ ] Kết quả sửa đổi có quan hệ phiên bản; không tự suy thay đổi chi phí từ nội dung lâm sàng.
- [ ] Phần người bệnh, bên bảo lãnh, phần chưa xác định và khoản đã thu có nguồn riêng; dữ liệu thiếu không được thay bằng số không.
- [ ] Quyền bản nội bộ không làm lộ nguồn liên kết, nội dung lâm sàng hay nhật ký bảo mật; sự kiện bị từ chối được lưu theo phạm vi cho phép.
- [ ] Màn hình và sản phẩm mẫu chỉ là tài liệu nội bộ: không gửi, thương lượng, nộp yêu cầu, tạo giao dịch tiền hoặc điều khiển chăm sóc.

## Ghi nhớ

**Kết luận:** Giá trị của bản đề nghị nằm ở bộ bằng chứng có thể tái hiện: đúng người, đúng lượt khám, đúng phạm vi và đúng phiên bản nguồn. Bản được kiểm tra nội bộ vẫn chỉ là tài liệu nội bộ; giới hạn, phân bổ trách nhiệm và tiền đã nhận tiếp tục là các dữ kiện riêng từ nguồn có thẩm quyền.

## Tài liệu tham khảo

- [HL7 FHIR R4 CoverageEligibilityResponse](https://www.hl7.org/fhir/R4/coverageeligibilityresponse.html): phân biệt thông tin hiệu lực, quyền lợi và yêu cầu tiền chấp thuận với phản hồi thẩm định/ủy quyền thuộc đối tượng khác. Trong bài, thông tin tra cứu không được tự nâng thành quyết định tăng bảo lãnh hoặc bằng chứng đã nhận tiền.
- [HL7 FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html): tham khảo việc liên kết nguồn và chủ thể với phiên bản được tạo hoặc thay đổi.
- [HL7 FHIR R4 AuditEvent](https://www.hl7.org/fhir/R4/auditevent.html): tham khảo việc lưu sự kiện sử dụng/truy cập và phân quyền đọc nhật ký.

Các trang trên là tài liệu chính thức của phiên bản R4 được chọn để giữ nhất quán về khái niệm. Chúng không quy định hợp đồng, mức giới hạn, trách nhiệm trả tiền hoặc quy trình tăng bảo lãnh áp dụng tại một cơ sở cụ thể. Các trạng thái, mã tham chiếu và điều kiện xử lý của bài là **thiết kế mô phỏng nội bộ**, không phải quy tắc bắt buộc của tiêu chuẩn hoặc quy định pháp lý.
