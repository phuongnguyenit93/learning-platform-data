# Hết hạn bảo lãnh và chuyển trách nhiệm công nợ theo quy trình đã xác nhận

> **Trọng tâm bài học:** Tách trạng thái thời hạn, công việc rà soát và phiên bản phân bổ giả lập để mỗi thay đổi có đầu vào và dấu vết riêng. **Nguyên tắc cốt lõi:** Chỉ diễn giải thời hạn khi có đầu vào mờ đã được chấp nhận; chỉ ghi phân bổ mới khi có đầu vào phê duyệt riêng cho đúng phương án, phạm vi và bản nền, không suy ra phương án từ nhãn hết hạn.

> **Phạm vi bài học:** Mô hình hóa nghiệp vụ vận hành bằng dữ liệu giả lập. Hết thời gian hiệu lực của một bảo lãnh chỉ tạo thông tin về thời hạn; tự nó không xác lập khoản người bệnh phải trả, không điều kiện hóa việc chăm sóc, không chuyển tiền và không khởi động thu hồi công nợ. Cả việc gắn nhãn hết hạn mô phỏng lẫn việc phân loại lại đều cần đầu vào thẩm quyền mờ được phê duyệt sẵn cho đúng phạm vi. Mọi phân loại lại trong bài đều là **bản mô phỏng có phiên bản**; nhãn hết hạn không thay thế đầu vào cho phép ghi phương án phân bổ. Bài không xác định quyền lợi bảo hiểm, nghĩa vụ pháp lý, cách thu nợ, chẩn đoán hay điều trị.

## Mục tiêu học tập

- Phân biệt trạng thái thời hạn bảo lãnh, trạng thái hồ sơ rà soát và phiên bản phân bổ giả lập.
- Xác định đúng phạm vi dữ liệu bị tác động, không nhầm người bệnh với lượt khám hoặc chỉ định dịch vụ.
- Đặc tả một luồng phát hiện hết hạn chỉ đọc/ghi dấu vết vận hành, không tự tạo nghĩa vụ thanh toán.
- Mô tả bước ghi phân loại lại trong sandbox khi đã có phương án và đầu vào thẩm quyền được phê duyệt sẵn.
- Kiểm chứng bảo toàn tổng phân bổ, xử lý lặp, xung đột phiên bản và giữ nguyên dòng tiền trong tình huống mô phỏng.

## 1. Bài toán vận hành cần phân tích

Một cơ sở y tế có thể lưu nhiều loại thông tin cùng lúc: hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định dịch vụ, kết quả, bảng phí và chứng từ bảo lãnh thanh toán. Các đối tượng này liên quan nhưng không thay thế nhau. Khi đồng hồ đi qua thời điểm kết thúc hiệu lực của một bảo lãnh, hệ thống cần cho biết bảo lãnh nào đã hết hạn, phần việc nào đang chờ xử lý và ai được xem xét. Hệ thống không được suy ra ngay rằng toàn bộ chi phí phải chuyển cho người bệnh.

Vấn đề cốt lõi đối với người phân tích nghiệp vụ là tách được ba câu hỏi:

1. **Thời hạn:** Tại thời điểm đang xét, bản hiệu lực nào của bảo lãnh được hiển thị là đã hết hạn?
2. **Xử lý vận hành:** Có hồ sơ rà soát nào được mở, đang chờ đầu vào nào và ai đang phụ trách?
3. **Phân loại mô phỏng:** Đã có đầu vào thẩm quyền được phê duyệt trước cho một phương án phân bổ cụ thể chưa? Nếu có, phương án đó được ghi thành phiên bản nào, trên tập dòng phí nào?

Câu hỏi thứ ba không được trả lời bằng kết quả của câu hỏi thứ nhất. Việc xử lý thời hạn và việc ghi phiên bản phân bổ cần có sự kiện, quyền thao tác và bằng chứng đầu vào riêng.

## 2. Phân biệt các đối tượng trước khi xét hết hạn

| Đối tượng | Ý nghĩa trong bài | Không được suy ra |
|---|---|---|
| Hồ sơ người bệnh `PAT-SIM-31` | Định danh giả lập dùng để liên kết dữ liệu | Mọi lịch hẹn hay mọi khoản phí của cùng hồ sơ đều thuộc một bảo lãnh |
| Lịch hẹn `APT-SIM-31` | Một lần đặt thời gian đến cơ sở | Đã có lượt khám, đã dùng dịch vụ hoặc đã phát sinh phí |
| Lượt khám `ENC-SIM-31` | Ngữ cảnh tiếp nhận và thực hiện các công việc vận hành | Mọi chỉ định đều được bảo lãnh hoặc hết hạn bảo lãnh làm đóng lượt khám |
| Chỉ định `ORD-SIM-31-02` | Yêu cầu thực hiện một dịch vụ trong ngữ cảnh xác định | Đã thực hiện xong, đã có kết quả hoặc đã được thu tiền |
| Kết quả `RES-SIM-31-02/v1` | Sản phẩm thông tin gắn với chỉ định, có phiên bản riêng | Sửa kết quả làm thay đổi người chịu phí |
| Dòng phí `CHG-SIM-31-02` | Dòng giá trị giả lập cần đối chiếu trong bài | Người bệnh đã có nghĩa vụ trả chỉ vì dòng phí có mặt |
| Bảo lãnh `GUA-SIM-31/v1` | Bản ghi về phạm vi, thời hạn và các tham chiếu của một bảo lãnh giả lập | Bằng tiền đã nhận hoặc là thẩm quyền để tự chuyển khoản phải thu |
| Bản phân bổ `ALLOC-SIM-31/v7` | Ảnh chụp phân loại giả lập theo từng bên và dòng phí | Hóa đơn thật, sổ kế toán thật hoặc yêu cầu thu tiền |
| Hồ sơ rà soát `REV-SIM-31` | Đơn vị công việc để tập hợp mốc thời gian, đầu vào và trạng thái xử lý | Đã có kết luận nghĩa vụ thanh toán |

Các liên kết phải dùng mã đối tượng, không nối dữ liệu chỉ vì trùng tên hoặc số điện thoại. Bài sử dụng hoàn toàn mã giả lập, không cần dữ liệu định danh cá nhân để kiểm thử.

### 2.1. Bốn khái niệm dễ bị gộp nhầm

- **Hết hạn:** Thông tin thời gian của một bản bảo lãnh theo cấu hình mô phỏng đã được chốt.
- **Hết hạn mức:** Thông tin về một đại lượng hạn mức khác với thời hạn. Bài này không xây dựng quy tắc xác định phần được hưởng từ hạn mức.
- **Chưa nhận phản hồi:** Trạng thái trao đổi hoặc chờ đầu vào. Không thể đổi nhãn thành từ chối chỉ vì đã chờ lâu.
- **Phân loại lại:** Ghi một phiên bản phân bổ mô phỏng mới theo phương án được phê duyệt sẵn; không phải thao tác sửa ngày hết hạn và không phải giao dịch tiền.

Một bản bảo lãnh có thể đã hết thời gian hiệu lực nhưng hồ sơ rà soát vẫn đang chờ. Ở trạng thái đó, bản phân bổ trước vẫn được giữ nguyên trong mô hình. Nếu chưa từng có bản phân bổ, hệ thống để trống và biểu diễn phần chưa xác định ở một trường riêng; không điền mặc định vào bên người bệnh.

## 3. Ranh giới của đầu vào thẩm quyền

Đầu vào thẩm quyền trong bài là một **tham chiếu mờ đã được phê duyệt trước** cho mục đích mô phỏng. “Tham chiếu mờ” nghĩa là luồng này nhận một mã đầu vào và trạng thái chấp nhận từ thành phần được chỉ định trong kịch bản; nó không tự đọc, giải thích hay thẩm định nội dung pháp lý, hợp đồng hoặc quyền lợi bảo hiểm phía sau mã đó.

Có hai loại đầu vào tách biệt: đầu vào cho phép diễn giải thời hạn trong sandbox và đầu vào chốt một phương án phân loại lại. Đầu vào loại thứ nhất không cấp quyền thực hiện loại thứ hai. Khi chưa có đầu vào thời hạn đã được chấp nhận, luồng giữ `TIME_DATA_UNRESOLVED`, không tự gắn nhãn hết hạn chỉ từ một trường ngày giờ.

Trong tình huống xuyên suốt, bộ kịch bản đã cung cấp `AUTH-MOCK-31-TIME` ở trạng thái `ACCEPTED_IN_SANDBOX`, gắn đúng `GUA-SIM-31/v1` với cấu hình thời hạn minh họa. Sau đó, đầu vào phân loại lại riêng biệt được cung cấp như sau:

- `authority_record_ref = AUTH-MOCK-31-A`.
- `authority_input_state = ACCEPTED_IN_SANDBOX`.
- Phạm vi cho phép: ghi phương án `PLAN-MOCK-31-A` cho đúng bản phân bổ nền `ALLOC-SIM-31/v7`.
- Tập dòng đích, giá trị trước/sau và phiên bản dữ liệu đầu vào đã được chốt sẵn.
- Không có quyền gửi yêu cầu thanh toán, chuyển tiền, phát hành hóa đơn thật, hạn chế chăm sóc hay liên hệ bên ngoài.

Các giá trị trên là dữ kiện đề bài, không phải chứng cứ có giá trị bên ngoài sandbox. Mã có tiền tố `AUTH` không tự tạo quyền. Đầu vào thiếu trạng thái chấp nhận hoặc không khớp phương án thì phải chờ; người thao tác không được tự điền mã để vượt qua bước kiểm soát.

### 3.1. Phần hệ thống mô phỏng được phép kiểm tra

Luồng có thể kiểm tra tính đầy đủ và nhất quán của dữ liệu được giao:

- Tham chiếu đầu vào có được cung cấp qua kênh mô phỏng đã định trước không?
- Trạng thái do kịch bản cung cấp có đúng là `ACCEPTED_IN_SANDBOX` không?
- Mã hồ sơ rà soát, tập dòng phí và phương án có khớp đầu vào không?
- Phiên bản hiện tại có đúng bản nền mà phương án đã chốt không?
- Giá trị phân bổ sau có đúng từng dòng của phương án và bảo toàn tổng không?

Luồng không được tự kết luận ai có nghĩa vụ trả tiền, thẩm quyền thật thuộc về ai hoặc điều khoản thật được áp dụng thế nào. Nếu cần những kết luận đó, bài toán đã ra ngoài phạm vi mô phỏng này.

### 3.2. Từ điển đầu vào tối thiểu

| Nhóm | Trường minh họa | Mục đích |
|---|---|---|
| Định danh | `review_id`, `guarantee_id`, `guarantee_version` | Xác định đối tượng đang rà soát |
| Thời gian | `valid_from`, `valid_until_exclusive`, `time_zone` | Hiển thị thời hạn theo cấu hình đã chốt |
| Phạm vi | `encounter_id`, `charge_line_ids` | Không mở rộng sang lượt khám hay dòng phí khác |
| Ảnh chụp | `charge_snapshot_ref`, `expected_allocation_version` | Phát hiện dữ liệu đã đổi kể từ lúc lập phương án |
| Đầu vào phê duyệt | `authority_record_ref`, `authority_input_state`, `approved_plan_ref` | Gắn phiên bản phân bổ với đầu vào được phê duyệt sẵn |
| Chống lặp | `operation_id` | Nhận diện việc gửi lại cùng một yêu cầu mô phỏng |
| Dấu vết | `requested_by_role`, `recorded_at`, `reason_code` | Truy được bước vận hành và lý do, không cần tên cá nhân thật |

Không đưa chẩn đoán, chi tiết kết quả chuyên môn, thông tin tài khoản thanh toán hoặc giấy tờ định danh vào gói dữ liệu này. Nếu chỉ cần biết chỉ định đã hoàn tất về vận hành, dùng trạng thái vận hành và tham chiếu đối tượng tương ứng.

## 4. Ba trục trạng thái độc lập

Không dùng một trường `status` chung cho tất cả dữ liệu nghiệp vụ. Một nhãn như `EXPIRED` không đủ mô tả hồ sơ công việc và không nói được phiên bản phân bổ đã thay đổi hay chưa.

### 4.1. Trục thời hạn bảo lãnh

Các nhãn dưới đây chỉ là nhãn của bộ mô phỏng:

| Nhãn | Ý nghĩa | Tác động được phép |
|---|---|---|
| `NOT_YET_ACTIVE` | Chưa đến đầu khoảng thời gian đã cấu hình | Hiển thị thông tin thời gian |
| `WITHIN_TIME_WINDOW` | Đồng hồ đang trong khoảng thời gian đã cấu hình | Hiển thị thông tin thời gian, không khẳng định mức được bảo lãnh |
| `EXPIRED_BY_TIME` | Đồng hồ đã đến hoặc vượt cuối khoảng thời gian | Ghi nhận sự kiện hết hạn và mở/ghép công việc rà soát |
| `TIME_DATA_UNRESOLVED` | Thiếu đầu vào thời hạn được chấp nhận hoặc dữ liệu thời gian mâu thuẫn | Chặn suy luận thời hạn, yêu cầu làm rõ dữ liệu |

Chỉ dùng nhãn `WITHIN_TIME_WINDOW`, không dùng `COVERED`, vì còn trong thời gian không đủ để khẳng định một dòng phí được bảo lãnh.

### 4.2. Trục hồ sơ rà soát

```text
OPEN
  -> WAITING_PREAPPROVED_INPUT
  -> READY_FOR_SANDBOX_PREVIEW
  -> SANDBOX_VERSION_RECORDED
  -> CLOSED_WITH_TRACE
```

Nhánh chờ có thể kéo dài mà không làm thay đổi bên được phân bổ. Nếu bản nền thay đổi, trạng thái là `WAITING_REFRESHED_INPUT`; không quay về dùng phương án cũ một cách ngầm định. Nếu không có thay đổi được phê duyệt, hồ sơ có thể đóng với kết quả “không ghi phiên bản mới”, vẫn lưu dấu vết lý do vận hành đã được cung cấp.

### 4.3. Trục phân bổ giả lập

- `v7`: bản phân bổ nền của ví dụ.
- `v8`: chỉ xuất hiện sau khi ghi thành công phương án đã phê duyệt sẵn.
- `v7` không bị sửa đè hoặc xóa.
- Nếu cần điều chỉnh tiếp, một đầu vào phê duyệt mới phải tham chiếu bản nền hiện hành để tạo `v9`.

Không cần tạo `v8` chỉ để biểu diễn đồng hồ đã qua hạn. Lịch sử thời hạn và lịch sử phân bổ là hai chuỗi sự kiện riêng.

## 5. Thời điểm nào được so sánh với thời hạn?

Chỉ sau khi nhận `AUTH-MOCK-31-TIME` được bộ kịch bản chấp nhận cho đúng phiên bản bảo lãnh, luồng mới dùng cấu hình thời hạn đã được giao. Trong bộ dữ liệu minh họa, khoảng thời gian được chốt sẵn là nửa mở:

```text
[2026-08-12T09:00:00+07:00, 2026-08-12T16:00:00+07:00)
```

Với quy ước giả lập này, tại đúng 16:00, bản `GUA-SIM-31/v1` được hiển thị `EXPIRED_BY_TIME`. Đây là quy ước đầu vào của bài, không phải quy tắc chung cho mọi bảo lãnh hay cơ sở y tế.

Cần tách các mốc:

- `observed_at`: lúc tác vụ rà soát quan sát đồng hồ.
- `business_event_at`: lúc một sự kiện vận hành được ghi nhận là đã xảy ra.
- `received_at`: lúc hệ thống nhận thông tin về sự kiện.
- `recorded_at`: lúc một bản ghi được lưu.

Nếu thông tin dịch vụ đến lúc 16:10 nhưng ghi nhận sự kiện xảy ra lúc 15:40, hệ thống giữ cả hai thời điểm. Không được tự áp dụng thời gian nhận làm thời gian phát sinh phí hoặc suy ra dòng đó thuộc bên nào.

Bài không dùng các mốc trên để tính quyền lợi. Nếu việc ghi phân bổ cần dựa vào một ảnh chụp sự kiện, ảnh chụp đó phải được tham chiếu rõ trong phương án phê duyệt trước. Sai múi giờ, thiếu độ lệch giờ hoặc mâu thuẫn mốc thời gian dẫn đến trạng thái chờ làm rõ, không dẫn đến phân bổ mặc định cho người bệnh.

### 5.1. Sự kiện hết hạn được phép làm gì?

Sự kiện `GUARANTEE_TIME_WINDOW_ENDED` chỉ được:

1. Lưu mã bảo lãnh và phiên bản vừa được quan sát.
2. Lưu mốc thời gian cùng quy ước so sánh đã dùng.
3. Mở hồ sơ rà soát nếu chưa có, hoặc gắn lần quan sát mới vào hồ sơ hiện có.
4. Hiển thị thông báo nội bộ trung tính: “Đã hết thời gian hiệu lực theo dữ liệu mô phỏng; phân bổ hiện tại chưa thay đổi”.

Sự kiện này không được tạo tác vụ thu nợ, tăng số tiền người bệnh phải trả, thay đổi trạng thái đã thanh toán, phát lệnh thu/hoàn tiền, gửi tin cho bên ngoài hoặc chặn tiếp nhận, thực hiện dịch vụ hay trả kết quả. Quy trình chăm sóc nằm ngoài quyền điều khiển của luồng rà soát hết hạn.

## 6. Quy trình vận hành có điểm dừng rõ ràng

```mermaid
flowchart TD
    T{"Đã có đầu vào thời hạn mờ được chấp nhận?"} -->|Chưa| U["Chờ; không tự gắn nhãn hết hạn"]
    T -->|Có| A["Quan sát hết khoảng thời gian giả lập"] --> B["Ghi sự kiện và mở hoặc ghép hồ sơ rà soát"]
    B --> C["Chụp phạm vi và phiên bản dữ liệu"]
    C --> D{"Đã nhận đầu vào phê duyệt sẵn cho đúng phương án?"}
    D -->|Chưa| E["Chờ; giữ nguyên bản phân bổ và dòng tiền"]
    D -->|Có| F{"Phạm vi và bản nền còn khớp?"}
    F -->|Không| G["Chờ đầu vào được làm mới; không ghi phân bổ"]
    F -->|Có| H["Xem trước chênh lệch mô phỏng"]
    H --> I{"Yêu cầu ghi đúng phương án và đúng quyền sandbox?"}
    I -->|Không| E
    I -->|Có| J["Ghi nguyên tử phiên bản phân bổ mới trong sandbox"]
    J --> K["Đọc lại tổng và dấu vết; không phát sinh giao dịch tiền"]
```

### Bước 1. Nhận diện bảo lãnh hết thời gian

Tác vụ rà soát nhận đúng `guarantee_id`, `guarantee_version` và tham chiếu đầu vào thời hạn mờ đã được chấp nhận trong sandbox. Thiếu đầu vào này thì dừng ở trạng thái chờ, không so sánh để gắn nhãn hết hạn. Nó không tìm tất cả hồ sơ cùng tên để mở rộng phạm vi. Sự kiện hết hạn có khóa nhận diện riêng để các lần quét lặp không tạo nhiều hồ sơ công việc giống nhau.

Nếu bản bảo lãnh đã có một phiên bản mới trong dữ liệu mô phỏng, giao diện phải hiển thị cả quan hệ phiên bản. Một sự kiện hết hạn đến muộn của bản cũ không được ghi đè trạng thái thời gian của bản mới.

### Bước 2. Cố định ảnh chụp phục vụ rà soát

Ảnh chụp chứa đúng lượt khám, tập dòng phí, phiên bản phân bổ nền và trạng thái vận hành liên quan. Mỗi dòng cần cho biết:

- Mã dòng phí và tham chiếu chỉ định tương ứng.
- Giá trị ròng giả lập hiện tại của dòng.
- Giá trị phân bổ nền theo từng bên giả lập.
- Phiên bản/nguồn của dữ liệu phí.
- Dòng đã hủy hay còn hiệu lực về vận hành.

Không lấy tổng theo người bệnh thay cho tổng của phạm vi đã chọn. Một người có hai lịch hẹn hoặc hai lượt khám không phải là căn cứ gộp hai bộ phí.

### Bước 3. Chờ đầu vào được phê duyệt trước

Vai trò phụ trách chỉ theo dõi hồ sơ đang chờ dữ liệu nào. Không cung cấp nút “chuyển hết sang người bệnh khi quá hạn”. Một người có quyền xem hồ sơ rà soát không mặc nhiên có quyền ghi phiên bản phân bổ.

Nếu đầu vào phê duyệt sẵn chỉ áp dụng cho một dòng, những dòng còn lại giữ nguyên. Nếu đầu vào chưa có, hệ thống không tạo một phương án dự phòng mang giá trị bằng toàn bộ phần của bên bảo lãnh.

### Bước 4. Xem trước đúng phương án đã được giao

Bản xem trước biểu diễn trước/sau theo từng dòng, không chỉ hiển thị số tổng. Cần làm nổi bật:

- Dòng nào đổi, dòng nào giữ nguyên.
- Bản nền mà phương án tham chiếu.
- Tham chiếu đầu vào phê duyệt sẵn.
- Chênh lệch theo từng bên giả lập.
- Dòng tiền dự kiến phát sinh từ thao tác: **0**.

Bước xem trước chỉ giúp kiểm tra thực thi đúng phương án. Nó không phải màn hình để người thao tác tự quyết định trách nhiệm thanh toán hoặc sửa số tiền tùy ý. Khi cần đổi phương án, quay về chờ một đầu vào phê duyệt mới.

### Bước 5. Ghi phiên bản mô phỏng có kiểm soát

Yêu cầu ghi cần chứa `expected_allocation_version`. Tại thời điểm lưu, hệ thống đối chiếu lại phiên bản hiện tại. Nếu có người hoặc sự kiện khác đã tạo phiên bản mới, không ghi chồng phương án cũ lên dữ liệu mới.

Trong một lần ghi thành công, các phần sau phải cùng tồn tại hoặc cùng không tồn tại:

1. Phiên bản phân bổ mới.
2. Liên kết với bản nền và phương án.
3. Tham chiếu đầu vào phê duyệt sẵn.
4. Dấu vết người thao tác ở mức vai trò giả lập, thời điểm và mã thao tác.
5. Kết quả đóng/mốc xử lý của hồ sơ rà soát.

Nếu chỉ lưu được một phần, thao tác chưa được coi là hoàn tất. Người dùng không nên thấy hồ sơ “đã phân loại lại” trong khi không tìm được phiên bản đích.

### Bước 6. Đọc lại và bàn giao nội bộ

Đọc lại bản đích theo mã phiên bản được trả về, đối chiếu tổng từng dòng và liên kết nguồn. Kết quả nội bộ nên nói rõ:

> “Đã ghi bản phân bổ mô phỏng v8 theo PLAN-MOCK-31-A. Tổng dòng phí không đổi. Không phát sinh thu/hoàn tiền; không tạo thông báo thanh toán.”

Nếu phải bàn giao một hồ sơ chưa đủ dữ kiện, nội dung nên là “chờ đầu vào phê duyệt sẵn cho phạm vi X, bản nền Y”, không phải “người bệnh đang nợ”. Bài không thực hiện hay hướng dẫn gửi thông tin cho người bệnh, doanh nghiệp bảo lãnh hoặc đơn vị thu nợ.

## 7. Sản phẩm mẫu: từ quan sát hết hạn đến bản phân bổ mô phỏng có lưu vết

### 7.1. Dữ liệu ban đầu

Mọi mã, ngày giờ và số tiền dưới đây đều là dữ liệu học tập giả lập. Đơn vị số tiền là đồng giả lập; các phép cộng dùng số nguyên.

- Hồ sơ: `PAT-SIM-31`.
- Lịch hẹn: `APT-SIM-31`; lượt khám: `ENC-SIM-31`.
- Bảo lãnh: `GUA-SIM-31/v1`, cuối khoảng thời gian là 16:00 ngày 12/08/2026, múi giờ `+07:00`, không bao gồm mốc kết thúc.
- Đầu vào thời hạn mờ `AUTH-MOCK-31-TIME` đã được bộ kịch bản chấp nhận cho đúng `GUA-SIM-31/v1`; đầu vào này không cho phép đổi phân bổ.
- Bản phí: `CHARGE-SNAP-31/v4`.
- Bản phân bổ: `ALLOC-SIM-31/v7`.
- Hai nhãn phân bổ: `NB_SIM` và `BL_SIM`. Chúng chỉ là nhãn người bệnh/bên bảo lãnh trong bài, không xác nhận nghĩa vụ thật của ai.

| Dòng | Trạng thái vận hành | Giá trị ròng giả lập | `NB_SIM` tại v7 | `BL_SIM` tại v7 |
|---|---|---:|---:|---:|
| `CHG-SIM-31-01` | Dịch vụ đã hoàn tất | 1.000.000 | 200.000 | 800.000 |
| `CHG-SIM-31-02` | Dịch vụ đã hoàn tất | 700.000 | 300.000 | 400.000 |
| `CHG-SIM-31-03` | Dịch vụ đã hoàn tất | 500.000 | 300.000 | 200.000 |
| `CHG-SIM-31-04` | Đã hủy, bản phí hiện hành có giá trị ròng bằng 0 | 0 | 0 | 0 |
| **Tổng** | | **2.200.000** | **800.000** | **1.400.000** |

Dòng 04 được giữ trong ảnh chụp để nhìn thấy lịch sử vận hành. Việc hủy dịch vụ và bất kỳ phiếu hoàn giả lập nào liên quan có luồng, mã thao tác và dấu vết riêng; luồng hết hạn không lập lại chúng.

### 7.2. Lúc 16:03: chỉ phát hiện hết hạn

Tác vụ quét tạo sự kiện `EXP-SIM-31-01` và hồ sơ `REV-SIM-31`:

| Thành phần | Trước khi quét | Sau khi quét |
|---|---|---|
| Thời hạn `GUA-SIM-31/v1` | Theo lần quan sát trước | `EXPIRED_BY_TIME` tại lần quan sát mới |
| Hồ sơ rà soát | Chưa có | `WAITING_PREAPPROVED_INPUT` |
| Phiên bản phân bổ | v7 | v7 |
| Tổng `NB_SIM` | 800.000 | 800.000 |
| Tổng `BL_SIM` | 1.400.000 | 1.400.000 |
| Giao dịch thu/hoàn do sự kiện này | 0 | 0 |

Đến 16:15 vẫn chưa có đầu vào phê duyệt sẵn thì trạng thái phân bổ vẫn như trên. Không có bộ đếm thời gian nào tự chuyển 1.400.000 sang `NB_SIM`.

### 7.3. Lúc 16:20: nhận đầu vào mô phỏng được phê duyệt sẵn

Bộ kịch bản cung cấp `AUTH-MOCK-31-A` với trạng thái `ACCEPTED_IN_SANDBOX`, chốt phương án `PLAN-MOCK-31-A` trên đúng `CHARGE-SNAP-31/v4` và `ALLOC-SIM-31/v7`.

Phương án được cung cấp nguyên vẹn:

| Dòng | `NB_SIM` trước | `NB_SIM` sau | `BL_SIM` trước | `BL_SIM` sau |
|---|---:|---:|---:|---:|
| 01 | 200.000 | 200.000 | 800.000 | 800.000 |
| 02 | 300.000 | 450.000 | 400.000 | 250.000 |
| 03 | 300.000 | 300.000 | 200.000 | 200.000 |
| 04 | 0 | 0 | 0 | 0 |
| **Tổng** | **800.000** | **950.000** | **1.400.000** | **1.250.000** |

Luồng không tự tính ra khoản chuyển 150.000 từ ngày hết hạn, loại dịch vụ hay nội dung kết quả. Giá trị đó là dữ kiện đã được chốt trong phương án mô phỏng. Nhãn `NB_SIM` tăng trong bảng không được dùng làm yêu cầu thu tiền thật.

Phép đối chiếu cần đạt:

```text
Tổng giá trị ròng = 1.000.000 + 700.000 + 500.000 + 0 = 2.200.000
Tổng trước       =   800.000 + 1.400.000              = 2.200.000
Tổng sau         =   950.000 + 1.250.000              = 2.200.000
Chênh NB_SIM     =  +150.000
Chênh BL_SIM     =  -150.000
Tổng chênh       =         0
Giao dịch tiền do phân loại lại = 0
```

Với từng dòng, tổng sau phải bằng giá trị ròng của chính dòng đó. Tổng toàn bảng bằng nhau nhưng phân bổ sai giữa dòng 01 và dòng 02 vẫn là lỗi.

### 7.4. Lúc 16:25: ghi bản v8

Một gói yêu cầu mô phỏng có thể được biểu diễn như sau. Đây là dữ liệu minh họa, không phải lệnh gọi dịch vụ thật:

```json
{
  "mode": "SANDBOX_ONLY",
  "operation_id": "OP-MOCK-31-001",
  "review_id": "REV-SIM-31",
  "guarantee_ref": "GUA-SIM-31/v1",
  "charge_snapshot_ref": "CHARGE-SNAP-31/v4",
  "expected_allocation_version": "ALLOC-SIM-31/v7",
  "authority_record_ref": "AUTH-MOCK-31-A",
  "authority_input_state": "ACCEPTED_IN_SANDBOX",
  "approved_plan_ref": "PLAN-MOCK-31-A",
  "requested_by_role": "SANDBOX_ALLOCATION_OPERATOR"
}
```

Kết quả mong đợi khi mọi tham chiếu còn khớp:

- Tạo `ALLOC-SIM-31/v8`, nối về v7.
- v8 có đúng số liệu phương án ở trên, không thay đổi dòng phí.
- Giữ được tham chiếu `AUTH-MOCK-31-A`, `PLAN-MOCK-31-A` và `OP-MOCK-31-001`.
- Kết quả xử lý của hồ sơ rà soát là `SANDBOX_VERSION_RECORDED` trước khi đóng với dấu vết đầy đủ.
- Không sửa hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, nội dung kết quả, hóa đơn hay dữ liệu dòng tiền.

Nếu cùng yêu cầu được gửi lại sau khi hệ thống đã ghi xong nhưng phía gọi chưa nhận được phản hồi, hệ thống trả lại kết quả v8 của `OP-MOCK-31-001`, không tạo v9. Nếu dùng lại mã thao tác đó với phương án khác, hệ thống báo xung đột; không xem đây là lần gửi lại hợp lệ.

### 7.5. Các quyết định thiết kế và sản phẩm nghiệm thu

| Quyết định thiết kế | Vì sao cần | Bằng chứng nghiệm thu trong ví dụ |
|---|---|---|
| Tách đầu vào thời hạn khỏi đầu vào phương án | Việc quan sát hết hạn không cấp quyền thay đổi phân bổ | `AUTH-MOCK-31-TIME` chỉ tạo dấu vết thời hạn; v7 vẫn tồn tại tới khi phương án riêng đủ điều kiện |
| Khóa phạm vi theo ảnh chụp và bản nền | Tổng cùng người bệnh có thể gồm nhiều lượt khám; một dòng đổi cũng làm phương án cũ không còn khớp | v8 tham chiếu đúng `CHARGE-SNAP-31/v4` và v7; chỉ dòng 02 đổi theo bảng đã giao |
| Giữ trước/sau theo từng dòng và phiên bản bất biến | Tổng đúng có thể che việc phân bổ nhầm dòng; sửa đè làm mất nguồn đối chiếu | Đối chiếu 4 dòng, giữ nguyên v7; tổng v8 là 2.200.000, không có giao dịch tiền |
| Gắn kết quả với mã thao tác và nhật ký | Phản hồi mất không được tạo thêm phiên bản; người đối chiếu phải lần lại được nguồn | Gửi lại cùng `OP-MOCK-31-001` trả v8; đổi nội dung dưới cùng mã báo xung đột |

**Sản phẩm đầu ra đầy đủ:** hồ sơ `REV-SIM-31` với sự kiện quan sát và trạng thái xử lý; bảng trước/sau ở mục 7.3; bản v8 nối về v7, ảnh chụp, phương án và đầu vào riêng; nhật ký vai trò/thời điểm/mã thao tác; kết quả đọc lại xác nhận tổng từng dòng và số giao dịch tiền bằng 0. Các điều kiện Cho trước–Khi–Thì tại mục 10 dùng để nghiệm thu bộ sản phẩm này.

**Nhánh ngoại lệ:** nếu bản nền đã đổi trước lúc ghi, không có v8 mới từ yêu cầu này và không có bản ghi thành công dở dang. Hồ sơ chuyển `WAITING_REFRESHED_INPUT`, giữ tham chiếu phương án cũ để đối chiếu và chờ đầu vào mới; không chỉ sửa số phiên bản trong yêu cầu để thử lại. Nếu chỉ thiếu đầu vào phương án, kết quả hợp lệ của ca là hồ sơ chờ và v7 không đổi, không phải một bản phân bổ mặc định.

## 8. Quyền truy cập và phân tách trách nhiệm vận hành

Các vai trò sau chỉ là vai trò giả lập trong thiết kế. Không suy ra thẩm quyền thật từ tên vai trò.

| Vai trò | Được xem/làm trong kịch bản | Giới hạn |
|---|---|---|
| Tác vụ quan sát thời hạn | Đọc thời hạn, ghi sự kiện quan sát | Không sửa phân bổ, không tạo yêu cầu thanh toán |
| Điều phối rà soát | Xem mã lượt khám, dòng phí thuộc phạm vi và trạng thái chờ | Không xem nội dung kết quả chuyên môn nếu không cần; không tự tạo đầu vào thẩm quyền |
| Thành phần cung cấp đầu vào giả lập | Cung cấp trạng thái và tham chiếu đã chốt của kịch bản | Không phải bộ xác định nghĩa vụ pháp lý trong bài |
| Người vận hành phân bổ sandbox | Xem trước, yêu cầu ghi đúng phương án đã được giao | Không sửa phương án, không ghi sang hệ thống tiền thật |
| Người đối chiếu | Đọc phiên bản trước/sau, tổng và nhật ký | Không sửa lịch sử hay xóa dấu vết |
| Vai trò chuyên môn chăm sóc | Tiếp tục luồng công việc được phân quyền riêng | Không nhận lệnh chặn chăm sóc từ sự kiện hết hạn trong mô hình này |

Thông tin cần hiển thị tùy công việc. Danh sách rà soát có thể dùng mã giả lập, thời hạn, bản phân bổ nền và loại dữ liệu đang thiếu. Không cần sao chép toàn bộ hồ sơ y tế vào một ghi chú tài chính.

Nhật ký nên trả lời được “vai trò nào ghi thao tác nào, trên phiên bản nào, dựa vào đầu vào nào”. Không đặt dữ liệu nhạy cảm trong trường lý do tự do. Không thay vai trò có quyền ghi bằng một tài khoản dùng chung để né kiểm soát.

## 9. Ngoại lệ cần có nhánh xử lý riêng

| Tình huống giả lập | Cách xử lý vận hành | Việc phải tránh |
|---|---|---|
| Thiếu thời điểm kết thúc hoặc múi giờ | `TIME_DATA_UNRESOLVED`, chờ dữ liệu rõ ràng | Tự lấy cuối ngày theo máy chủ |
| Đầu vào thẩm quyền chưa có | Giữ bản phân bổ, theo dõi chờ | Gán toàn bộ cho người bệnh khi quá thời gian chờ |
| Mã đầu vào có nhưng chưa có trạng thái chấp nhận trong sandbox | Không cho ghi phiên bản mới | Tin mã do người dùng nhập là đủ quyền |
| Phương án tham chiếu v7 nhưng hiện tại đã là v8 | Dừng ghi; chờ đầu vào mới trên bản nền hiện hành | Tự cộng chênh lệch của phương án cũ vào v8 |
| Một dòng phí đã đổi hoặc bị hủy sau ảnh chụp | Đánh dấu ảnh chụp không còn khớp, chờ phương án mới | Giữ tổng cũ và phân bổ phần lệch cho người bệnh |
| Có hai bản bảo lãnh chồng thời gian | Lưu liên kết và chờ phương án xác định đúng phạm vi | Áp cùng số tiền cho cả hai bên, làm tăng tổng |
| Phản hồi đến muộn sau hết hạn | Lưu thời điểm nhận và tham chiếu nguồn như dữ liệu | Tự phục hồi bảo lãnh hoặc tự đảo phân bổ |
| Có đầu vào mới sửa kết quả rà soát | Tạo yêu cầu với bản nền hiện hành và phương án mới đã chốt | Xóa phiên bản cũ để lịch sử trông như chưa đổi |
| Gửi lặp sau lỗi mạng | Tra theo mã thao tác, trả đúng kết quả đã ghi | Ghi chênh lệch thêm một lần nữa |
| Ghi được phiên bản nhưng thiếu nhật ký bắt buộc | Báo chưa hoàn tất và xử lý nhất quán trong sandbox | Đóng hồ sơ như đã xong trong khi mất nguồn truy vết |
| Có yêu cầu xuất dữ liệu sang thanh toán thật | Dừng ở ranh giới mô phỏng | Dùng bản phân bổ học tập để thu tiền thật |

### 9.1. Gộp hồ sơ trùng không thay thế rà soát bảo lãnh

Giả sử `PAT-SIM-31` và một mã hồ sơ khác được đánh dấu nghi trùng. Luồng hết hạn chỉ tham chiếu hồ sơ rà soát trùng và trạng thái của nó; không tự gộp hồ sơ. Việc gộp trong bộ mô phỏng cần quy trình phê duyệt riêng, giữ ánh xạ mã cũ/mới và nhật ký.

Nếu một ảnh chụp phân bổ phụ thuộc vào các liên kết đã thay đổi sau thao tác gộp được phê duyệt, phải kiểm tra lại khớp phiên bản và chờ đầu vào phương án được làm mới khi cần. Không dùng việc hợp nhất định danh để gom toàn bộ phí của hai lượt khám vào một bảo lãnh.

### 9.2. Lịch hẹn trùng không tự tạo thêm phí được phân bổ

Một lịch hẹn bị đặt lặp chưa chứng minh có hai lần thực hiện dịch vụ. Kiểm thử cần bảo đảm tập dòng phí đầu vào không nhân đôi chỉ vì nối qua hai lịch hẹn. Nếu phát hiện nghi trùng, ghi vấn đề dữ liệu và dừng phương án bị ảnh hưởng; không tự xóa lịch hẹn hoặc tự giảm một khoản tiền.

### 9.3. Hủy dịch vụ đã thu tiền và hoàn tiền là luồng khác

Dòng phí đã hủy phải phản ánh đúng phiên bản hiện hành được giao trong dữ liệu giả lập. Một bản ghi thu hoặc hoàn giả lập trước đó giữ mã riêng. Việc hết hạn bảo lãnh không được làm chạy lại hoàn tiền, biến một khoản hoàn thành khoản phải thu mới hoặc sửa trạng thái tiền đã nhận.

Nếu việc hủy làm thay đổi giá trị ròng so với phương án đang chờ, phương án cũ không còn phù hợp. Bài chỉ ghi nhận xung đột và chờ đầu vào đã phê duyệt mới, không chỉ dẫn tính khoản phải đòi.

### 9.4. Điều chỉnh kết quả phải giữ đường dẫn phiên bản riêng

Giả sử `RES-SIM-31-02/v2` thay cho v1 trong bộ mô phỏng. Cả hai bản vẫn liên kết với cùng chỉ định, và v2 tham chiếu bản bị thay thế. Luồng phân bổ không sửa nội dung kết quả và không hiểu sự điều chỉnh đó thành một kết luận thanh toán.

Nếu có một phương án phân bổ mới dựa trên ảnh chụp vận hành khác, cần đầu vào phê duyệt sẵn riêng và một phiên bản phân bổ mới. Nhật ký kết quả và nhật ký phân bổ nối bằng tham chiếu, không sửa đè lẫn nhau.

## 10. Các điều kiện kiểm chứng trọng yếu

Các điều kiện dưới đây mô tả hành vi mong đợi của bộ mô phỏng, không đánh giá nghĩa vụ bảo hiểm hoặc công nợ thật.

### 10.1. Hết hạn không làm đổi phân bổ

**Cho trước:** đầu vào thời hạn mờ đã được chấp nhận cho `GUA-SIM-31/v1`, cấu hình kết thúc lúc 16:00, bản phân bổ là v7, chưa có đầu vào phê duyệt phương án phân loại lại.

**Khi:** chạy quan sát lúc 16:03 và chạy lặp lúc 16:15.

**Thì:** có dấu vết quan sát tương ứng nhưng chỉ một hồ sơ rà soát cho cùng phạm vi; vẫn là v7, `NB_SIM = 800.000`, `BL_SIM = 1.400.000`, không phát sinh giao dịch tiền hay tác vụ thu nợ.

### 10.2. Đúng phương án mới được ghi

**Cho trước:** `AUTH-MOCK-31-A` được bộ dữ liệu xác nhận `ACCEPTED_IN_SANDBOX`, chốt đúng phương án trên v7 và ảnh chụp phí v4.

**Khi:** người có quyền sandbox yêu cầu ghi phương án còn khớp dữ liệu.

**Thì:** tạo v8 có tổng `NB_SIM = 950.000`, `BL_SIM = 1.250.000`, giữ v7 và ghi đủ liên kết nguồn; không phát sinh giao dịch tiền.

### 10.3. Không áp dụng phương án trên bản nền đã thay đổi

**Cho trước:** phương án tham chiếu v7, nhưng một thao tác giả lập khác đã ghi v8.

**Khi:** yêu cầu ghi phương án nền v7 đến hệ thống.

**Thì:** báo xung đột phiên bản, không tạo phiên bản mới, không thay số liệu. Người vận hành cần đầu vào đã phê duyệt được làm mới, không tự sửa `expected_allocation_version` thành v8.

### 10.4. Không mất lịch sử và không ghi hai lần

**Cho trước:** `OP-MOCK-31-001` đã tạo v8 nhưng phản hồi bị thất lạc.

**Khi:** gửi lại cùng mã thao tác và cùng dữ liệu.

**Thì:** trả lại v8 đã có. Tra được liên kết từ v8 về v7, phương án, đầu vào phê duyệt và hồ sơ rà soát. Không có v9 được tạo chỉ bởi lần gửi lại.

### 10.5. Không lan tác động sang nghiệp vụ khác

**Cho trước:** có hai lịch hẹn nghi trùng, một hồ sơ nghi trùng, một dòng dịch vụ đã hủy và một kết quả đã được điều chỉnh trong dữ liệu mô phỏng.

**Khi:** quan sát hết hạn hoặc ghi đúng phương án v8.

**Thì:** không tự gộp hồ sơ, không tạo thêm dòng phí từ lịch hẹn, không phát lại hoàn tiền, không sửa kết quả và không thay đổi khả năng tiếp tục quy trình chăm sóc.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Chỉ đọc ngày kết thúc rồi gắn `EXPIRED_BY_TIME` | Bỏ qua đầu vào thời hạn mờ và quy ước so sánh; có thể gắn nhãn trên cấu hình chưa được chấp nhận | Thiếu đầu vào thời hạn được chấp nhận → `TIME_DATA_UNRESOLVED`; chỉ dùng cấu hình đã giao cho đúng bản bảo lãnh |
| Hết hạn thì tự chuyển toàn bộ phần `BL_SIM` sang `NB_SIM` | Gộp thông tin thời gian với thẩm quyền phân bổ; ghi một phương án không được giao | Giữ nguyên phân bổ và trạng thái chờ; chỉ ghi đúng từng dòng của phương án được phê duyệt riêng |
| Nối bảng theo hồ sơ người bệnh rồi lấy mọi dòng phí | Nhầm phạm vi bảo lãnh với định danh người bệnh; lịch hẹn trùng có thể nhân đôi dòng | Chọn theo lượt khám và tập mã dòng trong ảnh chụp; kiểm tra tập dòng duy nhất và đúng phạm vi trước khi xem trước |
| Tự đổi `expected_allocation_version` để vượt lỗi xung đột | Phương án được chốt trên bản cũ nhưng lại ghi lên dữ liệu mới | Dừng ở `WAITING_REFRESHED_INPUT`, giữ dấu vết yêu cầu cũ; chờ đầu vào và phương án mới trên bản hiện hành |
| Tổng toàn bảng đúng nên bỏ qua từng dòng | Phần phân bổ có thể bị chuyển nhầm dòng dù tổng không đổi | Đối chiếu từng dòng với giá trị ròng và phương án, rồi mới đối chiếu tổng theo bên; sai một dòng thì không ghi |
| Gửi lại sau lỗi mạng bằng mã thao tác mới hoặc sửa đè v7 | Không phân biệt gửi lại với yêu cầu mới; tạo phiên bản lặp hoặc xóa lịch sử | Gửi lại cùng mã và cùng dữ liệu để lấy đúng kết quả cũ; cùng mã khác dữ liệu báo xung đột, giữ các phiên bản đã ghi |
| Đóng hồ sơ thành công dù thiếu nhật ký, hoặc đính kèm toàn bộ kết quả chuyên môn | Thiếu tiêu chí hoàn tất và tối thiểu hóa dữ liệu; không truy được nguồn hoặc lộ dữ liệu không cần thiết | Chỉ hoàn tất khi phiên bản, liên kết và nhật ký bắt buộc cùng hợp lệ; dùng tham chiếu kết quả và vai trò giả lập thay nội dung chuyên môn |

## Bài thực hành

Bốn bài dưới đây độc lập, tăng dần từ nhận diện trạng thái đến đặc tả tổng hợp. Mọi mã, nhãn phân bổ và số tiền đều giả lập; các đầu vào mờ được nêu là dữ kiện đã chốt, không yêu cầu người học tự xác định thẩm quyền hay quyền lợi thật. Không cộng số liệu giữa các bài.

### Bài 1. Phân biệt hai lớp đầu vào

**Đầu vào:** `GUA-EX-T/v1` có trường kết thúc `2026-08-13T14:00:00+07:00`; bản phân bổ `ALLOC-EX-T/v1` có một dòng ròng 400.000, gồm `NB_SIM = 100.000` và `BL_SIM = 300.000`. Xét riêng hai nhánh tại 14:00:

- Nhánh A: chưa nhận đầu vào thời hạn mờ được chấp nhận.
- Nhánh B: `AUTH-EX-T-TIME` được kịch bản chấp nhận cho đúng bản bảo lãnh, xác nhận khoảng nửa mở kết thúc tại 14:00; chưa có đầu vào phương án phân bổ riêng.

**Đầu ra yêu cầu:** lập bảng hai nhánh với nhãn thời hạn, trạng thái xử lý, phiên bản phân bổ, hai tổng và số giao dịch tiền phát sinh; giải thích vì sao không được dùng trường ngày giờ làm quyền thay đổi phân bổ.

### Bài 2. Đối chiếu một phương án được phê duyệt sẵn

Dùng một bộ dữ liệu khác, không cộng số liệu vào tình huống ở mục 7:

- Bảo lãnh giả lập `GUA-EX-09/v1` đã hết thời gian theo cấu hình được giao qua đầu vào thời hạn mờ đã được phê duyệt và chấp nhận trong sandbox. Đầu vào này không cấp quyền đổi phân bổ.
- Có hai dòng phí ròng 600.000 và 300.000 đồng giả lập.
- Bản phân bổ nền `ALLOC-EX-09/v2`: dòng thứ nhất có `NB_SIM = 100.000`, `BL_SIM = 500.000`; dòng thứ hai có `NB_SIM = 0`, `BL_SIM = 300.000`.
- Lần quan sát thứ nhất chưa có đầu vào thẩm quyền được phê duyệt sẵn cho phương án phân loại lại.
- Sau đó bộ kịch bản cung cấp đầu vào mờ được chấp nhận trong sandbox, chốt phương án trên đúng v2: dòng thứ nhất giữ nguyên; dòng thứ hai đổi thành `NB_SIM = 150.000`, `BL_SIM = 150.000`.
- Không có thay đổi dòng phí, không có giao dịch thu/hoàn tiền, không có quyền tác động đến quy trình chăm sóc.

Yêu cầu:

1. Lập bảng trước/sau **lần quan sát hết hạn đầu tiên**.
2. Lập bảng trước/sau khi ghi đúng phương án đã được phê duyệt sẵn, tính tổng và chênh lệch theo bên.
3. Nêu cách xử lý nếu trong lúc chờ, phiên bản hiện tại đã chuyển sang v3 bởi một thao tác khác.
4. Nêu tối thiểu bốn tham chiếu phải có để người đối chiếu lần lại nguồn của phiên bản mới.
5. Viết một dòng thông báo nội bộ cho trường hợp chưa có đầu vào, không dùng câu khẳng định người bệnh mắc nợ.

### Bài 3. Phân biệt gửi lại với yêu cầu nền cũ

**Đầu vào:** bộ dữ liệu độc lập `REV-EX-R` có bản hiện hành `ALLOC-EX-R/v5`. Nhật ký đã ghi thành công `OP-EX-R-01` từ v4 thành v5 theo `PLAN-EX-R-A` và đầu vào mờ được chấp nhận `AUTH-EX-R-A`, với tổng v5 là `NB_SIM = 200.000`, `BL_SIM = 500.000`, tổng ròng 700.000. Xét riêng ba yêu cầu:

1. Gửi lại `OP-EX-R-01` với dữ liệu giống hệt yêu cầu thành công, bao gồm bản nền v4.
2. Dùng `OP-EX-R-01` nhưng thay mã phương án thành `PLAN-EX-R-B`, chưa có đầu vào tương ứng.
3. Gửi `OP-EX-R-02`, có đầu vào mờ được chấp nhận cho phương án nền v4, nhưng bản hiện hành vẫn là v5.

**Đầu ra yêu cầu:** bảng kết quả ba yêu cầu: trả bản nào hoặc báo lỗi gì, có tạo phiên bản không, trạng thái phân bổ sau xử lý, bước vận hành tiếp theo. Nêu vì sao không tự sửa bản nền hoặc cộng lại chênh lệch.

### Bài 4. Thiết kế nghiệm thu có ngoại lệ liên miền

**Đầu vào:** `REV-EX-S` dùng `GUA-EX-S/v1`; đầu vào thời hạn mờ được chấp nhận xác nhận đã hết thời gian trong sandbox. Hai lịch hẹn nghi trùng cùng tham chiếu `ENC-EX-S`; hai hồ sơ nghi trùng đang chờ phê duyệt gộp riêng, chưa thay đổi liên kết. Ảnh chụp `CHARGE-EX-S/v2` có đúng hai mã dòng duy nhất:

| Dòng | Giá trị ròng | Phân bổ nền `ALLOC-EX-S/v3` | Phương án đã chốt `PLAN-EX-S-A` |
|---|---:|---|---|
| `CHG-EX-S-01` | 300.000 | `NB_SIM = 70.000`, `BL_SIM = 230.000` | `NB_SIM = 100.000`, `BL_SIM = 200.000` |
| `CHG-EX-S-02` | 0 | `NB_SIM = 0`, `BL_SIM = 0` | Giữ nguyên 0/0 |

Dòng 02 đã hủy; dữ liệu mô phỏng lưu một lần thu và một lần hoàn từ luồng riêng, không yêu cầu phát lệnh nào. Kết quả `RES-EX-S-01/v2` nối về v1 và cùng chỉ định, không làm thay đổi ảnh chụp phí. Đầu vào mờ `AUTH-EX-S-A` được chấp nhận riêng cho phương án trên đúng v3 và ảnh chụp v2. Vai trò `SANDBOX_ALLOCATION_OPERATOR` được ghi đúng phương án bằng `OP-EX-S-01`; vai trò điều phối chỉ được xem trạng thái chờ.

**Đầu ra yêu cầu:** (a) bảng phân bổ v4 dự kiến và tổng từng bên; (b) ít nhất ba điều kiện Cho trước–Khi–Thì bao phủ quyền ghi, không nhân đôi dòng từ lịch hẹn và không tác động luồng thu/hoàn hay kết quả; (c) danh sách tham chiếu tối thiểu để đối chiếu; (d) nhánh nếu ảnh chụp phí đổi trước lúc ghi. Không tự gộp hồ sơ, tính lại phương án hoặc dùng bản phân bổ để điều khiển chăm sóc.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở sau khi hoàn thành đủ bốn bài</summary>

**Bài 1.**

| Nhánh | Nhãn thời hạn | Xử lý vận hành | Phân bổ | `NB_SIM` | `BL_SIM` | Giao dịch tiền do luồng |
|---|---|---|---|---:|---:|---:|
| A | `TIME_DATA_UNRESOLVED` | Chờ làm rõ đầu vào thời hạn, chưa ghi sự kiện hết hạn | v1 giữ nguyên | 100.000 | 300.000 | 0 |
| B | `EXPIRED_BY_TIME` | Ghi quan sát, mở/ghép rà soát ở `WAITING_PREAPPROVED_INPUT` | v1 giữ nguyên | 100.000 | 300.000 | 0 |

Nhánh B dùng đúng quy ước nửa mở đã giao nên tại mốc kết thúc có nhãn hết hạn; vẫn không có đầu vào cho phương án riêng. Nhánh A không được suy diễn nhãn từ trường thời gian đơn lẻ. Cả hai nhánh đều không có căn cứ ghi phân bổ mới.

**Bài 2.** Năm yêu cầu tương ứng:

1. Sau quan sát đầu tiên vẫn là v2: tổng `NB_SIM = 100.000`, `BL_SIM = 800.000`, tổng phí 900.000. Chỉ thay đổi thông tin thời hạn và trạng thái hồ sơ chờ.
2. Nếu vẫn đúng bản nền v2 và ghi được phương án, bản kế tiếp có `NB_SIM = 250.000`, `BL_SIM = 650.000`. Chênh lệch lần lượt là +150.000 và −150.000, tổng chênh bằng 0; không có giao dịch tiền phát sinh.
3. Nếu bản nền đã đổi sang v3, dừng ghi phương án nền v2. Không cộng thêm chênh lệch 150.000 vào dữ liệu v3. Chờ phương án và đầu vào phê duyệt mới tham chiếu bản hiện hành.
4. Có thể nêu: bản phân bổ nền, ảnh chụp phí, phương án, đầu vào phê duyệt sẵn, mã thao tác và hồ sơ rà soát.
5. Ví dụ: “Bảo lãnh giả lập đã hết thời gian; hồ sơ đang chờ đầu vào phê duyệt sẵn, bản phân bổ hiện tại chưa thay đổi.”

Bảng trước/sau quan sát hết hạn đầu tiên:

| Thành phần | Trước quan sát | Sau quan sát |
|---|---|---|
| Bản phân bổ | v2 | v2 |
| `NB_SIM` / `BL_SIM` | 100.000 / 800.000 | 100.000 / 800.000 |
| Tổng phí | 900.000 | 900.000 |
| Hồ sơ rà soát | Chưa mở | Chờ đầu vào phương án riêng |
| Giao dịch tiền do luồng | 0 | 0 |

Bảng ghi phương án khi bản nền v2 còn khớp:

| Dòng | `NB_SIM` trước | `NB_SIM` sau | `BL_SIM` trước | `BL_SIM` sau |
|---|---:|---:|---:|---:|
| Thứ nhất | 100.000 | 100.000 | 500.000 | 500.000 |
| Thứ hai | 0 | 150.000 | 300.000 | 150.000 |
| **Tổng** | **100.000** | **250.000** | **800.000** | **650.000** |

**Bài 3.**

| Yêu cầu | Kết quả | Phiên bản mới | Phân bổ sau xử lý / bước tiếp theo |
|---|---|---|---|
| 1 | Trả lại kết quả v5 đã ghi của `OP-EX-R-01` | Không | v5, 200.000/500.000; đối chiếu kết quả cũ, không áp lại phương án |
| 2 | Xung đột nội dung dưới cùng mã thao tác | Không | v5 không đổi; giữ dấu vết lỗi, không coi là gửi lại hợp lệ |
| 3 | Xung đột bản nền v4 so với v5 | Không | v5 không đổi; hồ sơ chờ đầu vào và phương án được làm mới trên bản hiện hành |

Tra kết quả của một thao tác đã thành công với cùng dữ liệu là xử lý gửi lại, không phải ghi mới lên bản nền cũ. Yêu cầu 3 chưa thành công nên phải kiểm tra bản nền hiện tại. Tự sửa v4 thành v5 hoặc cộng thêm chênh lệch sẽ làm sai phương án đã được giao; không tạo v6 ở cả ba yêu cầu.

**Bài 4.**

| Dòng tại v4 | `NB_SIM` | `BL_SIM` | Tổng |
|---|---:|---:|---:|
| `CHG-EX-S-01` | 100.000 | 200.000 | 300.000 |
| `CHG-EX-S-02` | 0 | 0 | 0 |
| **Tổng** | **100.000** | **200.000** | **300.000** |

Tổng nền là 70.000/230.000; chênh lệch +30.000/−30.000 được đối chiếu với phương án, không được suy từ hết hạn. Giao dịch tiền phát sinh bằng 0. Điều kiện nghiệm thu mẫu:

1. Cho trước điều phối chỉ được xem, khi yêu cầu ghi `OP-EX-S-01`, thì từ chối ghi và không tạo v4; vì quyền xem không cấp quyền ghi.
2. Cho trước vai trò ghi hợp lệ và hai lịch hẹn nghi trùng, khi tạo bản xem trước, thì chỉ có đúng hai mã dòng của ảnh chụp; vì phạm vi được khóa theo tập dòng, không theo số lịch hẹn.
3. Cho trước ảnh chụp và bản nền còn khớp, khi ghi thành công, thì tạo v4 đúng bảng, giữ v3 và liên kết nguồn; một lần thu/một lần hoàn mô phỏng cũ, kết quả v1/v2 và luồng chăm sóc không đổi, vì chúng không thuộc tác động của thao tác này.

Đối chiếu tối thiểu từ v4 về v3, `CHARGE-EX-S/v2`, `PLAN-EX-S-A`, `AUTH-EX-S-A`, `REV-EX-S`, `OP-EX-S-01` và nhật ký vai trò/thời điểm. Giữ tham chiếu bảo lãnh/đầu vào thời hạn ở hồ sơ rà soát; không sao chép nội dung kết quả. Nếu ảnh chụp đổi trước khi ghi, không tạo v4 từ yêu cầu cũ, chuyển chờ đầu vào được làm mới; không tự gộp hồ sơ hay sửa phương án để bù sai khác.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `WITHIN_TIME_WINDOW` chính xác hơn nhãn `COVERED` trong mô hình này?
2. Đầu vào thời hạn đã được chấp nhận có cấp quyền ghi một phương án phân bổ không? Còn mã `AUTH` do người thao tác tự nhập thì sao?
3. Một bản phân bổ mới có tổng `NB_SIM` lớn hơn có chứng minh tiền đã được thu hoặc người bệnh có nghĩa vụ thanh toán thật không?
4. Vì sao cần giữ cả `business_event_at` và `received_at` khi thông tin đến muộn?
5. Nhật ký thao tác và liên kết nguồn phiên bản giúp trả lời hai câu hỏi khác nhau nào?
6. Nếu chưa từng có bản phân bổ nền, tại sao không điền toàn bộ giá trị vào `NB_SIM` để hết ô trống?

<details>
<summary>Đáp án gợi ý sáu câu hỏi tự kiểm tra</summary>

1. `WITHIN_TIME_WINDOW` chỉ mô tả thời gian theo đầu vào đã chấp nhận. `COVERED` có thể làm người đọc tưởng đã xác định quyền lợi hoặc phần phí được bảo lãnh, điều mà bài không thực hiện.
2. Không. Đầu vào thời hạn và đầu vào phương án có phạm vi khác nhau; mã tự nhập không chứng minh trạng thái chấp nhận từ kênh mô phỏng đã định. Phải có đầu vào riêng khớp phương án, phạm vi và bản nền.
3. Không. Đó là số trong ảnh chụp phân loại giả lập, không phải chứng từ thu hay kết luận nghĩa vụ. Luồng giữ giao dịch tiền bằng 0 và không phát yêu cầu thanh toán.
4. Hai mốc phân biệt sự kiện được ghi nhận xảy ra lúc nào với hệ thống nhận lúc nào. Gộp chúng làm mất khả năng giải thích dữ liệu đến muộn; bản thân các mốc cũng không được dùng để suy ra bên chịu phí.
5. Nhật ký cho biết vai trò nào đã thực hiện hoặc bị từ chối thao tác nào và lúc nào; liên kết nguồn cho biết bản mới hình thành từ bản nền, ảnh chụp và phương án nào. Cần cả hai để không chỉ biết có v8 mà còn đối chiếu được quá trình tạo v8.
6. Ô chưa xác định biểu diễn thiếu dữ kiện, còn điền `NB_SIM` sẽ tạo ra một phương án không được phê duyệt. Giữ trạng thái chưa xác định và chờ đầu vào phù hợp bảo toàn ý nghĩa của dữ liệu.

</details>

## Checklist trước khi xuất bản

- [ ] Tách ba trục thời hạn, rà soát và phân bổ; thay đổi nhãn thời hạn không tự tạo phiên bản phân bổ.
- [ ] Kiểm thử thiếu đầu vào thời hạn được chấp nhận trả `TIME_DATA_UNRESOLVED`, không tự gắn nhãn hết hạn.
- [ ] Nêu rõ múi giờ, mốc kết thúc và quy ước nửa mở chỉ là cấu hình mô phỏng đã giao.
- [ ] Kiểm thử thiếu đầu vào phương án riêng giữ nguyên bản phân bổ, không mặc định sang `NB_SIM`.
- [ ] Đối chiếu tập dòng duy nhất, lượt khám, ảnh chụp phí và bản nền đúng phạm vi; lịch hẹn trùng không nhân đôi phí.
- [ ] Đối chiếu từng dòng đúng phương án, bảo toàn giá trị ròng từng dòng và tổng theo bên trước/sau.
- [ ] Kiểm thử bản nền hoặc ảnh chụp thay đổi dẫn đến chờ đầu vào mới, không ghi chồng hay tự sửa phiên bản yêu cầu.
- [ ] Kiểm thử gửi lại cùng mã/cùng dữ liệu trả đúng kết quả cũ; cùng mã/khác dữ liệu báo xung đột.
- [ ] Giữ bản nền, liên kết nguồn và nhật ký bắt buộc; không đánh dấu hoàn tất khi chỉ ghi được một phần.
- [ ] Kiểm thử vai trò chỉ xem không ghi được phân bổ; màn hình rà soát không chứa nội dung kết quả chuyên môn không cần thiết.
- [ ] Xác nhận gộp hồ sơ, hủy/thu/hoàn giả lập và điều chỉnh kết quả có dấu vết riêng, không bị luồng hết hạn phát lại hoặc sửa đè.
- [ ] Xác nhận toàn bộ đầu ra nằm trong sandbox: không giao dịch tiền, thông báo thu nợ, xác định quyền lợi/nghĩa vụ thật hoặc tác động đến khả năng chăm sóc.

## 11. Kết luận

Thiết kế xử lý hết hạn bảo lãnh cần giữ ranh giới rõ giữa thời gian, công việc rà soát, phiên bản phân bổ và dòng tiền. Sau khi có đầu vào thời hạn mờ được chấp nhận, việc quan sát đồng hồ chỉ tạo tín hiệu rà soát. Việc ghi phân loại lại trong bài chỉ là thao tác sandbox theo một phương án đã được phê duyệt sẵn, có tham chiếu nguồn và bản nền chính xác.

Một mô hình vận hành tốt phải giải thích được cả hai điều: vì sao chưa được thay đổi khi thiếu đầu vào và phiên bản mới đã được ghi theo phương án nào khi đủ đầu vào. Không lấy nhãn hết hạn làm căn cứ tự tạo khoản phải trả, không gắn nó với điều kiện chăm sóc và không biến bài tập mô phỏng thành quy trình thu nợ thật.

## Tài liệu tham khảo

Các trang chính thức dưới đây hỗ trợ tra cứu cấu trúc dữ liệu và khả năng truy vết, không cung cấp thẩm quyền để diễn giải bảo lãnh, chuyển nghĩa vụ hay thu tiền thật. `GUA`, `ALLOC`, trạng thái sandbox và khoảng thời gian nửa mở trong bài là thiết kế minh họa, không phải ánh xạ FHIR bắt buộc.

1. [HL7 FHIR R4 4.0.1 – Coverage](https://hl7.org/fhir/R4/coverage.html). Tra cứu định danh, thời hạn và ranh giới khái niệm; tài liệu phân biệt SelfPay với người bảo đảm cho tài khoản. Không đồng nhất Coverage với bản bảo lãnh hay suy nghĩa vụ từ thời hạn.
2. [HL7 FHIR R4 4.0.1 – Provenance](https://hl7.org/fhir/R4/provenance.html). Tra cứu liên kết từ phiên bản đích đến nguồn và tác nhân tham gia tạo/sửa dữ liệu; dùng để rà khả năng lần lại bản nền, ảnh chụp và đầu vào mô phỏng.
3. [HL7 FHIR R4 4.0.1 – AuditEvent](https://hl7.org/fhir/R4/auditevent.html). Tra cứu nhật ký sự kiện, thời điểm, tác nhân và kết quả thao tác, cùng giới hạn truy cập nhật ký; hỗ trợ phân biệt kiểm tra truy cập với nguồn gốc bản phân bổ.
4. [HL7 FHIR R4 4.0.1 – RESTful API, Managing Resource Contention](https://hl7.org/fhir/R4/http.html). Tra cứu nguyên tắc kiểm soát xung đột bằng phiên bản để tránh ghi mất thay đổi; bài chỉ vận dụng ở mức tiêu chí nghiệp vụ, không triển khai API tài chính hay dịch vụ thật.
