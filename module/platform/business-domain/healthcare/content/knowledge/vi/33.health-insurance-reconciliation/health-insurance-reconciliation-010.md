# Đối soát quyết toán lại của kỳ trước và giữ lịch sử thay đổi

> **Trọng tâm bài học:** Tách bản so sánh của vòng cũ khỏi bản so sánh dùng quan sát muộn trên cùng một tập dòng đã đóng. **Nguyên tắc cốt lõi:** Giữ nguyên ảnh chụp, bản kê và quy tắc của mỗi phiên bản; giải thích thay đổi ở cấp dòng trước khi đọc tổng.

## Mục tiêu học tập

- Phân biệt kết quả so sánh của vòng cũ với bản quan sát được lập sau vòng đó.
- Xác định một phạm vi đóng bằng danh sách dòng, phiên bản dữ liệu và phiên bản quy tắc.
- Lập bảng giải thích thay đổi từng dòng mà không ghi đè ảnh chụp cũ.
- Tách thay đổi dữ liệu, thay đổi liên kết định danh và thay đổi cách so sánh.
- Chỉ ra quyền xem, quyền lập bản so sánh và quyền xác nhận phiên bản dùng trong bài tập.

## 1. Phạm vi của bài học

Trong chương Đối soát bảo hiểm, một tình huống khó của phân tích nghiệp vụ là giải thích vì sao một bảng đã được ghi nhận ở vòng học trước lại khác với dữ liệu quan sát ở vòng sau. Nếu chỉ thay số cũ bằng số mới, người đọc mất khả năng biết nhóm đã nhìn thấy gì, đã dùng quy tắc nào và đã kết luận trên phạm vi nào.

Bài này dùng cụm từ trong tiêu đề theo nghĩa **so sánh lại các ảnh chụp dữ liệu của một bài tập lớp học**. Toàn bộ mã, chu kỳ và số liệu bên dưới đều hư cấu. Đơn vị duy nhất là **điểm lớp học không quy đổi**, không có giá trị tiền tệ, không đại diện cho giá dịch vụ, quyền lợi bảo hiểm, nghĩa vụ của bất kỳ bên nào hay giá trị kết quả chuyên môn. Không có tỷ giá, hệ số quy đổi hoặc hành động tài chính được suy ra từ điểm.

Sản phẩm cần phân tích là một bản so sánh có nguồn gốc rõ ràng: ảnh chụp nào thuộc vòng học cũ, ảnh chụp nào là quan sát sau đó, dòng nào thực sự cùng phạm vi và điều gì đã thay đổi ở từng dòng. Bài không hướng dẫn điều chỉnh quyết toán thực tế, kế toán, thuế, hồ sơ pháp lý, nộp biểu mẫu, xác định điều kiện được hưởng hay trách nhiệm chi trả. Bài cũng không mô tả chuyển tiền, thanh toán, thu hồi hay thu tiền. Nội dung chỉ giới hạn ở vận hành dữ liệu mô phỏng, không hướng dẫn chẩn đoán hoặc điều trị.

## 2. Câu hỏi nghiệp vụ trước khi so sánh lại

Một câu hỏi chung chung như “kỳ trước giờ đúng bao nhiêu?” chưa đủ để tạo yêu cầu. Nó có thể nói về ba đối tượng khác nhau:

| Câu hỏi cần trả lời | Cặp dữ liệu cần dùng | Ý nghĩa đầu ra |
|---|---|---|
| Vòng cũ đã quan sát thấy gì? | Ảnh chụp A0 và B0 đã được lưu cùng vòng cũ | Tái hiện nguyên trạng kết quả lịch sử |
| Với cùng tập dòng cũ, quan sát muộn khác gì? | Giữ A0 và phạm vi cũ, so với phần tương ứng của B1 | Giải thích thay đổi quan sát, không thay kết quả cũ |
| Nếu dùng quy tắc lớp học mới thì cách nhóm dòng khác gì? | Một nhánh thử nghiệm có mã quy tắc mới | Minh họa tác động của quy tắc; không trộn với hai câu hỏi trên |

A và B ở đây chỉ là **hai nguồn dữ liệu lớp học**, không phải hai bên có nghĩa vụ tài chính. Một dòng có chênh lệch điểm cũng không cho phép kết luận bên nào phải chịu một khoản tiền, có quyền lợi bảo hiểm hay có lỗi ngoài đời.

Khi nhận yêu cầu, người phân tích phải chốt rõ câu hỏi nào được chọn. Bài mẫu chọn câu hỏi thứ hai, nhưng luôn giữ câu trả lời cho câu hỏi thứ nhất để người đọc đối chiếu được. Nhánh dùng quy tắc mới chỉ được nhận diện là một tình huống riêng, không được âm thầm đưa vào kết quả.

## 3. Đóng phạm vi vòng cũ bằng một bản kê

### 3.1. Một chu kỳ cần nhiều hơn nhãn kỳ

Đặt tên `C-07` cho vòng học cũ và `O-08` cho lần quan sát sau. Đây là nhãn tuần tự, không phải kỳ báo cáo thật. Cùng nhãn `C-07` nhưng một lần lấy ba dòng, lần khác lấy bốn dòng thì hai tổng không còn cùng ý nghĩa.

Bản kê phạm vi tối thiểu của bài mẫu gồm:

| Thuộc tính | Giá trị mô phỏng | Mục đích |
|---|---|---|
| Vòng gốc | `C-07` | Chỉ vòng học được khảo sát |
| Tập dòng gốc | `L01, L02, L03, L04` | Làm rõ bốn dòng được phép so sánh |
| Hai ảnh chụp gốc | `SN-A0`, `SN-B0` | Tái hiện dữ liệu mà vòng cũ đã dùng |
| Quy tắc so sánh gốc | `RULE-1` | Ghép theo mã dòng ổn định, tính B trừ A |
| Bản liên kết định danh gốc | `MAP-1` | Giải thích mã hồ sơ tại lúc ghi nhận cũ |
| Kết quả gốc | `CMP-0` | Trỏ tới hai ảnh chụp và bản kê cụ thể |
| Lần quan sát muộn | `O-08`, ảnh chụp `SN-B1` | Tách thời điểm nhìn thấy thông tin mới |

Không dùng một câu truy vấn động như “mọi dòng hiện có mang nhãn C-07” để tái hiện vòng cũ. Nếu sau này xuất hiện dòng mới mang nhãn đó, kết quả truy vấn sẽ thay đổi. Trong mô hình bài tập, danh sách dòng gốc được lưu như một phần của bản kê, không phụ thuộc vào danh sách hiện tại trên màn hình.

### 3.2. Hai trục cần giữ riêng

- **Thuộc phạm vi nào:** dòng có thuộc tập đã đóng của `C-07` hay không.
- **Được quan sát ở lần nào:** giá trị đến từ `SN-B0` hay từ `SN-B1` của lần `O-08`.

Một quan sát muộn có thể nói về dòng cũ. Điều đó không biến nó thành dữ liệu mà nhóm đã nhìn thấy ở vòng cũ. Ngược lại, một dòng chỉ xuất hiện trong lần quan sát muộn không tự động được thêm vào phạm vi cũ, kể cả khi người nhập gắn cùng nhãn chu kỳ.

Trong bài, thời gian được biểu diễn bằng thứ tự `T0 < T1 < T2` để tránh nhầm với một lịch nghiệp vụ thật:

- `T0`: lưu hai ảnh chụp gốc và kết quả `CMP-0`.
- `T1`: lưu quan sát mới `SN-B1`, chưa đưa ra kết luận so sánh.
- `T2`: lập bản so sánh quan sát muộn `CMP-1` sau khi xác nhận đủ phạm vi và liên kết.

## 4. Phân biệt các đối tượng của vận hành y tế

Dữ liệu ví dụ có ngữ cảnh cơ sở y tế, nhưng không đưa nội dung chuyên môn vào điểm lớp học. Các mã sau thuộc những loại đối tượng riêng:

| Loại đối tượng | Mã ví dụ | Vai trò trong truy vết |
|---|---|---|
| Hồ sơ người bệnh giả lập | `PX-02` | Liên kết định danh của người trong bộ dữ liệu |
| Lịch hẹn giả lập | `AP-02` | Một lần hẹn; có thể có lịch hẹn khác cần rà trùng |
| Lượt khám giả lập | `ENC-02` | Một lượt vận hành, tách khỏi hồ sơ và lịch hẹn |
| Chỉ định dịch vụ giả lập | `ORD-02` | Đối tượng nghiệp vụ được liên kết với dòng lớp học |
| Phiên bản đối tượng kết quả giả lập | `RES-03-v1`, `RES-03-v2` | Chỉ dùng mã phiên bản để kiểm tra nguồn gốc; không có nội dung kết quả |
| Dòng bài tập | `L02` | Đơn vị ghép cặp trong bài so sánh điểm |

Không ghép hai dòng chỉ vì chúng có cùng mã hồ sơ. Một hồ sơ có thể liên quan nhiều lịch hẹn, nhiều lượt và nhiều chỉ định. Không dùng một lịch hẹn trùng làm bằng chứng tự động rằng hai dòng bài tập là một. Khóa so sánh của bài mẫu là mã dòng ổn định do bộ bài tập cấp, không phải tên người bệnh hoặc số thứ tự trên màn hình.

Nếu có hai hồ sơ giả lập được xác định là trùng, bài chỉ chấp nhận một **bản liên kết định danh mới đã có người phụ trách dữ liệu lớp học xác nhận**. Bản đó phải giữ mã trước khi liên kết và dấu vết người xác nhận. Bài so sánh không có quyền tự gộp hồ sơ, xóa lịch hẹn, sửa chỉ định hoặc sửa kết quả.

## 5. Bộ dữ liệu thực hành: tổng giống nhau vẫn có thay đổi

### 5.1. Ảnh chụp tại vòng cũ

Tất cả giá trị ở cột A0 và B0 là điểm lớp học không quy đổi. Quy ước dấu là `điểm nguồn B - điểm nguồn A`.

| Dòng gốc | Liên kết nghiệp vụ mô phỏng | A0 | B0 | Chênh lệch gốc B0 − A0 |
|---|---|---:|---:|---:|
| `L01` | `PX-01 / ENC-01 / ORD-01` | 120 | 120 | 0 |
| `L02` | `PX-02 / ENC-02 / ORD-02` | 180 | 160 | -20 |
| `L03` | `PX-03 / ENC-03 / ORD-03 / RES-03-v1` | 140 | 150 | +10 |
| `L04` | `PX-04 / ENC-04 / ORD-04` | 60 | 60 | 0 |
| **Tổng bốn dòng** | **Phạm vi C-07** | **500** | **490** | **-10** |

Kết quả `CMP-0` nói rằng trên bốn dòng và quy tắc này, B0 thấp hơn A0 mười điểm. Kết quả không nói rằng thiếu mười đơn vị tiền, có khoản phải thu hoặc có bất kỳ bên nào cần thực hiện giao dịch.

### 5.2. Ảnh chụp quan sát muộn

Ở `O-08`, người học nhận `SN-B1` gồm năm dòng. Nguồn A được giữ nguyên là `SN-A0` vì câu hỏi chỉ khảo sát thay đổi ở nguồn B. Nếu nguồn A cũng thay đổi, đó là một đầu vào mới cần mô tả riêng, không được giả vờ rằng chỉ B thay đổi.

| Dòng trong B1 | Điểm B1 | Quan hệ với vòng gốc | Ghi chú dữ liệu mô phỏng |
|---|---:|---|---|
| `L01` | 120 | Thuộc `C-07` | Không đổi giá trị hoặc liên kết |
| `L02` | 170 | Thuộc `C-07` | Quan sát mới `OBS-11`; bản `MAP-2` liên kết bí danh `PX-02B` về hồ sơ chuẩn `PX-02` |
| `L03` | 140 | Thuộc `C-07` | Quan sát mới `OBS-12`, tham chiếu `RES-03-v2` thay vì `RES-03-v1` |
| `L04` | 60 | Thuộc `C-07` | Không đổi giá trị |
| `L05` | 30 | Không thuộc tập dòng gốc | Dòng mới của bài thực hành sau, chỉ để kiểm tra loại trừ |

`MAP-2` không tạo thêm một dòng L02. Nó chỉ giúp giải thích bí danh của cùng đối tượng trong dữ liệu quan sát mới, đồng thời giữ nguyên bản ghi mã cũ. Người phụ trách dữ liệu đã xác nhận liên kết này trong tình huống giả lập trước khi người học so sánh.

Đối với L03, điểm 150 và 140 là dữ liệu của thang điểm bài tập. Chúng không phải giá trị xét nghiệm, mức độ sức khỏe hoặc đánh giá một quyết định chuyên môn. Việc đổi tham chiếu từ `RES-03-v1` sang `RES-03-v2` chỉ là dấu vết phiên bản trong mô hình dữ liệu; người học không được suy diễn nội dung của kết quả từ điểm.

### 5.3. Bảng giải thích thay đổi trên cùng phạm vi

Lọc B1 về đúng bốn dòng trong bản kê gốc trước khi tính. Giữ riêng ba đại lượng:

1. Chênh lệch gốc: `B0 - A0`.
2. Chênh lệch quan sát muộn: `B1 - A0`.
3. Thay đổi giữa hai quan sát nguồn B: `B1 - B0`.

| Dòng | A0 | B0 | B1 trong phạm vi cũ | B0 − A0 | B1 − A0 | B1 − B0 |
|---|---:|---:|---:|---:|---:|---:|
| `L01` | 120 | 120 | 120 | 0 | 0 | 0 |
| `L02` | 180 | 160 | 170 | -20 | -10 | +10 |
| `L03` | 140 | 150 | 140 | +10 | 0 | -10 |
| `L04` | 60 | 60 | 60 | 0 | 0 | 0 |
| **Tổng** | **500** | **490** | **490** | **-10** | **-10** | **0** |

Hai thay đổi `+10` và `-10` triệt tiêu khi cộng, nhưng L02 và L03 rõ ràng đã đổi. Vì vậy, câu “tổng không đổi nên dữ liệu không đổi” là sai trong bộ dữ liệu này.

Nếu cộng cả L05, tổng B1 thành 520. So 520 với A0 bằng 500 sẽ cho +20, nhưng phép so đó đã trộn hai phạm vi. Đầu ra hợp lệ phải ghi L05 vào danh sách loại trừ với lý do “không nằm trong bản kê C-07”, không im lặng bỏ dòng và cũng không gắn nó vào chênh lệch vòng cũ.

Một nhận xét đầy đủ cho `CMP-1` là:

> Trên cùng bốn dòng C-07, giữ nguyên nguồn A0 và RULE-1, tổng quan sát B1 vẫn là 490 điểm lớp học, thấp hơn A0 10 điểm. L02 tăng 10 và L03 giảm 10 so với B0. L05 gồm 30 điểm nằm ngoài phạm vi cũ. CMP-0 được giữ nguyên; CMP-1 chỉ bổ sung cách nhìn từ quan sát O-08.

## 6. Giữ lịch sử bằng các đối tượng bất biến

### 6.1. Các lớp thông tin cần tách

Một mô hình nhỏ có thể dùng sáu loại bản ghi:

| Bản ghi | Nội dung chính | Quy tắc lịch sử của bài tập |
|---|---|---|
| `ExerciseScope` | Mã vòng, danh sách dòng, đơn vị | Không sửa danh sách của phạm vi đã đóng |
| `SourceSnapshot` | Nguồn, lần quan sát, các dòng và điểm | Lưu bản mới khi có quan sát mới |
| `IdentityLinkVersion` | Mã cũ, mã chuẩn, người xác nhận, phiên bản | Giữ cả MAP-1 và MAP-2 |
| `ComparisonRuleVersion` | Khóa ghép, chiều dấu, cách phân loại dòng | Quy tắc đổi thì có mã phiên bản mới |
| `ComparisonRun` | Tham chiếu phạm vi, ảnh chụp, quy tắc, trạng thái | Không sửa kết quả đã xác nhận tại chỗ |
| `ReviewEvent` | Ai xác nhận điều gì, trên đối tượng và phiên bản nào | Thêm sự kiện mới; sự kiện sau không xóa sự kiện trước |

Đây là mô hình học tập tự định nghĩa, không phải đặc tả tích hợp với hệ thống bảo hiểm thật. Mã trong ví dụ không phải mã chuẩn bên ngoài.

### 6.2. Quan hệ nguồn gốc cần đi được hai chiều

Từ một ô L03 trong `CMP-1`, người có quyền phải lần ra được:

- Bản so sánh đang xem là `CMP-1`, có phạm vi gốc `C-07`.
- Giá trị 140 đến từ dòng L03 của `SN-B1`, lần quan sát `O-08`.
- Ghi chú quan sát là `OBS-12` và tham chiếu phiên bản đối tượng kết quả là `RES-03-v2`.
- Giá trị đem so là 140 của dòng L03 trong `SN-A0`.
- Giá trị ở bản gốc là 150 của dòng L03 trong `SN-B0`, tham chiếu `RES-03-v1`.
- Phép trừ được áp dụng theo `RULE-1`.

Chiều ngược lại cũng cần rõ: từ `OBS-12`, tìm được bản so sánh nào có dùng quan sát ấy. Nếu dữ liệu của lần quan sát được xác nhận là không dùng được trong bài tập, nhóm biết những bản nào cần lập nhánh giải thích tiếp theo mà không xóa lịch sử.

Một mã kiểm tra toàn vẹn có thể giúp phát hiện ảnh chụp bị đổi ngoài dự kiến. Mã này chỉ kiểm tra sự nhất quán của nội dung đã lưu theo cách triển khai đã chọn; nó không chứng minh dữ liệu nguồn đúng hoặc người nhập có thẩm quyền. Ngay cả khi có mã kiểm tra, bản kê, nguồn dữ liệu và sự kiện xác nhận vẫn cần được giữ.

### 6.3. Sơ đồ luồng minh họa

```mermaid
flowchart TD
    A["Phạm vi C-07 và RULE-1"] --> B["SN-A0 và SN-B0"]
    B --> C["CMP-0 được giữ nguyên"]
    D["Quan sát O-08 tạo SN-B1"] --> E["Kiểm tra quyền xem và nguồn gốc"]
    E --> F{"Khớp bản kê và đủ liên kết?"}
    F -->|Chưa đủ| G["Ghi nhận điểm chưa xác định"]
    F -->|Đủ| H["Lọc L01 đến L04, ghi riêng L05"]
    H --> I["Lập CMP-1 với A0 và B1"]
    C --> J["Hiển thị cạnh nhau"]
    I --> J
    J --> K["Người rà soát xác nhận bản so sánh"]
    K --> L["Thêm sự kiện lịch sử, không ghi đè CMP-0"]
```

Điểm dừng “chưa đủ” là một kết quả nghiệp vụ hợp lệ. Người phân tích không được thay phần thiếu bằng số 0 hoặc giả định một liên kết chỉ để có tổng.

## 7. Quy trình phân tích một lần so sánh quan sát muộn

### Bước 1: Xác nhận câu hỏi và quyền truy cập

Người yêu cầu chọn câu hỏi về quan sát muộn trên phạm vi cũ. Người vận hành lớp học kiểm tra người lập có quyền xem cả phạm vi C-07 lẫn các ảnh chụp cần dùng. Có quyền xem tổng không đồng nghĩa có quyền xem định danh giả lập hoặc chi tiết liên kết.

Đầu ra của bước này là mã yêu cầu học tập, mục đích sử dụng, người thực hiện và tập quyền được dùng. Nếu chỉ được xem số tổng, người đó không thể tự xác nhận lý do thay đổi ở L02; phần này cần người được phân quyền rà soát và trả lại nhận xét đã lược bỏ định danh.

### Bước 2: Cố định bản kê và các phiên bản

Chọn `C-07`, `SN-A0`, `SN-B0`, `SN-B1`, `RULE-1` và các bản liên kết liên quan. Kiểm tra ảnh chụp tồn tại và đọc được theo quyền được cấp. Không tự thay bằng ảnh chụp gần nhất nếu thiếu `SN-B0`.

Nếu thiếu B0, nhóm vẫn có thể xem A0 và B1 ở một yêu cầu khác, nhưng không được tuyên bố đã giải thích được thay đổi từ B0 sang B1.

### Bước 3: Ghép dòng và phân loại

Mỗi dòng trong hợp của các nguồn được phân loại tối thiểu thành:

- Cùng mã dòng, cùng phạm vi, đủ dữ liệu để so sánh.
- Thuộc phạm vi cũ nhưng thiếu quan sát ở một nguồn.
- Có nhiều ứng viên cùng mã hoặc có liên kết định danh chưa được xác nhận.
- Chỉ có ở lần quan sát mới và không thuộc bản kê cũ.
- Có dữ liệu nhưng người lập không được xem đủ chi tiết.

Chỉ nhóm đầu tiên đi ngay vào bảng tính điểm. Các nhóm còn lại xuất hiện trong bảng ngoại lệ. “Thiếu quan sát”, “không có quyền xem” và “điểm bằng 0” là ba trạng thái khác nhau.

### Bước 4: Lập bảng điểm và bảng giải thích

Bảng điểm phải hiện đủ ba phép so sánh của mục 5.3. Bảng giải thích cho mỗi dòng thay đổi cần có:

- Mã dòng ổn định và phạm vi.
- Hai mã quan sát được so sánh.
- Giá trị cũ, giá trị mới, đơn vị, chiều dấu.
- Lý do đã biết hoặc nhãn “chưa xác định”.
- Tham chiếu nguồn của lý do, không chỉ một câu ghi chú không kiểm chứng.
- Thay đổi liên kết định danh hoặc tham chiếu đối tượng, nếu có.
- Người rà soát, trạng thái và sự kiện xác nhận phiên bản.

Không gọi `OBS-11` là bằng chứng “B0 sai”. Nó cho biết lần quan sát sau đã có giá trị khác. Kết luận về chất lượng của từng nguồn là một câu hỏi khác và chưa được cấp dữ kiện trong bài.

### Bước 5: Rà soát và tạo phiên bản đầu ra

Trạng thái minh họa của một bản so sánh là `NHÁP → ĐỦ_DỮ_KIỆN → ĐÃ_RÀ_SOÁT`. Nhánh thiếu liên kết đi về `CHỜ_LÀM_RÕ` và ghi rõ phần nào chưa đủ, thay vì gắn nhãn hoàn tất.

Nếu phát hiện người lập chọn sai RULE-1 trong bản nháp, có thể sửa bản nháp theo quy ước lớp học. Nếu một bản đã được rà soát rồi mới phát hiện sai phạm vi, tạo bản mới có quan hệ `thay_thế_cách_diễn_giải` và sự kiện chỉ rõ bản cũ không còn được chọn làm cách nhìn hiện hành. Nội dung, mã và sự kiện của bản cũ vẫn giữ nguyên. Quan hệ này chỉ nói về bản so sánh học tập, không tạo ra một nghiệp vụ điều chỉnh ngoài đời.

### Bước 6: Bàn giao cách đọc, không chỉ bàn giao tổng

Màn hình hoặc trang kết quả cần đặt các nhãn sau gần nhau:

- Vòng gốc `C-07`, lần quan sát mới `O-08`.
- Tên hai ảnh chụp đang so sánh và mã quy tắc.
- Tổng trong phạm vi, số dòng thay đổi, số dòng loại trừ và số dòng chưa xác định.
- Liên kết tới bản gốc `CMP-0`, nếu người xem có quyền.
- Cảnh báo rằng đơn vị là điểm lớp học không quy đổi.

Trong ca mẫu, các số cần đọc cùng nhau là: bốn dòng trong phạm vi, hai dòng thay đổi điểm, một dòng loại trừ, không có dòng chưa xác định. Tổng B vẫn 490 không được che khuất hai thay đổi ở cấp dòng.

## 8. Phân quyền và nhật ký truy cập

Các vai trò dưới đây chỉ được định nghĩa cho môi trường học tập này, không quy định thẩm quyền thực tế của cơ sở y tế hoặc tổ chức bảo hiểm.

| Vai trò lớp học | Được làm | Không được làm |
|---|---|---|
| Người xem tổng hợp | Xem số điểm và số dòng đã được cho phép | Mở chi tiết định danh hoặc lý do bị hạn chế |
| Người lập bản so sánh | Đọc ảnh chụp được cấp quyền, tạo bản nháp | Sửa ảnh chụp gốc, tự gộp hồ sơ, tự xác nhận liên kết |
| Người phụ trách liên kết dữ liệu | Rà và xác nhận một phiên bản MAP trong dữ liệu giả lập | Tự đổi điểm trong ảnh chụp hoặc thay kết quả so sánh cũ |
| Người rà soát bản so sánh | Kiểm tra phạm vi, nguồn và giải thích, ghi sự kiện rà soát | Dùng quyền rà soát để mở dữ liệu ngoài phạm vi được cấp |
| Người quản lý quyền | Cấp hoặc thu hồi quyền cho phạm vi được duyệt | Xem nội dung chi tiết chỉ vì có quyền quản lý cấu hình |

Quyền được kiểm tra khi mở dữ liệu, không chỉ lúc tạo bản so sánh. Một người từng có quyền tạo CMP-1 nhưng sau đó bị thu hồi quyền chi tiết không được tiếp tục mở ảnh chụp qua đường liên kết lịch sử. Nhật ký vẫn giữ sự kiện họ đã tạo bản; lịch sử tồn tại không đồng nghĩa quyền truy cập cũ được giữ mãi.

Nhật ký truy cập nên ghi người dùng lớp học, hành động, đối tượng và phiên bản, phạm vi, thời điểm thứ tự, kết quả cho phép hoặc từ chối. Không sao chép toàn bộ nội dung chi tiết vào nhật ký nếu chỉ cần mã đối tượng để truy vết. Bản chia sẻ cho nhóm khác phải được kiểm tra quyền xem và lược bỏ các chi tiết không cần thiết; một đường dẫn lịch sử không được dùng để vượt quyền.

## 9. Nhánh ngoại lệ cần thể hiện trong yêu cầu

### 9.1. Không còn đọc được ảnh chụp gốc

Kết luận đúng là “chưa đủ dữ liệu để tái hiện CMP-0 từ nguồn”. Nếu vẫn có kết quả tổng đã lưu, phải phân biệt xem được kết quả với tái hiện được phép tính. Không lấy B1 đóng vai B0.

### 9.2. Mã dòng xuất hiện hai lần trong một ảnh chụp

Dừng ghép dòng đó và ghi rõ hai bản ghi ứng viên. Không cộng cả hai chỉ vì cùng nhãn vòng, cũng không giữ bản cuối theo thứ tự hiển thị. Chỉ khi người phụ trách dữ liệu giải thích được quan hệ và cung cấp phiên bản quan sát hợp lệ mới tiếp tục.

### 9.3. Bí danh hồ sơ chưa được xác nhận

Nếu L02 ở nguồn mới dùng `PX-02B` nhưng chưa có MAP-2 được xác nhận, không tự kết luận đó là PX-02. Có thể ghi nhận hai giá trị có cùng mã dòng nhưng liên kết nghiệp vụ đang chờ làm rõ. Bản tổng hợp cần công khai số dòng chưa xác định, không đưa chúng vào một tổng đã được khẳng định là đầy đủ.

### 9.4. Có lịch hẹn giả lập trùng

Hai lịch `AP-02A` và `AP-02B` cùng liên quan một hồ sơ chưa đủ để loại một dòng bài tập. Người lập chỉ gắn ngoại lệ “cần rà quan hệ lịch hẹn và lượt”, giữ các mã nguồn rồi chờ kết luận từ vai trò được giao. Trạng thái lịch hẹn và khóa dòng so sánh là hai lớp khác nhau.

### 9.5. Tham chiếu kết quả có phiên bản mới

Giữ cả mã kết quả cũ và mới trong nguồn tương ứng. Bảng so sánh không ghi đè RES-03-v1 bằng RES-03-v2 ở ảnh chụp cũ. Ghi chú chỉ nêu phiên bản tham chiếu đã đổi; không cần và không được diễn giải nội dung chuyên môn để giải bài này.

### 9.6. Quy tắc ghép hoặc đơn vị thay đổi

Nếu một tập dùng thang điểm khác hoặc quy tắc khác, không tính chênh lệch rồi gọi nó là thay đổi quan sát. Tách thành nhánh riêng và ghi “không so sánh trực tiếp theo RULE-1”. Không tự đặt hệ số quy đổi giữa điểm và bất kỳ đại lượng thực nào.

### 9.7. Người xem thiếu quyền ở một dòng

Hiển thị trạng thái hạn chế quyền và số dòng bị hạn chế theo thiết kế đã chọn, không hiển thị điểm 0 hoặc suy đoán lý do. Không tiết lộ mã hồ sơ qua tên tệp, mô tả lỗi hay liên kết bị ẩn trên màn hình nhưng vẫn tải về máy người xem.

## 10. Sản phẩm mẫu: bản so sánh quan sát muộn có lịch sử

### 10.1. Bối cảnh và đường đi đầu-cuối

Nhóm lớp học cần bàn giao câu trả lời “cùng bốn dòng C-07, quan sát O-08 khác điều đã thấy trước đây ở đâu?”. Đầu vào là toàn bộ dữ liệu mục 5, bản kê mục 3, RULE-1 và MAP-2 đã được xác nhận. Tài khoản giả lập `LAP-01` được xem các nguồn này và tạo bản nháp; `SOAT-01` được rà soát trong cùng phạm vi. Hai tài khoản không có quyền sửa ảnh chụp nguồn.

- **T0:** giữ CMP-0 với SN-A0, SN-B0, MAP-1 và RULE-1. Đây là mốc lịch sử đã ghi nhận.
- **T1:** ghi SN-B1 thành đối tượng riêng, gồm OBS-11 và OBS-12; người phụ trách liên kết xác nhận MAP-2. Không thay B0 hoặc MAP-1.
- **T2:** LAP-01 chọn bản kê C-07, kiểm tra quyền và tính đủ dữ kiện, loại riêng L05 rồi tạo CMP-1 theo bảng mục 5.3. SOAT-01 lần ngược hai dòng đổi điểm, kiểm tra quyền và ghi sự kiện rà soát.
- **Bàn giao:** người xem được cấp quyền nhận bộ đầu ra dưới đây và có thể mở CMP-0 cạnh CMP-1. Một người chỉ được xem tổng nhận bản tổng hợp đã lược bỏ liên kết định danh; liên kết tới chi tiết vẫn được kiểm tra quyền khi mở.

### 10.2. Bộ đầu ra hoàn chỉnh của ca mẫu

Bộ đầu ra gồm bảng điểm mục 5.3 cùng bản mô tả sau. Đây là quy ước dữ liệu của lớp học, không phải mẫu hồ sơ, biểu mẫu hay thông điệp giao dịch thực tế.

| Thành phần | Giá trị hoàn tất ở T2 |
|---|---|
| Định danh bản so sánh | `CMP-1`, loại “quan sát muộn trên phạm vi cũ”, vòng gốc `C-07`, lần quan sát `O-08` |
| Nguồn và quy tắc cố định | `SN-A0`, `SN-B0`, `SN-B1`, `RULE-1`; giữ liên kết lịch sử `MAP-1`, dùng liên kết mới đã xác nhận `MAP-2` đúng nguồn |
| Phạm vi và đơn vị | `L01, L02, L03, L04`; điểm lớp học không quy đổi |
| Tổng trong phạm vi | A0 = 500; B0 = 490; B1 = 490 |
| Ba đại lượng tách biệt | B0−A0 = -10; B1−A0 = -10; B1−B0 = 0 |
| Chỉ báo cấp dòng | 4 dòng trong phạm vi, 2 dòng đổi điểm, 1 dòng ngoài phạm vi, 0 dòng chưa xác định |
| Giải thích L02 | B0 = 160 → B1 = 170, thay đổi +10; nguồn mới `OBS-11` thuộc `SN-B1`; bí danh `PX-02B` có liên kết về `PX-02` qua MAP-2 đã xác nhận |
| Giải thích L03 | B0 = 150 → B1 = 140, thay đổi -10; nguồn mới `OBS-12` thuộc `SN-B1`; nguồn cũ tham chiếu `RES-03-v1`, nguồn mới tham chiếu `RES-03-v2` |
| Danh sách loại trừ | `L05`, 30 điểm, lý do “không thuộc bản kê C-07”; không tham gia ba tổng và ba đại lượng bên trên |
| Quan hệ với lịch sử | `CMP-1` tham chiếu `CMP-0` để đối chiếu, không sửa hoặc thay thế nội dung CMP-0 |
| Sự kiện rà soát minh họa | `EV-REV-1`: SOAT-01 rà soát CMP-1 ở T2, ghi các mã nguồn đã dùng và kết quả `ĐÃ_RÀ_SOÁT`; giữ sự kiện lập bản của LAP-01 riêng |

Hai dòng giải thích chỉ xác nhận **giá trị quan sát và tham chiếu đã đổi**. Chúng không khẳng định MAP-2 gây ra mức tăng điểm, phiên bản kết quả gây ra mức giảm điểm, hoặc nguồn nào sai: dữ kiện bài tập không cung cấp những quan hệ nhân quả đó.

### 10.3. Lý do thiết kế và nhánh chưa đủ dữ kiện

1. **Đóng danh sách dòng thay vì lọc nhãn động:** L05 có thể xuất hiện về sau nhưng không được làm tổng lịch sử dịch chuyển. Danh sách loại trừ giúp người nhận thấy dòng mới đã được kiểm tra.
2. **Tách ba đại lượng và đếm dòng đổi điểm:** tổng thay đổi bằng 0 vẫn đi kèm L02 +10 và L03 -10. Cách hiển thị này không để hai thay đổi triệt tiêu che khuất nhau.
3. **Tham chiếu đúng phiên bản thay vì “bản mới nhất”:** mỗi ô điểm gắn với ảnh chụp và phiên bản liên kết/kết quả tương ứng, nên mở CMP-0 vẫn thấy cách nhìn ở T0.
4. **Tách sự kiện rà soát khỏi quyền xem:** EV-REV-1 chứng minh có bước rà soát trong lớp học; nó không cấp thêm quyền, cũng không cho phép người từng có quyền mở mọi dữ liệu về sau.

**Nhánh ngoại lệ độc lập:** nếu MAP-2 chưa được xác nhận ở T2, LAP-01 ghi L02 là “chờ xác nhận liên kết”, đặt bản so sánh ở `CHỜ_LÀM_RÕ` và giữ CMP-0 nguyên vẹn. Không tự gộp PX-02B, không kết luận bộ đầu ra có 0 dòng chưa xác định, không trình bày tổng bốn dòng như đã hoàn tất. Khi người phụ trách bổ sung sự kiện xác nhận, nhóm ghi nhận lần rà soát tiếp theo và kiểm tra lại nguồn trước khi chuyển trạng thái; lịch sử chờ trước đó vẫn còn.

### 10.4. Tiêu chí chấp nhận cho ca mẫu

Các tiêu chí sau kiểm tra đúng mục đích so sánh ảnh chụp, không phải tính hợp lệ của một quyết toán bảo hiểm thật:

1. Mở CMP-0 vẫn thấy đúng A0 = 500, B0 = 490, chênh lệch = -10 trên L01 đến L04, kể cả sau khi B1 đã được thêm.
2. CMP-1 chỉ dùng L01 đến L04; L05 được ghi riêng là ngoài phạm vi với 30 điểm, không tính vào tổng cũ.
3. CMP-1 hiển thị B1 trong phạm vi bằng 490 và chênh lệch với A0 bằng -10.
4. Bảng giải thích có L02 tăng 10 và L03 giảm 10; số dòng thay đổi bằng 2 dù tổng thay đổi bằng 0.
5. Từ L02 tìm được OBS-11, MAP-2 và sự kiện xác nhận liên kết, đồng thời còn đọc được cách định danh ở MAP-1 theo quyền.
6. Từ L03 tìm được RES-03-v1 trong B0 và RES-03-v2 trong B1 mà không sửa ảnh chụp cũ hoặc mở nội dung kết quả chuyên môn.
7. Nếu bỏ quyền chi tiết của người dùng thử, yêu cầu mở lại ảnh chụp bị từ chối; nhật ký tạo CMP-1 vẫn còn.
8. Chạy lại cùng bộ ảnh chụp, bản kê và RULE-1 cho cùng bảng điểm; nếu khác phải có lỗi cần làm rõ, không tự đổi bản đã rà soát.
9. Một dòng thiếu quan sát không bị thay bằng 0; bản so sánh thể hiện rõ phần chưa xác định.
10. Nhãn điểm lớp học không quy đổi đi cùng mọi tổng được chia sẻ, không phát sinh suy luận về tiền, quyền lợi hoặc trách nhiệm thực tế.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân hoặc hệ quả trong bài tập | Cách sửa cụ thể |
|---|---|---|
| Chỉ lưu tổng mới nhất | Không biết vì sao L02 và L03 đã đổi | Lưu ảnh chụp, bản kê và giải thích từng dòng |
| Cập nhật B0 bằng B1 | Lịch sử T0 trở thành dữ liệu chưa từng tồn tại ở T0 | Lưu B1 riêng và lập CMP-1 |
| Cộng thêm L05 vào vòng cũ | So hai phạm vi khác nhau | Lọc theo bản kê và lập danh sách loại trừ |
| Dùng cùng một cột cho chênh lệch và thay đổi | Nhầm -10 so với A0 với thay đổi 0 so với B0 | Tách B0−A0, B1−A0 và B1−B0 |
| Thấy tổng không đổi thì đóng yêu cầu | Bỏ mất hai thay đổi cấp dòng | Kiểm tra số dòng và bảng giải thích |
| Tự gộp PX-02B vào PX-02 | Biến suy đoán thành liên kết được dùng trong so sánh | Chờ MAP-2 được xác nhận và giữ dấu vết |
| Gọi quan sát mới là bằng chứng cũ sai | Kết luận vượt quá dữ kiện | Chỉ nêu điều đã quan sát và phần chưa biết |
| Cho mọi người xem mọi phiên bản | Lịch sử trở thành lối vượt quyền | Kiểm tra quyền trên từng đối tượng khi truy cập |

## Bài thực hành

Bài 1–3 giữ nguyên bộ dữ liệu mục 5, trừ phần thay đổi được nêu ở từng bài; bài 4 có bộ dữ liệu riêng. Các bài độc lập, không cộng dồn dữ kiện giữa chúng.

### Bài 1: Tổng đã khớp có đủ chưa?

Trong một nhánh quan sát riêng, B1 của L04 là 70 thay vì 60; L01, L02, L03 vẫn là 120, 170, 140. L05 vẫn nằm ngoài phạm vi. Tính tổng B1 trên phạm vi cũ, chênh lệch với A0, thay đổi so với B0 và số dòng đổi điểm. Giải thích vì sao tổng khớp không có nghĩa mọi dòng đều khớp.

### Bài 2: Thiếu quan sát

Trong một nhánh khác, SN-B1 không có L03. Một người đề nghị đặt B1 của L03 bằng 0 cho đủ bốn dòng. Hãy nêu lỗi của đề nghị này, trạng thái phù hợp của bản so sánh và điều có thể nói về ba dòng còn đọc được.

### Bài 3: Giữ lại lịch sử và quyền

Sau khi CMP-1 được rà soát, người lập bị thu hồi quyền xem liên kết định danh. Một người khác yêu cầu xóa MAP-1 để tránh nhầm với MAP-2. Hãy mô tả cách vừa giữ được truy vết lịch sử, vừa không cho người lập cũ mở lại dữ liệu đã bị hạn chế. Không đề xuất sao chép thông tin bị hạn chế sang ghi chú tự do.

### Bài 4: Thiết kế đầu ra khi thiếu phiên bản quy tắc

Một bộ bài tập độc lập dùng vòng `C-09`, phạm vi đóng `X01, X02`, đơn vị điểm lớp học không quy đổi. Ảnh chụp `SN-X0` có hai giá trị 20, 30; `SN-Y0` có 20, 30; bản gốc `CMP-09-0` dùng `RULE-X` ghép theo mã dòng và tính Y trừ X. Quan sát muộn `SN-Y1` có 20, 35, nhưng chưa ghi mã phiên bản quy tắc. Không có dòng trùng hoặc thiếu giá trị. Người lập được xem các nguồn, người xem tổng không được xem liên kết định danh giả lập.

Hãy thiết kế: (a) bảng bàn giao tối thiểu 6 trường, thể hiện điều đã biết và phần còn chờ; (b) ba tiêu chí Given–When–Then cho ba tình huống: thiếu mã quy tắc, sau đó xác nhận đúng RULE-X, và người lập bị thu hồi quyền chi tiết rồi mở lại nguồn. Nếu được xác nhận đúng RULE-X, tính các tổng, ba đại lượng so sánh và số dòng đổi điểm. Không tự đoán mã quy tắc từ các con số giống nhau, không sửa CMP-09-0.

## Đáp án gợi ý bài thực hành

<details>
<summary>Gợi ý bài 1</summary>

Tổng B1 trong phạm vi cũ là `120 + 170 + 140 + 70 = 500` điểm. Chênh lệch B1−A0 bằng 0; thay đổi tổng B1−B0 bằng `500−490 = +10` điểm. Có ba dòng đổi điểm so với B0: L02 +10, L03 -10, L04 +10. Dù tổng bằng A0, L02 vẫn thấp hơn A0 10 điểm và L04 cao hơn A0 10 điểm; hai chênh lệch triệt tiêu ở tổng. L05 vẫn bị loại trừ, không có vai trò trong phép tính này.

</details>

<details>
<summary>Gợi ý bài 2</summary>

Thiếu quan sát không có nghĩa giá trị bằng 0. Bản so sánh chưa đủ dữ kiện cho toàn bộ phạm vi C-07 và cần thể hiện L03 là chưa xác định. Trên ba dòng đủ dữ liệu L01, L02, L04, tổng A0 là 360, B0 là 340 và B1 là 350; chênh lệch quan sát muộn của riêng ba dòng là -10, thay đổi so với B0 của riêng ba dòng là +10. Phải gắn nhãn rõ phạm vi ba dòng, không trình bày các số ấy như tổng đầy đủ của C-07.

</details>

<details>
<summary>Gợi ý bài 3</summary>

Giữ MAP-1 vì CMP-0 cần nó để giải thích định danh đã dùng ở vòng cũ. MAP-2 là phiên bản liên kết mới với sự kiện xác nhận riêng, không xóa bằng chứng về MAP-1. Quyền truy cập được kiểm tra theo người xem và đối tượng ở thời điểm mở; người lập cũ bị từ chối khi mở liên kết định danh dù từng tạo CMP-1. Nhật ký vẫn ghi họ đã lập bản nào. Bản xem tổng hợp chỉ chứa thông tin được cấp quyền, không nhét mã hoặc nội dung bị hạn chế vào ghi chú để né kiểm soát.

</details>

<details>
<summary>Gợi ý bài 4</summary>

Bảng bàn giao có thể gồm tám trường: mã bản nháp mới; phạm vi C-09 với X01, X02; bộ nguồn SN-X0/SN-Y0/SN-Y1; đơn vị; quy tắc gốc RULE-X; quy tắc quan sát muộn “chưa xác nhận”; trạng thái CHỜ_LÀM_RÕ; liên kết CMP-09-0 được giữ nguyên. Người xem tổng chỉ nhận các trường được cấp quyền, không kèm mã định danh hoặc đường dẫn chi tiết làm lộ dữ liệu. Giữ riêng các số quan sát, nhưng chưa công bố chúng là kết quả so sánh tương thích khi thiếu mã quy tắc.

Ba tiêu chí phù hợp:

1. **Given** SN-Y1 chưa có mã quy tắc; **When** người lập yêu cầu hoàn tất bản so sánh; **Then** bản nháp ở CHỜ_LÀM_RÕ với lý do thiếu quy tắc và không đổi CMP-09-0, vì chưa biết hai lần quan sát có cùng cách nhóm dòng hay không.
2. **Given** người phụ trách đã xác nhận SN-Y1 dùng RULE-X và giữ sự kiện xác nhận; **When** người có quyền lập lại bảng; **Then** tổng X0 = 50, Y0 = 50, Y1 = 55; Y0−X0 = 0, Y1−X0 = +5, Y1−Y0 = +5; có một dòng đổi điểm là X02. Bản mới được đưa tới bước rà soát, không tự coi phép tính đúng là đã có sự kiện rà soát.
3. **Given** quyền chi tiết của người lập đã bị thu hồi; **When** họ mở lại SN-Y1 qua liên kết lịch sử; **Then** từ chối chi tiết và ghi kết quả truy cập theo quyền hiện tại, vẫn giữ sự kiện lập bản trước đây. Việc từng tạo bản nháp không phải quyền xem vĩnh viễn.

</details>

## Câu hỏi tự kiểm tra

1. Tái hiện vòng cũ và so sánh quan sát muộn trên phạm vi cũ dùng những cặp ảnh chụp nào khác nhau?
2. Vì sao bản kê dòng gốc quyết định phạm vi tổng, thay vì truy vấn mọi dòng hiện mang nhãn C-07?
3. Từ một ô điểm L03 của CMP-1, cần lần tới những nguồn và phiên bản nào để giải thích được cách hình thành ô đó?
4. Bí danh chưa được xác nhận có thể dùng ngay để ghép hai đối tượng không? Vì sao?
5. Tổng B1−B0 bằng 0 trong ca mẫu có cho biết số dòng đổi điểm hoặc đổi tham chiếu bằng 0 không?
6. Thiếu quan sát, không đủ quyền đọc và điểm bằng 0 khác nhau thế nào trong đầu ra?
7. Người từng có quyền xem có còn bị kiểm tra quyền khi mở lịch sử không? Việc giữ sự kiện cũ nói lên điều gì?
8. Vì sao nhãn điểm lớp học không quy đổi phải đi cùng đầu ra và không được dùng các điểm ấy để kết luận quyền lợi hoặc trách nhiệm thực tế?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–8</summary>

1. Tái hiện vòng cũ dùng SN-A0 với SN-B0; quan sát muộn dùng SN-A0 với phần SN-B1 thuộc bản kê cũ. CMP-0 vẫn là bản gốc vì SN-B1 chưa tồn tại ở T0.
2. Bản kê cố định L01–L04 nên tái hiện đúng phạm vi lịch sử; truy vấn nhãn hiện tại có thể kéo thêm L05 và tạo tổng của tập khác. Nhãn vòng không thay thế danh sách đã đóng.
3. Cần bản kê C-07, RULE-1, ô L03 của SN-A0 và SN-B1, OBS-12 cùng RES-03-v2; để giải thích thay đổi còn cần L03 của SN-B0 và RES-03-v1. Những tham chiếu này phân biệt nguồn của ô mới với dữ liệu đã thấy ở vòng cũ mà không cần đọc nội dung chuyên môn.
4. Không. Cùng hoặc gần giống bí danh chưa chứng minh cùng đối tượng; cần phiên bản liên kết đã được người phụ trách xác nhận, nếu chưa có phải thể hiện chờ làm rõ thay vì tự gộp.
5. Không. L02 tăng 10, L03 giảm 10 nên hai dòng đổi điểm dù tổng thay đổi bằng 0; L02 có phiên bản liên kết mới và L03 có tham chiếu kết quả mới. Đổi điểm và đổi tham chiếu là các chỉ báo cần ghi riêng, không suy ra chỉ từ một tổng.
6. Thiếu quan sát là chưa có dữ kiện; hạn chế quyền là người xem không được đọc dữ kiện; 0 là giá trị quan sát đã có và đọc được trong phạm vi cho phép. Đổi hai trạng thái đầu thành 0 tạo ra một phép tính khẳng định điều chưa biết hoặc chưa được xem.
7. Có, quyền được kiểm tra lúc mở đối tượng/phiên bản. Sự kiện cũ ghi nhận ai đã làm gì trước đây, không khôi phục quyền đã thu hồi; vì vậy giữ lịch sử và từ chối truy cập hiện tại có thể cùng đúng.
8. Điểm chỉ thuộc mô hình học tập, không có quy tắc quy đổi sang tiền, quyền lợi, nghĩa vụ hoặc giá trị chuyên môn. Nhãn đi cùng bản chia sẻ giúp người nhận không đọc nhầm các tổng mô phỏng thành kết luận áp dụng ngoài đời.

</details>

## Checklist trước khi xuất bản

- [ ] Bản kê chỉ rõ vòng gốc, danh sách dòng đóng và đơn vị điểm lớp học không quy đổi.
- [ ] Tách câu hỏi tái hiện vòng cũ khỏi câu hỏi quan sát muộn; ghi đúng cặp ảnh chụp cho mỗi câu.
- [ ] Giữ nguyên SN-A0, SN-B0, CMP-0 và các phiên bản liên kết/kết quả cũ sau khi thêm nguồn mới.
- [ ] Mỗi ô thay đổi truy được tới đúng ảnh chụp, mã dòng, quan sát và phiên bản quy tắc.
- [ ] Bảng có ba cột B0−A0, B1−A0, B1−B0 với chiều dấu nhất quán và phép cộng kiểm tra được.
- [ ] Ca gốc hiện A0 = 500, B0 = 490, B1 trong phạm vi = 490; hai dòng đổi điểm dù tổng thay đổi = 0.
- [ ] L05 với 30 điểm được ghi riêng ngoài phạm vi; không bị cộng vào C-07 hoặc âm thầm biến mất.
- [ ] Dòng thiếu dữ kiện, trùng mã, liên kết chưa xác nhận và hạn chế quyền có nhãn riêng, không bị điền 0.
- [ ] Chuyển trạng thái rà soát có sự kiện đúng bản so sánh; bản còn thiếu dữ kiện không mang nhãn hoàn tất.
- [ ] Thử thu hồi quyền rồi mở lại liên kết lịch sử: chi tiết bị từ chối, sự kiện cũ vẫn còn và ghi chú không làm lộ dữ liệu.
- [ ] Các nhánh bài thực hành được giữ độc lập; câu trả lời nêu rõ phạm vi tổng và không trộn dữ kiện giữa nhánh.
- [ ] Bản bàn giao có nhãn mô phỏng, không chứa nội dung kết quả chuyên môn hoặc suy luận thành giao dịch, quyền lợi, nghĩa vụ thực tế.

## Ghi nhớ

Giữ lịch sử thay đổi có nghĩa là giữ được câu trả lời cho cả hai câu: **“Ở vòng cũ đã thấy gì?”** và **“Với cùng phạm vi ấy, quan sát sau cho thấy điều gì khác?”**. Một bản so sánh hữu ích làm rõ mối quan hệ giữa hai câu trả lời, thay vì lấy câu trả lời sau ghi đè câu trả lời trước.

## Tài liệu tham khảo

Các nguồn chính thức sau được dùng để tra cứu **nguồn gốc, phiên bản và sự kiện truy cập của dữ liệu y tế** phục vụ bài so sánh ảnh chụp. Bộ C-07, điểm lớp học và các trạng thái trong bài do lớp học tự định nghĩa, không phải quy trình quyết toán bảo hiểm do các nguồn này quy định. Các lựa chọn thiết kế trong bài là vận dụng cho tình huống mô phỏng, không phải hướng dẫn tích hợp hay nghiệp vụ tài chính thực tế.

1. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html). Tra cứu cách mô tả nguồn gốc một phiên bản tài nguyên, hoạt động và tác nhân liên quan; đối chiếu việc giữ tham chiếu OBS, MAP và nguồn đã tạo bản so sánh.
2. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html). Tra cứu cấu trúc sự kiện phục vụ nhật ký an ninh, tác nhân, đối tượng và kết quả; phân biệt lịch sử truy cập với nguồn gốc tạo dữ liệu.
3. [HL7 FHIR R4 — RESTful API](https://hl7.org/fhir/R4/http.html). Tra cứu các mục Resource Metadata and Versioning, vread và history để phân biệt trạng thái hiện tại với phiên bản cụ thể; khả năng đọc lịch sử phụ thuộc các tương tác mà hệ thống hỗ trợ.
