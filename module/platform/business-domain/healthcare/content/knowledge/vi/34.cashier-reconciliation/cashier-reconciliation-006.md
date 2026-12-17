# Phân biệt chênh lệch thời điểm, phí thanh toán và sai lệch số tiền

> **Trọng tâm bài học:** Phân loại từng cặp bản ghi giả lập theo hai trục riêng: khả năng quan sát theo tick và mức khớp với nhãn giảng viên đã cấp. **Nguyên tắc cốt lõi:** Chỉ kết luận khi đúng khóa, đúng phiên bản và đủ chứng cứ; không dùng độ chênh để tự tạo nhãn hoặc thay đổi dữ liệu nguồn.

## Mục tiêu học tập

- Nêu chứng cứ cần có trước khi gắn từng nhãn mô phỏng.
- So sánh hai giá trị điểm đúng đối tượng, phiên bản và tick quan sát.
- Phân biệt “đã quan sát thấy đến muộn” với “chưa có bản ghi để kết luận”.
- Kiểm thử trường hợp cùng một ca có cả nhãn thời điểm và nhãn phí nhưng vẫn còn phần không khớp.
- Truy vết kết luận tới đúng lượt khám và chỉ định giả lập mà không suy diễn từ hồ sơ người bệnh hoặc kết quả chuyên môn.

## 1. Phạm vi của bài học

Trong chương Đối soát thu ngân, cùng một biểu hiện “hai bản ghi không giống nhau” có thể được gắn các nhãn nghiệp vụ khác nhau. Bài học này giúp người phân tích nghiệp vụ mô tả và kiểm thử sự phân biệt đó trong **một bộ mô phỏng do giảng viên định nghĩa**, không dùng để quyết định hay thực hiện hoạt động tài chính ngoài đời.

> **Giới hạn thực hành:** Toàn bộ mã, mốc và số trong bài là giả lập. `t0`, `t1`… chỉ là tick tương đối của bộ mô phỏng, không tương ứng phút, giờ hoặc ngày. Đơn vị `điểm` không đổi được ra tiền, không biểu thị giá dịch vụ, tỷ lệ hay khoản phải trả. Các nhãn “phí thanh toán”, “chênh lệch thời điểm” và “sai lệch số tiền” là tên lớp do giảng viên cho sẵn, không phải kết luận về giao dịch thật. Không nhập thông tin tài khoản, phương tiện thanh toán hoặc dữ liệu người bệnh thật; không thực hiện bất kỳ hành động thanh toán, thu, giữ, hoàn hay di chuyển tiền nào.

Bài chỉ bàn về quan hệ giữa bản ghi, bằng chứng phân loại và trạng thái kiểm thử. Không đưa ra cách tính phí thực tế, hạch toán, xử lý tiền, quyết định nghĩa vụ pháp lý hay chỉ dẫn chuyên môn lâm sàng. Kiến thức BA cơ bản đã nằm trong BUSINESS_ANALYSIS nên không trình bày lại quy trình BA tổng quát.

## 2. Đúng đối tượng trước khi so sánh giá trị

Một hồ sơ người bệnh không phải một đơn vị so sánh duy nhất cho mọi hoạt động. Cùng hồ sơ có thể có nhiều lịch hẹn, lượt khám và chỉ định. Nếu ghép bản ghi chỉ vì chúng có cùng mã hồ sơ, hai điểm thuộc hai đối tượng khác nhau có thể bị hiểu nhầm là một sai lệch.

| Đối tượng giả lập | Ý nghĩa trong bài | Không được đồng nhất với |
|---|---|---|
| `HS-MO-01` | Hồ sơ định danh của người bệnh giả lập | Lịch hẹn hoặc lượt khám cụ thể |
| `LH-MO-01` | Một lịch hẹn | Bằng chứng đã có lượt khám |
| `LK-MO-01` | Lượt khám giả lập đã được tạo | Toàn bộ lịch sử của hồ sơ |
| `CD-MO-01` | Chỉ định/dòng dịch vụ thuộc lượt khám | Kết quả chuyên môn hoặc bản ghi điểm |
| `KQ-MO-01/v1` | Phiên bản kết quả mô phỏng gắn với chỉ định | Căn cứ tự động đổi điểm so sánh |
| `SS-MO-01/v1` | Đối tượng so sánh của bộ mô phỏng | Hồ sơ, lịch hẹn hoặc toàn bộ lượt khám |

Khóa so sánh của bài là `comparison_id + comparison_version`. Quan hệ về chỉ định và lượt khám được lưu để tra cứu ngữ cảnh, không thay thế khóa này. Giảng viên quy định mỗi khóa có tối đa một bản ghi X hợp lệ và một bản ghi Y hợp lệ. Hai bản ghi cùng khóa nhưng khác nội dung phải được báo là đầu vào xung đột, không được tự chọn bản ghi có điểm “hợp lý hơn”.

X và Y chỉ là **hai luồng dữ liệu của bộ mô phỏng**:

- **X:** ghi giá trị điểm tham chiếu `A` của đúng đối tượng so sánh.
- **Y:** ghi giá trị điểm quan sát `B` của cùng đối tượng và phiên bản.
- **Tập nhãn giảng viên:** cung cấp mã quy tắc, phiên bản, phạm vi tick và, nếu có, giá trị điểm `F` của nhãn phí.

Không diễn giải X là tiền phải thu, Y là tiền đã nhận hay F là phí thực tế. Tên hai luồng không hàm ý trách nhiệm của một bên thanh toán nào.

## 3. Hợp đồng mô phỏng do giảng viên cung cấp

Để mọi người giải cùng một đề, giảng viên ấn định bộ quy tắc sau. Đây không phải thông lệ của cơ sở y tế hay tổ chức thanh toán.

### 3.1. Các trường bắt buộc

| Trường | Nội dung dùng trong bài |
|---|---|
| `comparison_id`, `comparison_version` | Khóa xác định đúng đối tượng và phiên bản |
| `encounter_ref`, `order_ref` | Tham chiếu lượt khám và chỉ định giả lập |
| `source` | X hoặc Y |
| `event_tick` | Tick sự kiện mà bản ghi mô tả |
| `seen_tick` | Tick bộ mô phỏng nhìn thấy bản ghi |
| `points` | Số nguyên không âm, đơn vị điểm không quy đổi |
| `set_complete` | Cờ đề bài khẳng định dữ liệu của phiên bản đã đủ |
| `rule_id`, `rule_version` | Tham chiếu tập nhãn do giảng viên cấp |
| `classification_tick` | Tick tại đó người học đánh giá trạng thái |

`event_tick` và `seen_tick` có mục đích khác nhau. Một bản ghi có thể mô tả sự kiện tại `t2` nhưng chỉ xuất hiện trong màn hình mô phỏng ở `t5`. Không thay thế tick này bằng tick kia để làm dữ liệu trông đồng nhất.

### 3.2. Quy tắc nhãn định trước

Giảng viên cung cấp quy tắc `MO-R1/v1`, áp dụng cho các ca của bài từ `t0` đến hết `t9`:

Bộ nhãn được **niêm phong theo phiên bản đề**: người học chỉ đọc nhãn đã cấp, không sửa nhãn, tick hiệu lực hoặc điểm của nhãn. “Không cấp nhãn phí” là một dữ kiện được đề xác nhận; khác với việc không đọc được nhãn hoặc nhãn bị thiếu thông tin. Nếu đề có tham chiếu nhãn nhưng không xác định được hiệu lực, áp dụng quy tắc 8 bên dưới, không tự chuyển về F = 0. Một biến thể đề chỉ hợp lệ khi giảng viên cấp riêng, không phải kết quả người học chỉnh bản đề đang giải.

1. X xuất hiện tại `t1`. Y được kỳ vọng có thể quan sát tại `t3`. Kỳ vọng này chỉ là thuộc tính của bài tập.
2. Nếu đến tick quan sát vẫn chưa thấy Y, ghi **CHƯA_ĐỦ_DỮ_KIỆN**, kèm “đang chờ Y”. Không kết luận mất dữ liệu, có phí hoặc sai lệch số tiền.
3. Chỉ gắn chú thích **CHÊNH_THỜI_ĐIỂM** sau khi Y đã xuất hiện, cùng khóa/phiên bản và có `seen_tick` sau `t3`. Chú thích này mô tả việc đến muộn so với mốc của đề, không giải thích nguyên nhân thật.
4. Với ca được cấp nhãn phí `MO-F3/v1`, giảng viên ấn định `F = 3 điểm`. Nhãn chỉ có giá trị cho đúng khóa, phiên bản và khoảng tick được ghi trong đề. Không có nhãn hợp lệ thì không được tự lấy một độ chênh bằng 3 để suy ra có phí.
5. Khi X, Y cùng phiên bản và `set_complete = true`, đặt `D = A − B`. Nếu nhãn `MO-F3/v1` hợp lệ và `D = F`, trạng thái giá trị là **KHỚP_THEO_NHÃN_PHÍ**.
6. Nếu không có nhãn phí được cấp, giảng viên quy định `F = 0` cho phép so sánh của ca đó. `D = 0` cho trạng thái **KHỚP**. Đây là quy tắc của đề, không suy luận rằng ngoài đời “không thấy phí” nghĩa là phí bằng không.
7. Khi dữ kiện đã đủ nhưng `D ≠ F`, trạng thái giá trị là **SAI_LỆCH_SỐ_TIỀN_MÔ_PHỎNG**. Số `R = D − F` chỉ là phần chênh còn lại tính bằng điểm; không phải khoản cần xử lý.
8. Nếu khóa, phiên bản, đơn vị hoặc hiệu lực quy tắc không rõ, ghi **KHÔNG_ĐỦ_ĐIỀU_KIỆN_SO_SÁNH**, chưa tính kết luận giá trị.

Như vậy, “thời điểm” là một chú thích về khả năng quan sát; “khớp theo nhãn phí” và “sai lệch” là trạng thái so sánh giá trị. Hai trục này không loại trừ nhau. Một ca đến muộn vẫn có thể khớp theo nhãn phí, hoặc vẫn còn sai lệch sau khi áp dụng đúng nhãn được cấp.

## 4. Nhận diện ba dạng khác nhau

### 4.1. Chênh lệch thời điểm: thay đổi theo tick quan sát

Đặc trưng của ca này là người học thấy hai bức tranh khác nhau ở hai tick: tại tick sớm chưa đủ bản ghi; tại tick sau đã thấy bản ghi Y của đúng khóa và phiên bản. Giá trị A và B không nhất thiết chênh nhau.

Ví dụ ca `SS-T/v1` không có nhãn phí:

| Tick quan sát | Dữ liệu đang thấy | Trạng thái được ghi |
|---|---|---|
| `t3` | X = 120 điểm; chưa thấy Y | CHƯA_ĐỦ_DỮ_KIỆN, đang chờ Y |
| `t5` | X = 120 điểm; Y = 120 điểm; tập dữ liệu đủ | KHỚP; chú thích CHÊNH_THỜI_ĐIỂM |

Bản ghi Y mô tả sự kiện tại `t2` nhưng `seen_tick = t5`. Dữ kiện đến sau giải quyết được trạng thái đang chờ của ca, đồng thời để lại dấu vết rằng tại `t3` chưa thể kết luận. Không sửa lịch sử `t3` thành “đã khớp từ đầu”.

Điều quan trọng: không gọi mọi bản ghi thiếu là chênh lệch thời điểm đã được xác nhận. Nếu sau `t5` vẫn chưa có Y thì bộ đề vẫn chưa cung cấp đủ chứng cứ cho nhãn này. Chỉ ghi trạng thái đang thiếu, không bịa một tick Y sẽ xuất hiện.

### 4.2. Phí thanh toán: chỉ dùng nhãn được cấp, không đoán từ độ chênh

Ví dụ ca `SS-F/v1`: A = 120 điểm, B = 117 điểm; Y xuất hiện tại `t3`; `set_complete = true`. Đề bài gắn `MO-F3/v1` cho đúng ca trong khoảng `t0`…`t9`.

```text
A = 120 điểm
B = 117 điểm
D = A − B = 3 điểm
F = 3 điểm theo nhãn MO-F3/v1 do giảng viên cấp
R = D − F = 0 điểm
Kết luận giá trị: KHỚP_THEO_NHÃN_PHÍ
Chú thích thời điểm: không đến muộn theo MO-R1/v1
```

Kết luận này chỉ nói rằng giá trị của ca phù hợp bộ nhãn mô phỏng. Nó không xác nhận có một khoản phí thật, không xác nhận bên nào phải chịu phí và không cho phép thay đổi số liệu nguồn.

Nếu cùng A, B nhưng đề không cấp nhãn phí, ca phải được đánh giá theo quy tắc `F = 0` của đề. Khi đó kết luận sẽ khác. **Bằng nhau về con số không đồng nghĩa bằng nhau về chứng cứ nghiệp vụ.**

### 4.3. Sai lệch số tiền mô phỏng: vẫn không khớp sau khi đủ dữ kiện

Ví dụ ca `SS-V/v1`: A = 120 điểm, B = 116 điểm; nhãn `MO-F3/v1` hợp lệ; Y xuất hiện tại `t3`; dữ liệu đã đủ.

```text
D = 120 − 116 = 4 điểm
F = 3 điểm
R = 4 − 3 = 1 điểm
Kết luận giá trị: SAI_LỆCH_SỐ_TIỀN_MÔ_PHỎNG
```

Người học chỉ được ghi “còn 1 điểm không khớp quy tắc đề bài”. Không suy ra nguyên nhân là nhân viên, hệ thống, người bệnh hay một bên thanh toán; cũng không đề xuất thu, trả, bù, ghi sổ hoặc điều chỉnh tiền.

Nếu đổi B thành 124 điểm trong một ca độc lập, `D = −4` và `R = −7`. Dấu âm phải được giữ nguyên trong phép so sánh theo định nghĩa A − B. Nó không phải chỉ dẫn về chiều chuyển tiền hay nghĩa vụ của bất kỳ bên nào. Không dùng trị tuyệt đối để biến số âm thành một nhãn phí vừa ý.

## 5. Trình tự phân loại ở mức đặc tả nghiệp vụ

```mermaid
flowchart TD
    A["Nhận bộ dữ liệu giả lập tại tick quan sát"] --> B{"Khóa, phiên bản, đơn vị và quy tắc rõ?"}
    B -- Không --> C["Không đủ điều kiện so sánh"]
    B -- Có --> D{"Đã thấy X, Y và tập dữ liệu đủ?"}
    D -- Không --> E["Chưa đủ dữ kiện; ghi rõ phần đang thiếu"]
    D -- Có --> F["Ghi chú Y có đến sau tick kỳ vọng hay không"]
    F --> G["Đọc F từ quy tắc hoặc nhãn giảng viên"]
    G --> H["Tính D bằng A trừ B; R bằng D trừ F"]
    H --> I{"R bằng 0?"}
    I -- Không --> J["Sai lệch số tiền mô phỏng"]
    I -- Có --> K{"Có nhãn phí hợp lệ?"}
    K -- Có --> L["Khớp theo nhãn phí"]
    K -- Không --> M["Khớp"]
```

Sơ đồ chỉ hỗ trợ đọc dữ liệu mô phỏng, không tích hợp với hệ thống thanh toán và không kích hoạt hành động ngoài bộ bài tập.

Các kiểm tra cần được tách riêng:

- **Đủ điều kiện:** hai bản ghi có thực sự thuộc cùng đối tượng, phiên bản và đơn vị không?
- **Đủ dữ kiện:** đã có cả hai bản ghi và xác nhận tập dữ liệu đủ chưa?
- **Thời điểm:** với dữ kiện đã thấy, Y xuất hiện trước, đúng hay sau tick kỳ vọng của đề?
- **Giá trị:** độ chênh có đúng nhãn được cấp cho ca không?
- **Dấu vết:** kết luận dựa trên bản ghi nào, quy tắc nào, tại tick nào?

Không dùng một trạng thái chung “đã xong” để thay thế các kiểm tra trên. Nếu không lưu tick quan sát, người đọc sau có thể không phân biệt được một kết luận dựa trên dữ liệu đầy đủ với một phỏng đoán tại thời điểm dữ liệu còn thiếu.

## 6. Sản phẩm mẫu: một lượt khám giả lập có nhiều đối tượng so sánh

### 6.1. Dữ kiện

Hồ sơ `HS-MO-01` có lịch hẹn `LH-MO-01`, lượt khám `LK-MO-01` và ba chỉ định giả lập `CD-MO-01`, `CD-MO-02`, `CD-MO-03`. Chúng chỉ dùng để phân biệt quan hệ nghiệp vụ, không mô tả bệnh, phương pháp chẩn đoán hay điều trị.

Giảng viên cấp ba ca độc lập dưới đây. Mỗi ca có phiên bản `v1`, X tại `t1`, tick kỳ vọng nhìn thấy Y là `t3`. Mọi điểm đều không quy đổi và không được cộng thành tổng của một lượt khám.

| Ca | Chỉ định tham chiếu | A | B khi Y xuất hiện | `seen_tick` của Y | Nhãn phí | Tập dữ liệu đủ từ |
|---|---|---:|---:|---|---|---|
| `SS-E1` | `CD-MO-01` | 120 | 120 | `t5` | Không có; F = 0 theo đề | `t5` |
| `SS-E2` | `CD-MO-02` | 120 | 117 | `t3` | `MO-F3/v1`, F = 3 | `t3` |
| `SS-E3` | `CD-MO-03` | 120 | 116 | `t5` | `MO-F3/v1`, F = 3 | `t5` |

Nhãn của `SS-E2` và `SS-E3` có hiệu lực `t0`…`t9`; mọi bản ghi cùng ca đều có đúng khóa và phiên bản. Với `SS-E1` và `SS-E3`, `event_tick` của Y là `t2` dù chỉ được nhìn thấy tại `t5`.

Đầu vào của mỗi lần đánh giá chỉ gồm bản ghi đã nhìn thấy đến tick đó và bộ nhãn niêm phong. Người học xác nhận khóa/phiên bản, kiểm tra độ đủ của tập, ghi hai trục kết luận rồi nộp bảng chú giải dưới đây. Người rà soát đọc lại nguồn và quy tắc để kiểm chứng; đầu ra dừng ở chú giải học tập, không thay đổi bất kỳ đối tượng nguồn nào.

### 6.2. Yêu cầu người học thực hiện

1. Lập bảng kết luận tại `t3` và `t5` cho từng ca.
2. Chỉ tính D, F, R khi ca đã đủ điều kiện và đủ dữ kiện.
3. Tách trạng thái giá trị khỏi chú thích thời điểm.
4. Ghi rõ bản ghi và phiên bản quy tắc làm căn cứ.
5. Không thay đổi A hoặc B để làm ca khớp.

### 6.3. Bảng tự đối chiếu

| Ca / tick | Trạng thái giá trị | Chú thích thời điểm | Căn cứ |
|---|---|---|---|
| E1 / `t3` | CHƯA_ĐỦ_DỮ_KIỆN | Chưa xác nhận; đang chờ Y | Chỉ nhìn thấy X |
| E1 / `t5` | KHỚP | CHÊNH_THỜI_ĐIỂM | D = 0, F = 0, R = 0; Y xuất hiện sau `t3` |
| E2 / `t3` | KHỚP_THEO_NHÃN_PHÍ | Không đến muộn | D = 3, F = 3, R = 0 |
| E2 / `t5` | KHỚP_THEO_NHÃN_PHÍ | Không đến muộn | D = 3, F = 3, R = 0; cùng bản ghi và quy tắc, không có phiên bản mới |
| E3 / `t3` | CHƯA_ĐỦ_DỮ_KIỆN | Chưa xác nhận; đang chờ Y | Không tính D từ giá trị Y chưa thấy |
| E3 / `t5` | SAI_LỆCH_SỐ_TIỀN_MÔ_PHỎNG | CHÊNH_THỜI_ĐIỂM | D = 4, F = 3, R = 1 |

Ca E3 cho thấy “đến muộn” không giải thích hết chênh lệch giá trị. Ca E2 cho thấy chênh A và B không đồng nghĩa sai lệch khi có đúng nhãn mô phỏng. Ca E1 cho thấy bản ghi đến muộn có thể không có bất kỳ chênh lệch giá trị nào.

Bảng dùng E1, E2, E3 làm tên rút gọn của `SS-E1/v1`, `SS-E2/v1`, `SS-E3/v1`. Mọi dòng tham chiếu `MO-R1/v1`; dòng E2 và E3 kèm `MO-F3/v1`. Nguồn X của ca `SS-En/v1` mang mã `X-En/v1`, nguồn Y mang mã `Y-En/v1`, với n lần lượt là 1, 2, 3. Tại `t3`, dòng E1/E3 chỉ liệt kê X đã thấy và phần thiếu Y; không đưa Y chưa quan sát vào chứng cứ. Tại `t5`, hai nguồn được liệt kê riêng, không thay thế chú giải cũ tại `t3`. Các ô chưa đủ dữ kiện không có D, F, R đã tính.

### 6.4. Tiêu chí chấp nhận của bản đặc tả

- Tại `t3`, E1 và E3 không được gắn kết luận giá trị cuối cùng.
- Tại `t5`, E3 phải giữ đồng thời trạng thái sai lệch giá trị và chú thích thời điểm.
- Khi giảng viên cấp biến thể độc lập của E2 với dữ kiện xác nhận không có nhãn phí, hệ thống bài tập không được tự phục hồi nhãn chỉ vì D bằng 3.
- Khi thay `comparison_version` của Y thành `v2` nhưng X vẫn là `v1`, ca phải dừng ở KHÔNG_ĐỦ_ĐIỀU_KIỆN_SO_SÁNH.
- Khi xem lại kết luận tại `t3`, dữ liệu đến ở `t5` không được làm mất nội dung đã quan sát tại `t3`.
- Kết quả phân loại chỉ là chú giải học tập; không có nút hoặc liên kết thực hiện hoạt động tài chính.

### 6.5. Vì sao chọn các điểm thiết kế này?

1. **Khóa so sánh riêng thay vì mã hồ sơ:** E1, E2, E3 cùng lượt khám nhưng là ba ca độc lập. Ghép theo khóa và phiên bản tránh lấy Y của E2 để lấp chỗ trống cho E1 tại `t3`.
2. **Hai trục thay vì một nhãn duy nhất:** E3 tại `t5` vừa đến muộn vừa không khớp nhãn. Nếu chỉ có một ô “lý do”, việc chọn nhãn thời điểm sẽ che mất R = 1 điểm.
3. **Lưu ảnh chụp chứng cứ theo tick:** kết luận tại `t3` phải tái hiện đúng những gì người học đã thấy. Dữ kiện tới `t5` tạo chú giải mới, giúp giải thích thay đổi mà không viết lại lịch sử.
4. **Nhãn niêm phong theo đúng phạm vi:** F = 3 chỉ áp dụng nơi giảng viên đã cấp. Điều này phân biệt bằng chứng được cung cấp với việc người học đoán nhãn từ D; điểm không mang nghĩa phí hoặc trách nhiệm thật.

**Nhánh biên để nghiệm thu:** Given X-E3/v1 và một Y-E3/v2 có điểm giống Y-E3/v1, When đánh giá đối tượng `SS-E3/v1`, Then ghi KHÔNG_ĐỦ_ĐIỀU_KIỆN_SO_SÁNH, nêu lệch phiên bản và không tính R. Giá trị giống nhau không khắc phục được sai khóa phiên bản. Nếu thay vào đó đúng Y-E3/v1 đã thấy nhưng `set_complete = false`, ghi CHƯA_ĐỦ_DỮ_KIỆN; hai kiểu dừng có căn cứ khác nhau.

## 7. Những nhánh ngoại lệ trong ngữ cảnh vận hành y tế

### 7.1. Đặt trùng lịch không phải trùng đối tượng so sánh

Nếu `LH-MO-01` và `LH-MO-02` cùng tham chiếu một hồ sơ, đó là dữ kiện về lịch hẹn. Chưa có bằng chứng rằng các bản ghi so sánh của hai lượt khám cũng là một. Bài chỉ yêu cầu ghi nhận hai tham chiếu riêng và không ghép X của lượt này với Y của lượt kia. Cách xử lý lịch hẹn nằm ngoài bộ phân loại giá trị này.

### 7.2. Gộp hồ sơ không làm mất lịch sử khóa

Giả sử giảng viên cung cấp sự kiện mô phỏng “đã được người có vai trò phê duyệt cho phép liên kết hồ sơ trùng”, kèm ánh xạ hồ sơ cũ sang hồ sơ dùng để tra cứu hiện tại. Người học giữ nguyên `comparison_id`, lượt khám, chỉ định và phiên bản nguồn. Không tự động gộp các điểm vì mã hồ sơ đã được liên kết; không xóa dấu vết tham chiếu cũ. Sự kiện giả lập này không yêu cầu thực hiện gộp bất kỳ hồ sơ thật nào.

### 7.3. Nhãn hủy dịch vụ là dữ kiện, không phải lệnh tài chính

Một chỉ định được gắn `CANCELLED_SIM` có thể làm thay đổi bối cảnh bài tập, nhưng bản thân nhãn đó không cho biết phải đổi A, B hay F như thế nào. Nếu giảng viên chưa cấp phiên bản so sánh mới, người học chỉ ghi “chưa có dữ kiện phiên bản sau sự kiện hủy”. Không suy ra khoản hoàn, thu thêm, bù hoặc thao tác thanh toán.

### 7.4. Điều chỉnh kết quả phải giữ quan hệ phiên bản

Khi `KQ-MO-01/v2` thay cho `v1` trong bộ dữ liệu học tập, người học vẫn xem được cả hai phiên bản và liên kết thay thế. Kết quả chuyên môn đổi phiên bản không tự động làm bản ghi điểm đổi phiên bản. Chỉ so sánh phiên bản đối tượng SS mà đề chỉ định; không dùng nội dung kết quả để tự đánh giá mức điểm.

### 7.5. Trách nhiệm của từng bên là trường được cấp riêng

Nếu bài mở rộng có vai trò “người bệnh giả lập”, “bên bảo trợ giả lập” và “đơn vị mô phỏng”, giảng viên phải cấp riêng trường trách nhiệm cho từng vai trò. Bài hiện tại không cấp trường đó nên không phân bổ điểm cho bên nào. Nhãn phí hoặc dấu của R không đủ để suy ra phần viện phí của từng bên, quyền lợi bảo hiểm hoặc nghĩa vụ thanh toán ngoài đời.

## 8. Quyền xem và dấu vết kết luận trong lớp học

Bộ dữ liệu không chứa tên người thật, kết quả chuyên môn chi tiết hoặc thông tin thanh toán. Dù vậy, thiết kế bài tập vẫn tách quyền để thể hiện nguyên tắc vận hành:

| Vai trò mô phỏng | Được xem/thực hiện trong bài tập | Không được thực hiện |
|---|---|---|
| Người học phân loại | Các mã giả, điểm, tick và quy tắc được giao; ghi câu trả lời | Sửa X, Y hoặc tự tạo nhãn phí |
| Người rà soát bài | Xem câu trả lời, dữ kiện và giải thích nhãn | Dùng kết quả để kích hoạt hoạt động tài chính |
| Giảng viên | Cấp phiên bản đề và nhãn chuẩn | Trộn dữ liệu thật vào bài này |
| Người xem quan hệ chuyên môn giả lập | Xem chỉ định/kết quả được cấp trong đề | Suy ra quyền xem dữ liệu khác từ cùng mã hồ sơ |

Một kết luận có thể ghi ở dạng sau:

```text
annotation_id: NOTE-MO-03
comparison_ref: SS-E3/v1
classification_tick: t5
source_refs: X-E3/v1, Y-E3/v1
rule_ref: MO-R1/v1
fee_label_ref: MO-F3/v1
value_state: SAI_LECH_SO_TIEN_MO_PHONG
timing_note: CHENH_THOI_DIEM
points_delta: 4
points_residual: 1
reason: Dữ liệu đủ; nhãn được cấp là 3 điểm, độ chênh là 4 điểm.
author_role: LEARNER_SIM
```

Đây là mẫu chú giải, không phải cấu trúc kết nối thanh toán. Khi giảng viên cấp `MO-R1/v2`, tạo một lần đánh giá mới tham chiếu phiên bản mới; không ghi đè quy tắc của kết luận cũ. Việc lưu câu trả lời mới không sửa bản ghi nguồn.

## Lỗi thường gặp và cách sửa

| Biểu hiện sai | Nguyên nhân hoặc hệ quả trong bộ đề | Cách sửa đặc tả |
|---|---|---|
| Chưa thấy Y đã kết luận “lệch thời điểm” | Chưa có chứng cứ Y sẽ xuất hiện | Giữ CHƯA_ĐỦ_DỮ_KIỆN và tick quan sát |
| D bằng 3 nên tự gắn nhãn phí | Số học không chứng minh nhãn được cấp; có thể biến ca sai lệch thành khớp giả | Kiểm tra mã, phiên bản, phạm vi áp dụng của nhãn; chỉ dùng nhãn niêm phong |
| Có nhãn phí thì bỏ qua toàn bộ chênh lệch | D có thể khác F nên nhãn không chứng minh toàn bộ ca đã khớp | Ghi D, F, R riêng, giữ phần không khớp |
| Ghép theo hồ sơ thay vì khóa SS | Một hồ sơ có nhiều đối tượng; có thể ghép nhầm hai chỉ định | Ghép đúng `comparison_id + comparison_version` |
| Lấy bản ghi khác phiên bản để đủ cặp | Giá trị không cùng căn cứ; phép so sánh có thể tạo kết luận sai | Dừng ở KHÔNG_ĐỦ_ĐIỀU_KIỆN_SO_SÁNH và ghi hai phiên bản |
| Dùng tổng bù trừ các ca | Một ca khớp có thể che ca khác không khớp | Đánh giá từng khóa; không cộng các ca độc lập |
| Tự sửa điểm để màn hình hết chênh | Làm mất chứng cứ của đề | Chỉ bổ sung chú giải có nguồn gốc |
| Suy từ kết quả sửa đổi sang điểm mới | Hai loại phiên bản có mục đích riêng | Đợi dữ kiện SS mới được giảng viên cấp |
| Cho rằng nhãn phí xác định người chịu | Đề chưa cung cấp trách nhiệm từng bên | Giữ trường trách nhiệm là chưa có dữ kiện |

## Bài thực hành

Giữ nguyên `MO-R1/v1`. Các ca dưới đây độc lập, cùng `v1`, đơn vị điểm không quy đổi. Không cộng dồn chúng. Tất cả nhãn được nêu đều áp dụng đúng khóa và có hiệu lực `t0`…`t9`; khi có đủ X, Y thì `set_complete = true`, trừ khi đề nói khác.

1. **BT-A:** A = 90 tại `t1`; Y = 90 xuất hiện tại `t4`; không cấp nhãn phí. Ghi kết luận tại `t3`, sau đó tại `t4`.
2. **BT-B:** A = 90; Y = 87 xuất hiện tại `t3`; không cấp nhãn phí. Có được gắn KHỚP_THEO_NHÃN_PHÍ không? Ghi D, F, R và lý do.
3. **BT-C:** A = 90; Y = 87 xuất hiện tại `t4`; có nhãn F = 3. Phân biệt hai trục kết luận tại `t4`.
4. **BT-D:** X mang `SS-BTD/v1`, Y mang `SS-BTD/v2`; giá trị lần lượt là 90 và 87; nhãn F = 3 chỉ áp dụng `v1`. Có được tính kết luận giá trị không?
5. **BT-E:** A = 90; Y = 86 xuất hiện tại `t3`; có nhãn F = 3, nhưng `set_complete = false` tại tick đang xem. Người học có được chốt sai lệch 1 điểm chưa? Tại `t5`, giảng viên cấp cờ đủ dữ liệu, giữ nguyên X, Y và nhãn; thiết kế hai dòng chú giải với khóa `SS-BTE/v1`, nguồn `X-BTE/v1`, `Y-BTE/v1`, quy tắc, tick, trạng thái và lý do, để chứng minh lịch sử `t3` không bị ghi đè.

Khi tự đối chiếu, ưu tiên giải thích **tại sao đủ hoặc chưa đủ chứng cứ** thay vì chỉ ghi tên nhãn. Bản trả lời nên có khóa, phiên bản, tick, dữ kiện có sẵn, quy tắc áp dụng và kết luận; không đề xuất hành động tài chính nào.

<details>
<summary>Đáp án gợi ý 5 bài thực hành</summary>

1. **BT-A:** Tại `t3`: CHƯA_ĐỦ_DỮ_KIỆN, chờ Y, chưa tính D/F/R và chưa xác nhận chú thích đến muộn. Tại `t4`: D = 0, F = 0 theo dữ kiện không cấp nhãn, R = 0 điểm; KHỚP và CHÊNH_THỜI_ĐIỂM vì Y đã thấy sau `t3`. Giữ hai lần quan sát riêng vì chúng dựa trên hai tập chứng cứ khác nhau.
2. **BT-B:** Tại `t3`: D = 3, F = 0, R = 3 điểm; SAI_LỆCH_SỐ_TIỀN_MÔ_PHỎNG, không đến muộn. Không được gắn KHỚP_THEO_NHÃN_PHÍ, vì đề xác nhận không có nhãn; D = 3 không tạo ra quyền tự thêm F = 3.
3. **BT-C:** Tại `t4`: D = 3, F = 3, R = 0 điểm; trạng thái giá trị KHỚP_THEO_NHÃN_PHÍ, chú thích CHÊNH_THỜI_ĐIỂM. Hai kết luận cùng tồn tại: đủ bằng chứng cho mức khớp và đủ bằng chứng cho việc Y xuất hiện muộn so với tick kỳ vọng.
4. **BT-D:** Ghi KHÔNG_ĐỦ_ĐIỀU_KIỆN_SO_SÁNH, nêu X/v1 khác Y/v2 và nhãn chỉ bao phủ v1. Không tính D/F/R để kết luận ca này; các điểm giống dạng ca khác không giải quyết được việc khác phiên bản.
5. **BT-E:** Chưa được chốt tại `t3` vì cờ đủ dữ liệu còn false. Hai dòng gợi ý dưới đây đều tham chiếu `SS-BTE/v1`, nguồn `X-BTE/v1`, `Y-BTE/v1`, `MO-R1/v1` và nhãn `MO-F3/v1`; không có phiên bản nguồn mới:

   | Tick | Dữ kiện độ đủ | Kết luận và lý do |
   |---|---|---|
   | `t3` | X/Y đã thấy; `set_complete = false` | CHƯA_ĐỦ_DỮ_KIỆN; không chốt D/F/R. Y thấy tại `t3` nên không có bằng chứng đến muộn |
   | `t5` | X/Y không đổi; `set_complete = true` | D = 4, F = 3, R = 1 điểm; SAI_LỆCH_SỐ_TIỀN_MÔ_PHỎNG. Không đến muộn vì `seen_tick` của Y vẫn là `t3`, không phải tick đánh giá `t5` |

   Giữ dòng `t3` và thêm dòng `t5`, vì thay đổi độ đủ của tập không có nghĩa được sửa chứng cứ của lần đánh giá trước. Các dòng chỉ là câu trả lời học tập.

</details>

## Câu hỏi tự kiểm tra

1. `event_tick`, `seen_tick` và `classification_tick` khác nhau ở điểm nào?
2. Vì sao một mã hồ sơ chung chưa đủ để xác nhận X và Y thuộc cùng đối tượng so sánh?
3. Một tham chiếu nhãn phí không đọc rõ phiên bản có được coi như dữ kiện “không cấp nhãn phí” để dùng F = 0 không? Vì sao?
4. Hai bản ghi Y cùng khóa/phiên bản nhưng có điểm khác nhau xuất hiện trong đề. Có được chọn bản ghi làm R gần 0 hơn không?
5. Nhãn KQ/v2 thay KQ/v1 cho biết điều gì về phiên bản SS và quyền xem các bản ghi liên quan?
6. Có được dùng dấu âm của R hoặc nhãn phí để xác định phần trách nhiệm của một bên trong bài không?

<details>
<summary>Đáp án gợi ý 6 câu hỏi tự kiểm tra</summary>

1. `event_tick` mô tả tick sự kiện của bản ghi; `seen_tick` là tick bộ mô phỏng nhìn thấy bản ghi; `classification_tick` là tick đánh giá. Tách ba trường giúp xác định đúng dữ kiện sẵn có khi ra kết luận, không nhầm sự kiện xảy ra với việc dữ kiện đã được quan sát.
2. Một hồ sơ có nhiều lịch hẹn, lượt khám và chỉ định; ghép theo hồ sơ có thể lấy sai cặp. Cần đúng `comparison_id + comparison_version` và kiểm tra đơn vị, quy tắc theo đề.
3. Không. Nhãn tham chiếu không rõ phiên bản/hiệu lực làm ca KHÔNG_ĐỦ_ĐIỀU_KIỆN_SO_SÁNH. F = 0 chỉ dành cho ca mà giảng viên xác nhận không cấp nhãn phí, không phải cách bù thông tin nhãn bị thiếu.
4. Không. Đề chỉ cho tối đa một X và một Y hợp lệ cho mỗi khóa; hai Y khác nội dung là đầu vào xung đột. Ghi rõ hai mã nguồn và xung đột, chưa kết luận giá trị cho đến khi giảng viên cung cấp đề nhất quán; không chọn theo điểm mong muốn.
5. Chỉ biết quan hệ thay thế của kết quả giả lập, không biết SS đã đổi phiên bản. Cũng không tạo quyền xem bản ghi khác; phải dùng phiên bản SS và phạm vi quyền riêng được đề cấp, vì các đối tượng có mục đích khác nhau.
6. Không. R là hiệu có dấu theo định nghĩa của bộ điểm; nhãn chỉ mô tả mức khớp do giảng viên ấn định. Bài không cấp trường trách nhiệm cho từng bên nên không thể suy ra phân bổ, quyền lợi hoặc nghĩa vụ thật.

</details>

## Checklist nghiệm thu

- [ ] Xác nhận toàn bộ mã là giả, tick chỉ tương đối, mọi giá trị là điểm không quy đổi.
- [ ] Kiểm tra cặp X/Y cùng `comparison_id`, `comparison_version` và đơn vị trước khi kết luận.
- [ ] Đối chiếu hiệu lực quy tắc/nhãn niêm phong; phân biệt không cấp nhãn với nhãn không xác định được.
- [ ] Dừng khi có nguồn trùng khóa nhưng khác nội dung; không tự chọn bản ghi thuận lợi.
- [ ] Chỉ chốt giá trị khi X/Y đã thấy và `set_complete = true`; phần thiếu được ghi rõ.
- [ ] Giữ `event_tick`, `seen_tick`, `classification_tick` riêng; không hồi tố dữ kiện chưa thấy.
- [ ] Ghi trạng thái giá trị và chú thích thời điểm ở hai trường riêng, kể cả khi cùng xuất hiện.
- [ ] Kiểm chứng D = A − B và R = D − F có giữ dấu; không cộng bù các ca độc lập.
- [ ] Lưu nguồn, phiên bản quy tắc, tick và lý do cho từng chú giải; giữ nguyên lần đánh giá cũ.
- [ ] Xác nhận liên kết hồ sơ, lịch hẹn, lượt khám, chỉ định, kết quả không làm tự đổi SS hoặc quyền xem.
- [ ] Không suy diễn trách nhiệm của bên nào khi đề chưa cấp trường đó; không có chỉ dẫn hoặc thao tác tài chính/lâm sàng.

## 9. Tóm tắt

Phân biệt ba dạng trong bài không bắt đầu từ phép trừ mà từ khóa, phiên bản, tick quan sát và nhãn được cấp. Chưa thấy bản ghi thì chưa kết luận nguyên nhân. Nhãn phí chỉ giải thích đúng giá trị do giảng viên quy định cho đúng ca. Khi dữ liệu đã đủ mà độ chênh không khớp nhãn, chỉ ghi phần chênh còn lại bằng điểm mô phỏng và giữ dấu vết.

Trong ngữ cảnh y tế, hồ sơ, lịch hẹn, lượt khám, chỉ định và kết quả vẫn là các đối tượng riêng. Phân loại bản ghi không tạo quyền xem dữ liệu khác, không xác định phần viện phí của từng bên và không cho phép thực hiện bất kỳ hoạt động tài chính hay chuyên môn lâm sàng nào.

## Tài liệu tham khảo

Các nguồn chính thống dưới đây hỗ trợ phân biệt đối tượng, phiên bản và dấu vết khi đọc bản ghi vận hành y tế. Các mã `MO-R1`, `MO-F3`, tick và phép phân loại bằng điểm là quy ước niêm phong của giảng viên, không phải quy tắc phí hoặc đối soát thật do HL7 ban hành; không ánh xạ trực tiếp cấu trúc chú giải trong bài thành tài nguyên FHIR.

1. [HL7 FHIR R4, Provenance: Detailed Descriptions](https://hl7.org/fhir/R4/provenance-definitions.html). Tra các trường `target`, `occurred[x]`, `recorded` để phân biệt nguồn/phiên bản với thời điểm sự kiện và thời điểm ghi nhận.
2. [HL7 FHIR R4, Resource References](https://hl7.org/fhir/R4/references.html). Tra định danh và tham chiếu phiên bản để rà soát lý do không ghép các bản ghi chỉ vì cùng hồ sơ.
3. [HL7 FHIR R4, Encounter: Boundaries and Relationships](https://hl7.org/fhir/R4/encounter.html#bnr). Tra ranh giới Appointment và Encounter để giữ riêng lịch hẹn với lượt khám trong ngữ cảnh các ca so sánh.
4. [HL7 FHIR R4, DiagnosticReport: Boundaries and Relationships](https://hl7.org/fhir/R4/diagnosticreport.html#bnr). Tra quan hệ báo cáo kết quả với yêu cầu dịch vụ; chỉ dùng để phân biệt đối tượng tham chiếu, không diễn giải kết quả chuyên môn hay giá trị điểm.
