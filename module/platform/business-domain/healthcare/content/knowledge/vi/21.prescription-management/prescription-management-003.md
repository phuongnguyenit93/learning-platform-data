# Trạng thái nháp, xác nhận, chuyển nhà thuốc và đóng đơn

> **Trọng tâm:** Bài học mô hình hóa trạng thái **hồ sơ theo dõi hành chính của đơn thuốc** và định tuyến tới hàng đợi giả lập mang nhãn nhà thuốc. **Nguyên tắc cốt lõi:** “Xác nhận”, “đã chuyển” và “đóng” trong bài chỉ có nghĩa hành chính, không phải phê duyệt chuyên môn, cấp phát hay bằng chứng người bệnh đã nhận thuốc. Nội dung chuyên môn được niêm phong, không mở trong bất kỳ ví dụ nào.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt bốn mốc hành chính và nêu ít nhất một điều không thể suy ra từ mỗi mốc.
2. Lập bảng chuyển trạng thái có vai trò, điều kiện trước, bằng chứng và kết quả từ chối.
3. Kiểm tra một biên nhận hàng đợi có khớp hồ sơ, phiên bản và đích giả lập hay không.
4. Giải thích cách giữ dấu vết khi có gửi lặp, sự kiện đến muộn hoặc sửa liên kết định danh.
5. Đối chiếu trách nhiệm tài chính từng bên mà không dùng trạng thái đơn thay cho chứng từ viện phí.

## 1. Bối cảnh và phạm vi

Trong vận hành cơ sở y tế, một nhãn “đơn hoàn tất” dễ bị dùng cho nhiều sự kiện khác nhau: hồ sơ hành chính đã đủ, thông điệp đã vào hàng đợi, đầu nhận đã ghi nhận, hoặc công việc theo dõi đã kết thúc. Nếu không tách nghĩa, báo cáo có thể cho thấy mọi việc đã xong trong khi hệ thống mới ghi một yêu cầu chuyển.

Bài này thuộc phạm vi BUSINESS_DOMAIN_HEALTHCARE: phân tích liên kết giữa hồ sơ người bệnh, lịch hẹn, lượt khám, các hồ sơ nghiệp vụ và công nợ. Kiến thức BA nền tảng không được trình bày lại. Mọi quy tắc trạng thái dưới đây là **thiết kế học tập giả định của cơ sở SIM**, không phải quy định áp dụng chung cho cơ sở y tế hoặc hướng dẫn triển khai kê đơn.

**Ngoài phạm vi:** tạo nội dung đơn thuốc, đánh giá tính phù hợp chuyên môn, hướng dẫn kê đơn, hướng dẫn cấp phát, sử dụng thuốc, chẩn đoán và điều trị. Bài không chứa tên thuốc thật, liều, đường dùng, người nhận thật, địa chỉ kết nối hay thao tác liên hệ cơ sở thật. “Chuyển” chỉ là thay đổi dữ liệu trong bộ mô phỏng học tập, không phát sinh liên lạc bên ngoài.

## 2. Đang theo dõi đối tượng nào?

### 2.1. Không dùng một mã cho mọi thứ

| Đối tượng giả lập | Vai trò trong phân tích | Không được hiểu thành |
|---|---|---|
| `NB-SIM-041` | Khóa hồ sơ người bệnh giả lập | Một lịch hẹn hay một đơn |
| `LH-SIM-071` | Khóa một lịch hẹn hành chính | Bằng chứng đã phát sinh lượt khám |
| `LK-SIM-105` | Khóa lượt khám được dùng làm ngữ cảnh liên kết | Lịch hẹn hoặc tình trạng chuyên môn |
| `CD-SIM-009` | Tham chiếu một hồ sơ chỉ định dịch vụ riêng, nếu có | Bản thân kết quả hoặc đơn thuốc |
| `KQ-SIM-009/v2` | Tham chiếu phiên bản kết quả riêng, nếu có | Dữ liệu để mô hình hành chính tự ra quyết định chuyên môn |
| `DT-SIM-003` | Định danh logic của đơn trong bộ dữ liệu giả lập | Mã lượt khám, mã thu tiền hay mã hồ sơ người bệnh |
| `HC-SIM-003` | Hồ sơ theo dõi trạng thái hành chính cho đơn trên | Nội dung đơn hoặc một thao tác cấp phát |

Các đối tượng có thể liên kết nhưng không đồng nhất. Không suy ra rằng mọi lịch hẹn đều có đơn, mọi lượt khám chỉ có một đơn hoặc mọi đơn đều phải có kết quả dịch vụ đi trước. Trong bài, các liên kết chỉ phục vụ truy vết hành chính; không biểu diễn đường đi quyết định chuyên môn.

### 2.2. Hai lớp dữ liệu tách biệt

- **Lớp hành chính được học:** mã hồ sơ theo dõi, mã định danh giả lập, ngữ cảnh lượt khám, trạng thái, phiên bản, vai trò được phép, đích hàng đợi giả lập, bằng chứng tiếp nhận và lịch sử.
- **Lớp chuyên môn niêm phong:** chỉ có tham chiếu mờ `SEALED-SIM-003/v1`. Không có nội dung đi kèm, không có chức năng xem hay giải niêm phong trong bài.

Quyền xem lớp hành chính không cấp quyền xem lớp chuyên môn. Đổi trạng thái hành chính cũng không tạo ra thẩm quyền xử lý chuyên môn. Khi cần một quyết định ngoài phạm vi, bộ mô phỏng giữ chặn hành chính và ghi mã lý do, không tự quyết thay quy trình có thẩm quyền.

## 3. Bốn trạng thái chính và ý nghĩa chứng cứ

Các mã sau là **mã cục bộ cho bài tập**, không phải bộ mã trạng thái đơn thuốc của HL7 FHIR hay bộ mã pháp lý.

| Nhãn giao diện | Mã trong bài | Mệnh đề được phép khẳng định | Không được phép khẳng định |
|---|---|---|---|
| Nháp hành chính | `DRAFT_ADMIN` | Hồ sơ theo dõi đã được tạo; metadata còn có thể sửa trong phạm vi quyền | Nội dung chuyên môn đã được duyệt hoặc có thể thực hiện |
| Đã xác nhận hành chính | `CONFIRMED_ADMIN` | Một phiên bản metadata đã qua kiểm tra hành chính và được đóng băng | Đã có phê duyệt chuyên môn; bên nhận đã nhận |
| Đã chuyển tới hàng đợi giả lập | `ROUTED_SIM` | Bộ mô phỏng có chứng cứ hàng đợi đích đã tiếp nhận đúng hồ sơ, đúng phiên bản | Đã xử lý đơn, cấp phát, giao nhận hay thanh toán |
| Đã đóng theo dõi hành chính | `CLOSED_ADMIN` | Trách nhiệm theo dõi hành chính kết thúc theo kết quả đóng được lưu | Người bệnh đã nhận thuốc, công nợ bằng không hoặc mọi quy trình liên quan đã xong |

Điểm phân biệt quan trọng: **yêu cầu chuyển đã ghi nhận chưa phải đã chuyển thành công**. Bài chọn quy ước chỉ vào `ROUTED_SIM` khi có biên nhận giả lập hợp lệ. Khi yêu cầu còn chờ, trạng thái chính vẫn là `CONFIRMED_ADMIN`; tiến độ kỹ thuật nằm ở bản ghi lần chuyển, không mượn nhãn “đã chuyển”.

Một hồ sơ đã đóng phải có `closure_outcome`. Trong bài có hai giá trị:

- `ROUTING_TRACKING_COMPLETE`: đã có biên nhận hợp lệ, các ngoại lệ hành chính đã được xử lý.
- `ADMIN_VOID_BEFORE_ROUTING`: hồ sơ hành chính được đánh dấu vô hiệu trước khi có bất kỳ yêu cầu chuyển nào được cam kết, có người duyệt và lý do.

Giá trị thứ hai **không hủy hiệu lực chuyên môn của đơn**, không hủy dịch vụ, không hoàn tiền và không phải yêu cầu thu hồi tại nơi nhận. Nhờ tách kết quả đóng, báo cáo không cộng hồ sơ vô hiệu vào số chuyển thành công.

## 4. Mô hình trạng thái và bảng chuyển

```mermaid
flowchart TD
    S["Tạo vỏ hành chính SIM"] --> D["DRAFT_ADMIN"]
    D -->|Sửa metadata đúng quyền| D
    D --> C{"Đủ điều kiện xác nhận hành chính?"}
    C -->|Không| D
    C -->|Có| F["CONFIRMED_ADMIN"]
    F --> R["Cam kết một yêu cầu logic SIM khi đủ điều kiện"]
    R --> B{"Biên nhận SIM hợp lệ?"}
    B -->|Chưa có hoặc không khớp| H["Giữ CONFIRMED_ADMIN và chặn đối soát"]
    H --> B
    B -->|Có và đã gỡ chặn theo chứng cứ| T["ROUTED_SIM"]
    T --> Q{"Đủ điều kiện đóng theo dõi?"}
    Q -->|Không| T
    Q -->|Có với kết quả hoàn tất định tuyến| K["CLOSED_ADMIN và lưu kết quả đóng"]
    D --> V{"Chưa cam kết yêu cầu chuyển và có duyệt vô hiệu?"}
    F --> V
    V -->|Có với kết quả vô hiệu trước chuyển| K
    V -->|Không| N["Từ chối vô hiệu và giữ trạng thái hiện tại"]
```

Các hộp điều kiện và bước ghi chứng cứ không phải trạng thái chính mới; hồ sơ vẫn chỉ có bốn trạng thái ở phần 3. Sơ đồ không có chuyển trực tiếp từ nháp sang đã chuyển, không có “tự hoàn thành khi hết thời gian chờ” và không có mở lại bản đã đóng. Nhánh vô hiệu chỉ hợp lệ khi chưa cam kết yêu cầu chuyển; nếu có một lần chuyển chưa rõ kết quả thì phải giữ chặn để đối soát.

| Chuyển hoặc thao tác | Vai trò giả lập | Điều kiện bắt buộc | Bằng chứng tạo ra | Khi không đạt |
|---|---|---|---|---|
| Tạo nháp | `SIM-CREATOR` | Đúng cơ sở giả lập, có mục đích và liên kết định danh học tập hợp lệ | Sự kiện tạo hồ sơ | Từ chối tạo; không sinh hồ sơ mồ côi |
| Sửa nháp | `SIM-CREATOR` | Đang nháp, đúng phiên bản, chỉ sửa metadata thuộc quyền | Phiên bản mới và lịch sử thay đổi | Từ chối, không ghi đè |
| Nháp → xác nhận | `SIM-CONTROLLER` | Khác người tạo; liên kết không mâu thuẫn; không có chặn; tham chiếu niêm phong có định danh phiên bản | Bản chụp metadata, người kiểm tra, thời điểm, phiên bản | Giữ nháp, ghi lỗi hành chính |
| Ghi yêu cầu chuyển SIM | `SIM-ROUTER` | Đã xác nhận; phiên bản khớp; đích có trong danh mục mô phỏng; quyền còn hiệu lực; không có lần chuyển chưa kết thúc | Một khóa yêu cầu logic và bản ghi lần chuyển | Giữ đã xác nhận, không phát yêu cầu mới |
| Xác nhận → đã chuyển SIM | Bộ xác thực sự kiện mô phỏng | Biên nhận khớp đủ mã hồ sơ, phiên bản, đích, khóa yêu cầu và kết quả chấp nhận | Biên nhận gắn với hồ sơ | Cách ly sự kiện, mở ngoại lệ; không đổi trạng thái |
| Đã chuyển SIM → đóng | `SIM-CLOSER` | Biên nhận hợp lệ; không còn ngoại lệ hành chính; có kết quả đóng phù hợp | Sự kiện đóng, người đóng, lý do và phiên bản cuối | Giữ đã chuyển; chỉ rõ mục còn thiếu |
| Nháp/xác nhận → đóng vô hiệu hành chính | `SIM-CONTROLLER` | Chưa cam kết yêu cầu chuyển; có lý do và phê duyệt riêng | Sự kiện vô hiệu và kết quả đóng tương ứng | Nếu còn bất định về lần chuyển, giữ chặn để đối soát |

Quy tắc “khác người tạo” là giả định phân tách trách nhiệm của bài. Với hệ thống thực, BA phải làm rõ phân quyền được tổ chức phê duyệt; không biến ví dụ này thành quy tắc pháp lý phổ quát.

### 4.1. Chặn hành chính không phải trạng thái chuyên môn

Một cờ `administrative_hold` đi kèm trạng thái chính và lý do có cấu trúc, chẳng hạn:

- `IDENTITY_LINK_UNRESOLVED`: liên kết định danh chưa được người có quyền xác minh.
- `ROUTING_RECEIPT_UNCERTAIN`: chưa biết yêu cầu giả lập đã được hàng đợi ghi nhận hay chưa.
- `VERSION_MISMATCH`: sự kiện không khớp phiên bản đang theo dõi.
- `ACCESS_REVOKED`: vai trò hiện tại không còn được thao tác.

Cờ chặn làm điều kiện chuyển không đạt, không đổi nghĩa của nhãn chính và không biến thành nhận xét về tình trạng người bệnh. Lịch sử phải lưu lần đặt, gỡ chặn, người chịu trách nhiệm và căn cứ; không chỉ ghi giá trị cờ mới nhất.

## 5. Phiên bản, gửi lặp và chứng cứ tiếp nhận

### 5.1. Không dùng “lưu thành công” thay cho chứng cứ đầu nhận

Trong bộ mô phỏng có ba mốc riêng:

1. Hồ sơ xác nhận hành chính được lưu tại nguồn.
2. Yêu cầu định tuyến giả lập được cam kết với khóa `ROUTE-SIM-003-A`.
3. Hàng đợi `QUEUE-SIM-A` phát biên nhận hợp lệ cho chính yêu cầu đó.

Mốc 1 không chứng minh mốc 2, mốc 2 không chứng minh mốc 3. Nhãn “đã chuyển tới hàng đợi giả lập” chỉ tương ứng với mốc 3. Biên nhận chỉ xác nhận nhận vỏ hành chính, không xác nhận nội dung chuyên môn được mở hoặc xử lý.

### 5.2. Quy tắc cho lặp và bất định

- Hai lần bấm cùng một ý định chỉ gắn với **một khóa yêu cầu logic**. Lần thử được ghi riêng nhưng không tạo thêm hồ sơ theo dõi hoặc thêm lần chuyển nghiệp vụ.
- Khi hết thời gian chờ nhưng chưa có bằng chứng kết quả, giữ `CONFIRMED_ADMIN`, đặt chặn bất định và không tạo khóa logic mới để “thử cho nhanh”.
- Biên nhận lặp đúng cùng định danh chỉ được ghi nhận một lần về hiệu lực nghiệp vụ; vẫn có thể lưu số lần sự kiện được quan sát.
- Biên nhận đến muộn chỉ được chấp nhận khi khớp yêu cầu còn hiệu lực, phiên bản đóng băng và đích. Không được dùng biên nhận của bản cũ để hoàn tất bản mới.
- Nếu biên nhận mâu thuẫn hoặc không chứng minh được nguồn mô phỏng hợp lệ, cách ly để kiểm tra hành chính. Không đổi trạng thái theo nội dung tự khai của sự kiện.

### 5.3. Dữ liệu minh họa, không phải lệnh hay thông điệp gửi thật

```json
{
  "simulation_only": true,
  "administrative_case_id": "HC-SIM-003",
  "logical_order_id": "DT-SIM-003",
  "administrative_revision": 3,
  "confirmed_snapshot_revision": 2,
  "patient_record_ref": "NB-SIM-041",
  "encounter_ref": "LK-SIM-105",
  "sealed_content_ref": "SEALED-SIM-003/v1",
  "administrative_state": "CONFIRMED_ADMIN",
  "administrative_hold": "ROUTING_RECEIPT_UNCERTAIN",
  "routing_request_id": "ROUTE-SIM-003-A",
  "simulated_queue_id": "QUEUE-SIM-A",
  "receipt_id": null
}
```

Ở đây `administrative_revision` tăng theo thay đổi vỏ theo dõi; `confirmed_snapshot_revision` cố định ở bản metadata đã kiểm tra để biên nhận có đối tượng đối chiếu ổn định. Không đòi biên nhận mang phiên bản vỏ hiện tại nếu phiên bản đó chỉ tăng do ghi lần chờ. Tham chiếu niêm phong được giữ nguyên, không có nội dung đằng sau trong bộ học liệu.

Các mã `SIM` là chuỗi tổng hợp không trỏ tới cá nhân, tài liệu hay hệ thống thật. Không có địa chỉ mạng để gửi dữ liệu. Ngay cả tham chiếu và dấu vết hành chính cũng phải có phân quyền trong thiết kế; bỏ nội dung chuyên môn không tự động làm metadata hết nhạy cảm.

### 5.4. Sửa sau xác nhận không được âm thầm thay bản chụp

Theo giả định bài học, bản chụp đã xác nhận không được sửa tại chỗ. Nếu phát hiện sai liên kết:

- Trước khi có yêu cầu chuyển: đặt chặn; người có quyền đánh dấu vô hiệu hồ sơ hành chính cũ theo bảng chuyển và tạo hồ sơ thay thế có liên kết nguồn gốc, bắt đầu lại từ nháp.
- Khi yêu cầu chuyển đã cam kết nhưng chưa rõ kết quả: giữ hồ sơ cũ và chặn; không tạo luồng chuyển thay thế đang hoạt động song song. Chỉ ghi nhận vấn đề hành chính để đối soát trong bộ mô phỏng.
- Sau khi đã chuyển hoặc đóng: không quay lùi trạng thái và không tự gửi một hồ sơ thay thế. Tạo hồ sơ ngoại lệ hành chính tham chiếu bản cũ; mọi xử lý ngoài phạm vi bài không được suy diễn từ trạng thái.

Một tham chiếu niêm phong đổi phiên bản cũng không được tự gắn vào bản đã xác nhận. Bài chỉ phát hiện thay đổi định danh phiên bản và giữ chặn, không diễn giải nội dung thay đổi.

## 6. Quyền truy cập và trách nhiệm mỗi bên

| Vai trò trong cơ sở SIM | Được làm trong bài | Không được làm |
|---|---|---|
| `SIM-CREATOR` | Tạo, sửa metadata nháp trong cơ sở được giao | Tự xác nhận bản mình tạo, đọc lớp niêm phong, sửa bản đã xác nhận |
| `SIM-CONTROLLER` | Kiểm tra liên kết hành chính, xác nhận, duyệt vô hiệu trước chuyển | Phê duyệt nội dung chuyên môn hoặc dùng vô hiệu hành chính thay hủy đơn chuyên môn |
| `SIM-ROUTER` | Ghi ý định chuyển tới đích trong danh mục mô phỏng | Chuyển tới đích thật, mở nội dung niêm phong, tự xác nhận biên nhận |
| `SIM-QUEUE` | Tạo biên nhận thử nghiệm cho hồ sơ đúng đích và đúng phiên bản | Diễn giải hoặc xử lý nội dung chuyên môn |
| `SIM-CLOSER` | Đóng theo dõi khi đủ bằng chứng hành chính | Đóng để che mất ngoại lệ, xác nhận đã nhận thuốc hoặc tự xóa công nợ |
| `SIM-FINANCE` | Xem liên kết chứng từ và phần nghĩa vụ tài chính được cấp quyền | Đổi trạng thái đơn dựa vào việc đã thu tiền, truy cập nội dung niêm phong |
| `SIM-AUDITOR` | Đọc lịch sử hành chính cần thiết theo phạm vi được duyệt | Chỉnh sửa lịch sử hoặc mặc nhiên xem toàn bộ dữ liệu người bệnh |

Quyền cần xét theo cơ sở giả lập, mục đích, đối tượng và thời điểm thao tác, không chỉ theo tên vai trò. Có vai trò đúng nhưng thuộc cơ sở khác vẫn bị từ chối. Người bị thu hồi quyền không được hoàn tất thao tác từ màn hình đã mở trước đó. Kết quả từ chối phải có dấu vết tối thiểu và không trả về dữ liệu ngoài quyền.

Trong mô hình này, chuyển trạng thái và bằng chứng đi kèm được cam kết cùng nhau ở lớp hành chính: không chấp nhận “đã chuyển” nhưng mất biên nhận hoặc “đã đóng” nhưng không có người đóng. Đây là yêu cầu nhất quán dữ liệu, không phải chỉ dẫn xử lý chuyên môn.

## 7. Tách trạng thái đơn khỏi viện phí và quyền lợi bảo hiểm

Đơn đã chuyển không chứng minh có khoản được thu; đơn đã đóng không chứng minh người bệnh hoặc bên bảo hiểm hết nghĩa vụ. Các giá trị tài chính phải xuất phát từ chứng từ và quyết định phân bổ tương ứng, không từ suy luận về bốn trạng thái hành chính.

Ví dụ **độc lập về viện phí**, chỉ liên kết cùng lượt `LK-SIM-105`; không mô tả giá thuốc hay hoạt động cấp phát:

| Khoản mục giả lập | Người bệnh chịu | Bên bảo hiểm giả lập chịu | Tổng |
|---|---:|---:|---:|
| Phí dịch vụ hành chính hợp lệ ban đầu | 240.000 VND | 360.000 VND | 600.000 VND |
| Điều chỉnh giảm do hủy một dịch vụ riêng, đã được duyệt | 40.000 VND | 60.000 VND | 100.000 VND |
| Nghĩa vụ ròng còn lại | 200.000 VND | 300.000 VND | 500.000 VND |

Giả sử người bệnh đã trả 240.000 VND trước điều chỉnh; sau đó có chứng từ hoàn 40.000 VND đã hoàn tất. Thu ròng người bệnh = 240.000 − 40.000 = **200.000 VND**, phần người bệnh còn phải trả bằng 0. Bảo hiểm giả lập chưa trả nên công nợ của bên đó là **300.000 VND**. Tổng nghĩa vụ 500.000 = thu ròng 200.000 + phải thu 300.000.

Không cộng khoản giảm nghĩa vụ 100.000 VND thành tiền mặt đã hoàn 100.000 VND: trong giả định này chỉ 40.000 VND đã được trả lại người bệnh, còn 60.000 VND làm giảm khoản phải thu bảo hiểm. Nếu chứng từ hoàn chưa hoàn tất thì phải ghi khoản phải trả lại người bệnh, không được báo đã hoàn.

Hồ sơ `HC-SIM-003` có thể đã đóng theo dõi định tuyến trong khi phần phải thu bảo hiểm vẫn còn. Ngược lại, hoàn tất thu tiền không làm hồ sơ đủ điều kiện chuyển hoặc đóng. Nếu mô hình cơ sở cần điều kiện tài chính để chặn một bước hành chính, phải ghi rõ đó là giả định được phê duyệt, không tự gắn trong bài này. Các tỷ lệ và số tiền trên chỉ phục vụ tính toán giả lập, không đại diện quyền lợi bảo hiểm thực tế.

## 8. Sản phẩm mẫu: bấm chuyển hai lần nhưng chỉ một hồ sơ được tiếp nhận

### 8.1. Dữ kiện và mục tiêu

Cơ sở giả lập `CS-SIM-01` có hồ sơ người bệnh `NB-SIM-041`, lịch hẹn `LH-SIM-071`, lượt khám `LK-SIM-105`, đơn logic `DT-SIM-003` và hồ sơ hành chính `HC-SIM-003`. Nội dung chuyên môn chỉ được biểu diễn bằng `SEALED-SIM-003/v1`. Đích duy nhất của ca là hàng đợi mô phỏng `QUEUE-SIM-A`.

Người tạo `NV-SIM-01` và người kiểm tra hành chính `KS-SIM-02` khác nhau. Người đóng `KS-SIM-03` được cấp quyền tại đúng cơ sở. Không có thông tin người bệnh thật và không có tương tác với nhà thuốc thật.

Mục tiêu là chứng minh một ý định định tuyến chỉ tạo một hiệu lực tiếp nhận; không phải chứng minh điều gì đã diễn ra với đơn thuốc ngoài mô hình hành chính.

### 8.2. Dòng sự kiện

| Mốc tương đối | Sự kiện giả lập | Trạng thái sau xử lý | Bằng chứng hoặc điều kiện |
|---|---|---|---|
| T0 | Tạo hồ sơ hành chính bản 1 | `DRAFT_ADMIN` | Có mã ngữ cảnh, người tạo; lớp chuyên môn không được đọc |
| T1 | Người kiểm tra khác người tạo xác nhận | `CONFIRMED_ADMIN` | Bản chụp xác nhận 2 được giữ cố định |
| T2 | Hai lần bấm chuyển cho cùng ý định | `CONFIRMED_ADMIN` | Cùng khóa `ROUTE-SIM-003-A`; chỉ một yêu cầu logic được cam kết |
| T3 | Hết thời gian chờ, chưa có biên nhận | `CONFIRMED_ADMIN` | Đặt chặn `ROUTING_RECEIPT_UNCERTAIN`; không báo đã chuyển |
| T4 | Bộ mô phỏng đưa vào biên nhận `BN-SIM-003-A` khớp hồ sơ, bản chụp 2 và đích A | `ROUTED_SIM` | Đối soát được bất định, ghi gỡ chặn và biên nhận hợp lệ |
| T5 | Cùng biên nhận đến lần thứ hai | `ROUTED_SIM` | Không tạo hiệu lực tiếp nhận thứ hai; có thể tăng số lần quan sát |
| T6 | Người đóng kiểm tra đủ chứng cứ và không còn ngoại lệ hành chính | `CLOSED_ADMIN` | Kết quả đóng `ROUTING_TRACKING_COMPLETE`, tham chiếu biên nhận, lịch sử được giữ |

### 8.3. Điểm thiết kế cần nghiệm thu

- **Một ý định, một hiệu lực:** tra `DT-SIM-003` thấy đúng một hồ sơ hành chính đang xét. Giữ khóa logic khi bấm lặp để tránh nhân đôi luồng theo dõi, còn từng lần thử vẫn có lịch sử riêng.
- **Trạng thái theo chứng cứ:** sau T3, giao diện hiển thị “đã xác nhận hành chính, đang đối soát biên nhận”, không hiển thị “đã cấp phát” hay “đã hoàn tất đơn”. Chọn cách này vì hết thời gian chờ không chứng minh đầu nhận đã nhận hay chưa nhận.
- **Bản chụp cố định:** sau T4, chỉ có một biên nhận có hiệu lực cho bộ khóa hồ sơ, bản chụp xác nhận, đích và ý định định tuyến. So theo bản chụp thay vì phiên bản vỏ hiện tại để việc ghi chờ không làm mất khả năng đối chiếu biên nhận hợp lệ.
- **Đóng có kết quả, tài chính độc lập:** sau T6, báo cáo đóng phân loại đúng kết quả; nếu liên kết ví dụ tài chính cùng lượt thì vẫn có khoản phải thu bảo hiểm 300.000 VND. Cách tách này tránh ghi nhận tiền chưa thu chỉ vì hồ sơ đã đóng.
- **Giới hạn quyền theo mục đích:** toàn bộ ca không có quyền, nội dung hay sự kiện chứng minh xử lý chuyên môn. Chỉ dùng metadata cần thiết vì truy vết hành chính không cần mở lớp niêm phong.

### 8.4. Các nhánh ngoại lệ

| Nhánh thay cho T4/T6 | Kết quả đúng trong mô hình |
|---|---|
| Biên nhận mang bản chụp 1 thay vì 2 | Cách ly, giữ trạng thái xác nhận; không gỡ chặn chỉ vì mã đơn khớp |
| Biên nhận mang đích `QUEUE-SIM-B` | Không công nhận cho đích A; tạo ngoại lệ hành chính |
| Người đóng thuộc `CS-SIM-02` | Từ chối do sai phạm vi quyền; giữ đã chuyển |
| Người dùng muốn đánh dấu vô hiệu sau T2 vì chưa thấy biên nhận | Từ chối nhánh vô hiệu trước chuyển vì yêu cầu đã cam kết; tiếp tục giữ chặn bất định |
| Sự kiện mới xuất hiện sau khi đã đóng | Gắn quan sát hoặc ngoại lệ vào lịch sử; không tự mở lại và không ghi đè kết quả đóng |

### 8.5. Bộ tiêu chí nghiệm thu và đầu ra cuối ca

Bộ dưới đây là sản phẩm đặc tả hoàn chỉnh cho ca T0–T6, chỉ dùng để rà soát bằng dữ liệu giấy hoặc bộ mô phỏng đóng. Mọi mã được hiểu trong đúng cơ sở `CS-SIM-01`; các điều kiện quyền và liên kết ở phần 4 vẫn bắt buộc.

| Mã | Given — Bối cảnh | When — Sự kiện học tập | Then — Đầu ra kiểm chứng được |
|---|---|---|---|
| AC-01 | T0 có bản nháp 1, người kiểm tra khác người tạo và đủ quyền | Kiểm tra metadata đạt ở T1 | Lưu bản chụp xác nhận 2; trạng thái `CONFIRMED_ADMIN`; giữ tham chiếu niêm phong `SEALED-SIM-003/v1` |
| AC-02 | Hồ sơ đã xác nhận, đúng đích A, chưa có yêu cầu đang chờ | Hai lần bấm cùng ý định ở T2 | Có đúng một yêu cầu logic `ROUTE-SIM-003-A`; chưa có biên nhận nên chưa vào `ROUTED_SIM` |
| AC-03 | Yêu cầu đã cam kết, chưa biết kết quả | Hết thời gian chờ ở T3 | Giữ `CONFIRMED_ADMIN`; lưu chặn bất định và lịch sử; không cho đóng vô hiệu |
| AC-04 | Hồ sơ còn chờ đối soát, yêu cầu vẫn hiệu lực | Biên nhận `BN-SIM-003-A` ở T4 khớp hồ sơ, bản chụp 2, khóa yêu cầu, đích A và kết quả chấp nhận | Ghi biên nhận, chứng cứ gỡ chặn và `ROUTED_SIM` cùng nhau; không diễn giải nội dung niêm phong |
| AC-05 | Biên nhận T4 đã có hiệu lực | Cùng biên nhận được quan sát lại ở T5 | Giữ một hiệu lực tiếp nhận, không tăng số chuyển thành công; dấu vết quan sát lặp không bị xóa |
| AC-06 | Có biên nhận hợp lệ, không còn ngoại lệ, người đóng đủ quyền | Đóng theo dõi ở T6 | Lưu `CLOSED_ADMIN`, kết quả `ROUTING_TRACKING_COMPLETE`, chủ thể đóng `KS-SIM-03` và tham chiếu biên nhận; không thay chứng từ tài chính |
| AC-07 | Thay T4 bằng biên nhận bản chụp 1 hoặc đích B | Rà soát bộ khóa không đạt | Cách ly sự kiện; giữ xác nhận và chặn; không dùng mã đơn trùng làm bằng chứng đủ |
| AC-08 | Đã chuyển nhưng chủ thể đóng thuộc `CS-SIM-02` | Yêu cầu đóng được ghi nhận | Từ chối do sai phạm vi, giữ `ROUTED_SIM`, lưu dấu vết từ chối tối thiểu không lộ dữ liệu ngoài quyền |

**Bản ghi kết thúc ca đạt:** `HC-SIM-003` / `DT-SIM-003`; bản chụp xác nhận **2**; một yêu cầu `ROUTE-SIM-003-A` tới `QUEUE-SIM-A`; một biên nhận có hiệu lực `BN-SIM-003-A`; trạng thái `CLOSED_ADMIN`; kết quả đóng `ROUTING_TRACKING_COMPLETE`; người đóng `KS-SIM-03`; không còn chặn hoặc ngoại lệ hành chính chưa giải quyết. Lịch sử từ T0 tới T6 vẫn đầy đủ, kể cả thời gian bất định và lần quan sát lặp. Bản ghi này không phải đơn thuốc, xác nhận cấp phát hay thông điệp gửi tới một nơi nhận thật.

## 9. Những sự kiện liên quan không được tự kéo trạng thái đi theo

### 9.1. Đặt trùng lịch

Hai lịch hẹn `LH-SIM-071` và `LH-SIM-072` bị nghi trùng không chứng minh có hai lượt khám hoặc hai đơn trùng. Bộ mô phỏng ghi ngoại lệ lịch hẹn và chỉ chặn hồ sơ hành chính nếu liên kết đang dùng chưa rõ. Không xóa đơn chỉ vì tên người bệnh giống nhau; không tự nhân đôi yêu cầu định tuyến theo số lịch hẹn.

### 9.2. Hồ sơ người bệnh trùng và gộp có duyệt

`NB-SIM-041` và `NB-SIM-099` là cặp nghi trùng. Trước khi người có quyền phê duyệt gộp, bài không coi hai mã là một. Khi có quyết định gộp giả lập, lưu mã nguồn, mã đích, mã quyết định, người duyệt và thời điểm; không ghi đè lịch sử của bản đã xác nhận bằng mã mới.

Ở lớp tra cứu có thể hiển thị liên kết định danh hiện hành kèm dấu vết nguồn, nhưng biên nhận cũ vẫn gắn với bản chụp đã dùng. Quyền truy cập phải được đánh giá lại theo liên kết mới; gộp hồ sơ không tự mở rộng quyền. Nếu chưa xác định đúng phạm vi đối tượng, đặt chặn hành chính thay vì tiếp tục định tuyến.

### 9.3. Hủy dịch vụ đã thu tiền

Hủy `CD-SIM-009` là sự kiện của dịch vụ, không phải nút đóng `HC-SIM-003`. Chứng từ điều chỉnh nghĩa vụ, hoàn tiền và trạng thái hoàn phải theo dõi riêng như phần 7. Không dùng “đơn đã đóng” làm chứng từ hủy hoặc hoàn. Nếu liên kết hành chính bị ảnh hưởng, ghi ngoại lệ có người chịu trách nhiệm; không suy ra quyết định chuyên môn.

### 9.4. Điều chỉnh kết quả có phiên bản

`KQ-SIM-009/v1` được thay thế bởi `KQ-SIM-009/v2` ở phân hệ kết quả giả lập. Lớp hành chính chỉ nhận biết có phiên bản mới và giữ tham chiếu nguồn gốc. Không đọc kết quả, không tự sửa tham chiếu niêm phong, không tự tạo hoặc chuyển đơn mới. Sự kiện điều chỉnh không xóa dấu vết phiên bản từng được liên kết và không làm biên nhận cũ trở thành biên nhận của phiên bản khác.

## 10. Dấu vết tối thiểu và báo cáo vận hành

### 10.1. Nhật ký phải trả lời được câu hỏi gì?

Một sự kiện hành chính cần đủ để trả lời: ai hoặc thành phần mô phỏng nào đã làm gì, trên hồ sơ nào, với phiên bản nào, tại cơ sở nào, vì lý do gì và thành công hay bị từ chối. Trường tối thiểu của thiết kế học tập gồm:

- Mã sự kiện, mã hồ sơ hành chính, đơn logic và cơ sở giả lập.
- Loại thao tác; trạng thái trước/sau, hoặc chỉ rõ không đổi trạng thái nếu bị từ chối.
- Phiên bản vỏ trước/sau và bản chụp xác nhận được tham chiếu.
- Mã vai trò/chủ thể giả lập, mục đích, thời điểm ghi nhận và thời điểm sự kiện nếu khác nhau.
- Mã lý do, khóa yêu cầu định tuyến, mã đích, mã biên nhận nếu có.
- Liên kết sự kiện gốc khi ghi sửa sai, gộp định danh hoặc phát hiện sự kiện lặp.

Không ghi nội dung chuyên môn, bản giải niêm phong hoặc dữ liệu thừa vào nhật ký. Sửa sai bằng sự kiện bổ sung liên kết bản gốc, không xóa lịch sử để làm báo cáo đẹp hơn. Nhật ký cũng có phân quyền và chính sách lưu giữ riêng; bài không tự đặt thời hạn pháp lý.

HL7 FHIR R4 phân biệt `Task.status` với sắc thái nghiệp vụ trong `Task.businessStatus`; cách phân biệt này hữu ích khi BA không muốn gộp mọi ý nghĩa vào một nhãn. Tuy nhiên, bốn mã của bài là mô hình cục bộ, **không được chép trực tiếp vào trường FHIR** và không phải ánh xạ trạng thái đơn thuốc. [Tham khảo định nghĩa Task R4](https://hl7.org/fhir/R4/task-definitions.html).

FHIR R4 mô tả AuditEvent cho nhật ký sự kiện an ninh, còn Provenance ghi ngữ cảnh tạo hoặc thay đổi phiên bản dữ liệu. Bài vận dụng sự phân biệt giữa “ai đã truy cập/thao tác” và “bản này bắt nguồn từ đâu”; không tuyên bố cấu trúc nhật ký học tập đã tuân thủ chuẩn trao đổi. [AuditEvent R4](https://hl7.org/fhir/R4/auditevent.html), [Provenance R4](https://hl7.org/fhir/R4/provenance.html).

### 10.2. Chỉ số không gây hiểu nhầm

| Chỉ số hành chính | Cách đếm trong bộ mô phỏng | Cách diễn giải cần tránh |
|---|---|---|
| Hồ sơ đang nháp | Số hồ sơ hành chính ở `DRAFT_ADMIN` tại thời điểm chụp | Số người bệnh chưa được xử lý chuyên môn |
| Đang chờ chứng cứ định tuyến | Số hồ sơ đã xác nhận có yêu cầu chưa có kết quả chắc chắn | Số đơn đã chuyển thành công |
| Đã chuyển SIM | Số yêu cầu logic có biên nhận hợp lệ, không đếm lại biên nhận lặp | Số thuốc đã giao hoặc số người bệnh đã nhận |
| Đóng hoàn tất định tuyến | Số hồ sơ đóng với `ROUTING_TRACKING_COMPLETE` | Tất cả hồ sơ đóng, kể cả vô hiệu hành chính |
| Đóng vô hiệu trước chuyển | Số hồ sơ đóng với `ADMIN_VOID_BEFORE_ROUTING` | Một phần của tỷ lệ chuyển thành công |
| Chờ xử lý bất định | Số hồ sơ còn chặn `ROUTING_RECEIPT_UNCERTAIN` | Lỗi đã tự hết vì hết thời gian chờ |

Khi tính thời gian chờ biên nhận, điểm bắt đầu là thời điểm cam kết yêu cầu logic; điểm kết thúc là lúc ghi nhận biên nhận hợp lệ. Hồ sơ chưa có biên nhận được báo tuổi chờ riêng, không tính bằng 0. Báo cáo theo hồ sơ tại một thời điểm và báo cáo sự kiện trong một khoảng phải có tên và mẫu số riêng để không cộng trùng.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả nghiệp vụ | Cách sửa yêu cầu |
|---|---|---|
| Dùng một trạng thái “hoàn tất” chung | Lẫn đóng hành chính, tài chính và chuyên môn | Đặt tên trạng thái theo lớp trách nhiệm, thêm kết quả đóng |
| Đổi sang “đã chuyển” ngay khi bấm | Báo thành công dù chưa có chứng cứ hàng đợi nhận | Chỉ chuyển sau biên nhận hợp lệ theo quy ước bài |
| Bấm lại tạo khóa mới khi còn bất định | Có nhiều luồng theo dõi cùng một ý định | Giữ khóa logic, tách lần thử, đối soát trước khi tạo ý định khác |
| So biên nhận chỉ theo mã đơn | Có thể công nhận nhầm bản hoặc nhầm đích | So đủ hồ sơ, bản chụp, khóa yêu cầu, đích và tính hợp lệ sự kiện |
| Gộp hồ sơ bằng cách sửa toàn bộ mã quá khứ | Mất nguồn gốc và không khớp biên nhận cũ | Lưu quyết định gộp, giữ tham chiếu lịch sử, quản lý liên kết hiện hành riêng |
| Cho người thu tiền đóng theo việc đã thu | Trộn quyền và bỏ sót bất định định tuyến | Tách vai trò tài chính, chứng từ và điều kiện đóng hành chính |
| Mở nội dung chuyên môn để kiểm tra một lỗi metadata | Vượt mục đích và phạm vi truy cập bài học | Kiểm tra bằng tham chiếu, phiên bản, quyền và dấu vết hành chính |
| Cho đóng vô hiệu khi có yêu cầu chưa rõ kết quả | Che khuất một hồ sơ có thể đã được tiếp nhận | Chặn đóng, ghi bất định, không coi thiếu biên nhận là bằng chứng chưa nhận |

## Bài thực hành

Sáu bài độc lập, không nối tiếp dữ kiện hoặc cộng dồn tiền giữa các bài. Mọi mã đều giả lập; lớp chuyên môn chỉ có tham chiếu niêm phong, không có nội dung hoặc thao tác liên hệ thật.

### Bài 1 — Phân loại xác nhận hành chính

**Đầu vào:** `HC-SIM-EX01` đang nháp bản 1 tại `CS-SIM-01`, người tạo `NV-SIM-A`. Không có chặn và liên kết hợp lệ. Lần đầu chính người tạo yêu cầu xác nhận; lần sau `KS-SIM-B`, khác người tạo và đủ quyền trong cùng cơ sở, kiểm tra đạt rồi lưu bản chụp 2. Chưa có yêu cầu chuyển.

**Đầu ra:** lập bảng hai lần xử lý gồm chấp nhận/từ chối, trạng thái sau và chứng cứ cần lưu. Nêu một điều không được suy ra từ lần xác nhận đạt.

### Bài 2 — Biên nhận sai phiên bản hoặc đích

**Đầu vào:** ca B độc lập: `HC-SIM-B01`, bản chụp 5, đích `QUEUE-SIM-B`, khóa `ROUTE-SIM-B01`. Hồ sơ đang `CONFIRMED_ADMIN`, đã cam kết yêu cầu và chờ biên nhận. Biên nhận thứ nhất khớp mọi mã nhưng mang bản chụp 4; biên nhận thứ hai khớp bản chụp 5 nhưng mang đích `QUEUE-SIM-C`. Nguồn sự kiện mô phỏng hợp lệ nhưng chưa có biên nhận nào khớp đủ.

**Đầu ra:** một bảng hai dòng ghi trạng thái, cách xử lý sự kiện và bằng chứng còn thiếu sau mỗi lần. Không mở lớp niêm phong để giải thích sai lệch metadata.

### Bài 3 — Không biến bất định thành vô hiệu

**Đầu vào:** `HC-SIM-C01` đang `CONFIRMED_ADMIN`, bản chụp 3. Yêu cầu `ROUTE-SIM-C01` đã cam kết tới `QUEUE-SIM-C` nhưng chưa rõ kết quả; có chặn `ROUTING_RECEIPT_UNCERTAIN`. Người kiểm tra đúng quyền muốn đóng vô hiệu vì “chưa thấy biên nhận nghĩa là chưa chuyển”.

**Đầu ra:** quyết định chấp nhận/từ chối, đúng một lý do hành chính, trạng thái và chặn còn lại. Nêu một việc cần đối soát trước khi đưa ra kết luận, không suy đoán chuyên môn.

### Bài 4 — Một hiệu lực từ hai lần quan sát

**Đầu vào:** `HC-SIM-D01` đang xác nhận, bản chụp 6, khóa `ROUTE-SIM-D01`, đích `QUEUE-SIM-D`. Một biên nhận mô phỏng hợp lệ khớp đủ bộ khóa đến, rồi chính biên nhận ấy đến lần nữa. Việc đối soát đã giải quyết hết bất định. Người đóng đủ quyền nhưng hồ sơ chưa có kết quả đóng và sự kiện đóng.

**Đầu ra:** số hiệu lực tiếp nhận, trạng thái sau mỗi lần quan sát, điều kiện còn phải ghi nhận trước khi đóng và hai bằng chứng cần giữ để giải thích vì sao báo cáo không đếm đôi.

### Bài 5 — Đóng hành chính không phải hoàn tiền

**Đầu vào:** `HC-SIM-E01` đã đóng hoàn tất định tuyến. Một khoản phí dịch vụ độc lập có nghĩa vụ sau điều chỉnh: người bệnh 150.000 VND, bảo hiểm giả lập 250.000 VND. Người bệnh đã nộp 180.000 VND; có khoản phải hoàn 30.000 VND nhưng chứng từ hoàn chưa hoàn tất. Bảo hiểm chưa trả.

**Đầu ra:** bảng thu thực tế, khoản phải hoàn, khoản phải thu từng bên và phương trình cân đối nghĩa vụ ròng. Trả lời có thể dùng `CLOSED_ADMIN` để đánh dấu hoàn xong hay không và phân biệt với thu ròng sau khi hoàn hoàn tất.

### Bài 6 — Thiết kế xử lý sự kiện sau đóng

**Đầu vào:** `HC-SIM-F01` đã đóng, bản chụp xác nhận vẫn giữ `KQ-SIM-B/v1` và tham chiếu niêm phong cũ. Phân hệ kết quả chỉ báo có `KQ-SIM-B/v2`, không gửi nội dung. Có đề nghị gộp `NB-SIM-F1` vào `NB-SIM-F2` nhưng chưa được duyệt. Chủ thể thuộc `CS-SIM-02` yêu cầu sửa hồ sơ vốn thuộc `CS-SIM-01`. Không có quyết định cấp thêm quyền.

**Đầu ra:** lập bảng ba sự kiện với trạng thái giữ lại, dấu vết hành chính được phép ghi bởi thành phần đúng quyền và thao tác bị từ chối. Kèm hai tiêu chí nghiệm thu bảo đảm sự kiện kết quả mới không tự mở lại hoặc tạo/chuyển đơn mới; không đọc kết quả hay tự đổi lớp niêm phong.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. Lần một từ chối, giữ `DRAFT_ADMIN`, lưu lý do người xác nhận trùng người tạo; không tạo bản chụp xác nhận. Lần hai chấp nhận, vào `CONFIRMED_ADMIN`, lưu bản chụp 2 cùng người kiểm tra và sự kiện xác nhận. Không được suy ra có phê duyệt chuyên môn hoặc đầu nhận đã nhận, vì đây chỉ là kiểm tra metadata hành chính.
2. Sau cả hai sự kiện vẫn `CONFIRMED_ADMIN`, giữ chặn bất định và ghi ngoại lệ. Dòng một cách ly do bản chụp 4 thay vì 5; dòng hai cách ly do đích C thay vì B. Còn thiếu biên nhận hợp lệ khớp hồ sơ B01, bản chụp 5, khóa B01, đích B và kết quả chấp nhận cho yêu cầu còn hiệu lực. Hai biên nhận sai ở các trường khác nhau không thể ghép thành một biên nhận đúng.
3. Từ chối đóng vô hiệu: yêu cầu đã cam kết và còn bất định nên không đạt điều kiện “trước chuyển”. Giữ `CONFIRMED_ADMIN` và `ROUTING_RECEIPT_UNCERTAIN`; đối soát bằng chứng của chính khóa C01 tại hàng đợi mô phỏng C. Đủ quyền không thay thế được điều kiện trạng thái, và thiếu biên nhận không chứng minh chưa tiếp nhận.
4. Có một hiệu lực tiếp nhận; lần đầu vào `ROUTED_SIM`, lần hai giữ nguyên và chỉ thêm quan sát lặp. Trước đóng phải kiểm tra không còn ngoại lệ hành chính nào khác và quyền vẫn hiệu lực tại lúc thao tác; giải quyết bất định chưa đủ nếu còn ngoại lệ khác. Đồng thời lưu kết quả `ROUTING_TRACKING_COMPLETE` và sự kiện đóng với người đóng, lý do, phiên bản cuối, tham chiếu chứng cứ. Giữ biên nhận gốc cùng liên kết quan sát lặp tới cùng khóa logic để người rà soát phân biệt hai lần thấy với một lần có hiệu lực.
5. Thực nhận người bệnh 180.000 VND; phải hoàn 30.000 VND; phải thu người bệnh 0; phải thu bảo hiểm 250.000 VND; chưa thu tiền bảo hiểm. Nghĩa vụ ròng 400.000 = 180.000 + 250.000 − 30.000 VND. Không dùng `CLOSED_ADMIN` thay chứng từ hoàn vì nó chỉ kết thúc theo dõi định tuyến. Chỉ khi khoản hoàn hoàn tất thì thu ròng người bệnh mới bằng 150.000 VND. Trong tình huống đề bài vẫn chưa hoàn, không được báo 30.000 VND là tiền đã hoàn.
6. Bảng xử lý gồm: (a) sự kiện có v2: giữ `CLOSED_ADMIN`, thành phần đúng quyền lưu thông báo phiên bản mới và liên kết nguồn gốc/ngoại lệ, không ghi đè bản chụp v1 hoặc sửa tham chiếu niêm phong; (b) đề nghị gộp chưa duyệt: giữ hai mã định danh riêng, lưu đề nghị theo quyền, không sửa mã lịch sử hoặc mở rộng quyền; (c) yêu cầu sửa từ cơ sở khác: từ chối, giữ trạng thái và lưu lý do tối thiểu, không trả dữ liệu ngoài quyền. Tiêu chí một: Given hồ sơ đã đóng, When chỉ nhận sự kiện v2, Then không có chuyển trạng thái hoặc yêu cầu định tuyến mới. Tiêu chí hai: Given v1 nằm trong bản chụp cũ, When ghi nhận có v2, Then v1 và lịch sử vẫn nguyên vẹn, không mở lớp niêm phong. Hai điều này giữ phân biệt giữa ghi nhận thay đổi hành chính với xử lý chuyên môn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `administrative_revision` có thể tăng trong khi `confirmed_snapshot_revision` không đổi?
2. Chỉ lưu tham chiếu mờ và metadata có làm dữ liệu tự động được phép công khai không? Vì sao?
3. Hai hồ sơ cùng `CLOSED_ADMIN` có luôn được cộng vào cùng số “định tuyến hoàn tất” không?
4. Một biên nhận đúng bộ khóa đến muộn có luôn được phép mở lại hồ sơ đã đóng không? Phân biệt với hồ sơ còn xác nhận và đang chờ đối soát.
5. Quyết định gộp định danh đã được duyệt có cho phép viết lại biên nhận quá khứ hoặc mặc nhiên cấp quyền rộng hơn không?
6. Vì sao “giảm nghĩa vụ bảo hiểm” và “hoàn tiền người bệnh” cần được báo cáo khác nhau, dù cùng xuất phát từ hủy một dịch vụ?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Phiên bản vỏ tăng khi có sự kiện theo dõi hoặc chặn mới, còn bản chụp đã xác nhận phải cố định để đối chiếu biên nhận. Dùng nhầm phiên bản vỏ mới nhất sẽ loại sai một biên nhận vốn khớp đúng bản chụp.
2. Không. Metadata vẫn liên kết hồ sơ, cơ sở, lượt và dấu vết hành vi; quyền phải xét theo mục đích, đối tượng, cơ sở và thời điểm. Không có nội dung chuyên môn chỉ là giới hạn dữ liệu, không phải giấy phép công khai.
3. Không. Phải lọc `closure_outcome`: chỉ `ROUTING_TRACKING_COMPLETE` thuộc số hoàn tất định tuyến; `ADMIN_VOID_BEFORE_ROUTING` là vô hiệu hành chính trước chuyển. Cộng chung sẽ thổi phồng tỷ lệ thành công.
4. Không. Hồ sơ còn xác nhận có thể ghi nhận biên nhận nếu yêu cầu vẫn hiệu lực, khớp đủ và bất định được đối soát. Hồ sơ đã đóng chỉ ghi quan sát/ngoại lệ theo quyền và giữ lịch sử, không tự mở lại. Đến muộn không bỏ qua điều kiện trạng thái.
5. Không. Quyết định gộp làm rõ liên kết định danh hiện hành, còn biên nhận cũ vẫn gắn bản chụp và mã nguồn tại thời điểm đó. Quyền phải được đánh giá lại theo phạm vi mới; việc gộp không tự tạo thêm thẩm quyền.
6. Giảm phần bảo hiểm chịu làm giảm khoản phải thu của bên bảo hiểm; hoàn tiền người bệnh là dòng tiền ra chỉ được ghi “đã hoàn” khi có chứng từ hoàn tất. Báo cáo chung thành tiền đã hoàn sẽ vừa sai đối tượng trả tiền vừa sai tình trạng thực hiện.

</details>

## Checklist trước khi xuất bản

- [ ] Chỉ có bốn trạng thái chính; mỗi trạng thái nêu được bằng chứng và điều không thể suy ra.
- [ ] Tách mã hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, kết quả, đơn logic và hồ sơ theo dõi; không đồng nhất do trùng lịch.
- [ ] Không có nội dung lớp niêm phong, tên thuốc, liều, đường dùng, người nhận hoặc địa chỉ kết nối thật trong mọi ví dụ và nhật ký.
- [ ] Bản chụp xác nhận được giữ cố định; thay đổi metadata sau xác nhận không ghi đè bản cũ.
- [ ] Bộ kiểm tra biên nhận đối chiếu đủ hồ sơ, bản chụp, khóa logic, đích, nguồn mô phỏng hợp lệ và kết quả chấp nhận.
- [ ] Bấm lặp/biên nhận lặp không tăng hiệu lực nghiệp vụ; hết thời gian chờ không được tự báo thành công hoặc tạo khóa mới.
- [ ] Mọi nhánh vô hiệu kiểm tra chưa cam kết yêu cầu; nhánh bất định vẫn giữ chặn và người chịu trách nhiệm đối soát.
- [ ] Kiểm tra quyền ở thời điểm thao tác theo đúng cơ sở và mục đích; có ca sai cơ sở hoặc thu hồi quyền bị từ chối mà không lộ dữ liệu.
- [ ] Gộp định danh chỉ sau phê duyệt; giữ mã nguồn, mã đích và quyết định; bản chụp/biên nhận quá khứ và liên kết kết quả có phiên bản không bị ghi đè.
- [ ] Mỗi lần đóng có kết quả và chứng cứ; sự kiện sau đóng không tự mở lại, tạo hoặc chuyển đơn mới và không suy ra cấp phát.
- [ ] Đối chiếu viện phí riêng từng bên, tách nghĩa vụ, thu thực tế, phải thu và phải hoàn; báo cáo chuyển thành công không cộng hồ sơ vô hiệu hoặc quan sát lặp.

## Tóm tắt

Một trạng thái chỉ đáng tin khi gắn với **đúng đối tượng, đúng lớp trách nhiệm và đúng chứng cứ**. Nháp còn sửa metadata; xác nhận đóng băng bản chụp hành chính; đã chuyển SIM cần biên nhận hợp lệ; đóng kết thúc theo dõi với kết quả rõ ràng. Không nhãn nào trong bốn nhãn này chứng minh xử lý chuyên môn, giao nhận hay tất toán. Giữ lớp chuyên môn niêm phong, giữ lịch sử phiên bản và tách viện phí là ba ranh giới xuyên suốt mô hình.

## Tài liệu tham khảo

- [HL7 FHIR R4 v4.0.1 — Task: Detailed Descriptions](https://hl7.org/fhir/R4/task-definitions.html): đối chiếu ý nghĩa trạng thái tác vụ và sắc thái nghiệp vụ, không phải danh mục mã trạng thái đơn thuốc của bài.
- [HL7 FHIR R4 v4.0.1 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo chức năng ghi sự kiện an ninh và truy cập.
- [HL7 FHIR R4 v4.0.1 — Provenance](https://hl7.org/fhir/R4/provenance.html): tham khảo nguồn gốc và liên kết phiên bản dữ liệu.

Các tài liệu chính thức trên được mở kiểm tra khi soạn bài. Bài cố định phiên bản R4 để người học đối chiếu cùng một nguồn; không khẳng định đây là phiên bản mới nhất hay thay thế phân tích yêu cầu tại cơ sở. Toàn bộ trạng thái cục bộ, vai trò, điều kiện, mã định danh, phí và biên nhận là dữ liệu thiết kế giả lập; không được dùng để tạo hoặc thực hiện một quy trình kê đơn, cấp phát hay liên hệ thật.
