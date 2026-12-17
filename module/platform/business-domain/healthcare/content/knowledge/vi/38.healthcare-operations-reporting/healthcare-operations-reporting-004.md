# Thời gian chờ từng điểm bàn giao của hành trình người bệnh

> **Trọng tâm bài học:** Đọc một số tổng hợp bàn giao phải xác định đúng phiếu được đếm, cặp dấu đếm và mẫu số trước khi so sánh. **Nguyên tắc cốt lõi:** Chênh lệch khép kín, chênh lệch đang mở và phiếu sai mốc phải được trình bày riêng; không biến một tập phiếu độc lập thành hành trình của một người.

> **Phạm vi bài học:** Tên bài đặt trong chương Báo cáo vận hành của miền nghiệp vụ y tế. Toàn bộ phần thực hành bên dưới chỉ là phép tính trên **phiếu bàn giao giấy tờ hư cấu, đã niêm phong**, dùng dấu đếm giả lập `tick`. Không có dữ liệu người bệnh, không đo thời gian chờ thực tế, không mô tả thời điểm chăm sóc và không đặt thời hạn phục vụ. Không được đổi tick thành phút, giờ, chỉ tiêu SLA hay khuyến nghị tổ chức hoạt động.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Chỉ ra đúng đối tượng, hai đầu mốc và đơn vị của một chỉ số bàn giao.
2. Tách phiếu khép kín, phiếu chưa khép kín và phiếu có mốc không hợp lệ.
3. Tính số phiếu hợp lệ, trung bình và trung vị từ bảng số liệu đã cho.
4. Giải thích vì sao không lấy trung bình của các trung bình một cách máy móc.
5. Viết nhận xét giữ nguyên giới hạn của mẫu giả lập, không suy ra trải nghiệm hay chất lượng chăm sóc.

## 1. Đọc đúng tên chỉ số trước khi đọc con số

Một báo cáo có tên “thời gian chờ từng điểm bàn giao” dễ bị hiểu là đã phản ánh trải nghiệm đầy đủ của một người. Bài này không đưa ra kết luận đó. Đối tượng được quan sát chỉ là **một lần bàn giao một phong bì giấy tờ giả lập** giữa hai ký hiệu trên bàn học.

Ba điểm A, B, C và điểm D không đại diện cho khoa, phòng, bộ phận tiếp nhận, hoạt động khám hay bất kỳ công đoạn chăm sóc nào. Chúng chỉ là các ô được vẽ trên giấy. Phong bì không chứa hồ sơ thật; người học không mở phong bì. Những con số ghi ngoài phong bì được soạn sẵn để luyện cách đọc báo cáo.

Trong giới hạn này, “chờ” được định nghĩa hẹp là:

**Độ chênh giữa dấu đếm sẵn sàng bàn giao và dấu đếm xác nhận nhận của cùng một phiếu bàn giao.**

Đây là quy ước của bộ đề, không phải định nghĩa chuẩn cho thời gian chờ trong một cơ sở y tế. Một chênh lệch tick không chứng minh rằng có người phải chờ, một dịch vụ bị chậm, hay một bên làm việc kém hiệu quả.

## 2. Phân biệt đối tượng trước khi ghép mốc

Trong kiến thức miền y tế, hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả là những đối tượng khác nhau. Chúng không tự động trở thành cùng một đối tượng chỉ vì xuất hiện trên một tập giấy tờ. Ở đây chỉ giữ lại sự phân biệt khái niệm, không đưa nội dung của bất kỳ đối tượng nào vào ví dụ.

| Nhãn khái niệm trên bìa bài tập | Ý nghĩa phân biệt cần nhớ | Điều không được suy ra từ nhãn |
|---|---|---|
| Hồ sơ | Nhãn cho loại đối tượng hồ sơ trong miền kiến thức | Không có danh tính hoặc thông tin sức khỏe trong bộ đề |
| Lịch hẹn | Nhãn loại đối tượng lịch hẹn | Không phải lượt khám đã xảy ra |
| Lượt khám | Nhãn loại đối tượng lượt khám | Không tự đồng nhất với lịch hẹn hay một chỉ định |
| Chỉ định | Nhãn loại đối tượng chỉ định | Không phải kết quả và không chứa hướng dẫn chuyên môn |
| Kết quả | Nhãn loại đối tượng kết quả | Không chứng minh phiên bản nào thay thế phiên bản nào nếu thiếu dấu phiên bản |
| Phiếu bàn giao | Đơn vị đếm riêng của bài thực hành này | Không đại diện cho một người hay toàn bộ hành trình của người đó |

Các tên trên giúp tránh ghép nhầm loại đối tượng khi đọc một báo cáo. Trong phần tính số, chỉ dùng mã phiếu E01, E02…; không dùng mã người bệnh, lịch thực tế, nội dung chỉ định hoặc nội dung kết quả.

Một phiếu chỉ mang đúng một cặp “điểm đi → điểm đến” và một lần bàn giao. Hai phiếu cùng có điểm đi A chưa chắc liên quan với nhau. Vì thế, không nối chúng thành hành trình, không cộng các chênh lệch của chúng thành tổng thời gian chờ của một người.

## 3. Hợp đồng đo lường của bộ đề

### 3.1. Đơn vị và hai đầu mốc

Bộ đề dùng một trục số giả lập duy nhất. `tick` là đơn vị đếm không có quy đổi sang thời gian thực.

| Ký hiệu | Nội dung trên phiếu hư cấu | Cách dùng trong bài |
|---|---|---|
| `g` | Dấu đếm phong bì được ghi là sẵn sàng bàn giao | Đầu mốc thứ nhất |
| `r` | Dấu đếm phong bì được ghi là đã nhận | Đầu mốc thứ hai, có thể để trống |
| `c` | Dấu chốt của bảng đề | Giới hạn những dấu đếm được đưa vào bản tổng hợp |
| `w` | Chênh lệch khép kín | Chỉ tính khi đủ hai mốc hợp lệ |
| `a` | Chênh lệch đang mở tại dấu chốt | Chỉ tính riêng khi chưa có `r` |

Với một phiếu hợp lệ đã khép kín:

`w = r − g`, với `g ≤ r ≤ c`.

Với một phiếu đã có `g` nhưng chưa có `r` tại dấu chốt:

`a = c − g`, với `g ≤ c`.

`a` không phải giá trị `w` đã hoàn tất. Nó chỉ nói rằng hai dấu đếm đã cách nhau ít nhất từng ấy tick trong bảng đang quan sát. Không dùng `c` để điền giả vào ô `r`.

### 3.2. Khép kín, đang mở và không hợp lệ

- **Khép kín hợp lệ:** Có `g`, có `r`, đúng cùng một phiếu và cùng cặp điểm, thỏa mãn quan hệ mốc của bộ đề.
- **Đang mở:** Có `g` hợp lệ, chưa có `r`. Không được coi đây là chênh lệch bằng không.
- **Không hợp lệ:** Mốc nhận nhỏ hơn mốc sẵn sàng, thiếu đầu mốc bắt buộc, ghép khác phiếu hoặc không xác định được cặp đúng. Không tạo một số chênh lệch “có vẻ hợp lý” để lấp vào.
- **Ngoài dấu chốt:** Dấu nhận lớn hơn `c` không thuộc bản tổng hợp khép kín tại `c`. Việc nhìn thấy nó trong một bản giấy khác không làm thay đổi bản chốt đã được đặt tên rõ ràng.

Trên phiếu hư cấu, `g = r` có thể tạo `w = 0`. Số không này hợp lệ theo quy ước của bộ đề. Nó không chứng minh ngoài đời không có chờ đợi hay rằng có thể bỏ qua một bước nào đó.

### 3.3. Tên hiển thị phải nói rõ mẫu được tính

Tên ngắn “trung bình chờ” làm mất quá nhiều thông tin. Trong bài thực hành, cách gọi đủ nghĩa là:

**Chênh lệch tick trung bình của phiếu bàn giao khép kín hợp lệ, theo cặp điểm, tại dấu chốt c.**

Bên cạnh số trung bình cần đặt số phiếu đang mở và số phiếu không hợp lệ. Nếu chỉ thấy con số trung bình, người đọc không biết những phiếu chưa có kết thúc đã bị loại khỏi phép chia.

### 3.4. Sơ đồ đọc bảng đề trên giấy

Sơ đồ chỉ mô tả cách phân loại **dấu ghi ngoài bìa** khi giải bài toán; không biểu diễn luồng tiếp nhận hay bàn giao trong hoạt động thật. Bộ đề đang xét có `g ≤ c`; nếu thiếu `g` hoặc `g > c` thì dòng đó không có căn cứ để tính trong bản chốt này.

```mermaid
flowchart TD
    A["Bảng đề có mã bản chốt và c"] --> B["Đối chiếu mã phiếu và cặp điểm"]
    B --> C{"Bản in lặp nguyên trạng?"}
    C -->|Có| D["Ghi nhận bản sao; không tăng số phiếu"]
    C -->|Không| E{"Có g hợp lệ tại c?"}
    E -->|Không| F["Nêu dòng không đủ điều kiện; không tính w"]
    E -->|Có| G{"Có dấu r trong bản chốt?"}
    G -->|Không| H["Phiếu mở; ghi a bằng c trừ g"]
    G -->|Có| I{"g không lớn hơn r và r không lớn hơn c?"}
    I -->|Không| J["Nêu mốc đảo hoặc ngoài chốt; không tính w"]
    I -->|Có| K["Phiếu khép kín; ghi w bằng r trừ g"]
    H --> L["Bảng tổng hợp tách nhóm và ghi rõ mẫu số"]
    J --> L
    K --> L
    F --> L
    D --> L
```

Hai dấu giống nhau về trị số nhưng thuộc khác phiếu không tạo thành một cặp. Nhánh “bản in lặp” chỉ áp dụng khi đã biết là bản sao nguyên trạng; hai bản cùng mã nhưng khác dấu cần được nêu là mâu thuẫn của đề, không tự chọn bản có số thuận mắt.

## 4. Sản phẩm mẫu: một tập phiếu tại dấu chốt 24

Có 12 phong bì hư cấu đã niêm phong. Các ký hiệu A, B, C, D chỉ nằm trên bàn học. Bảng ghi ngoài bìa được chốt tại `c = 24 tick`. Mọi dòng là một bài toán số học độc lập; không có liên kết hành trình giữa hai dòng.

| Phiếu | Cặp điểm | `g` | `r` trong bản chốt | Phân loại | Chênh lệch dùng ở đâu? |
|---|---|---:|---:|---|---|
| E01 | A → B | 2 | 5 | Khép kín hợp lệ | `w = 3` |
| E02 | A → B | 8 | 9 | Khép kín hợp lệ | `w = 1` |
| E03 | A → B | 10 | 16 | Khép kín hợp lệ | `w = 6` |
| E04 | A → B | 20 | Trống | Đang mở | `a = 4`, báo riêng |
| E05 | B → C | 3 | 7 | Khép kín hợp lệ | `w = 4` |
| E06 | B → C | 9 | 17 | Khép kín hợp lệ | `w = 8` |
| E07 | B → C | 18 | 20 | Khép kín hợp lệ | `w = 2` |
| E08 | B → C | 22 | 22 | Khép kín hợp lệ | `w = 0` |
| E09 | C → D | 4 | 9 | Khép kín hợp lệ | `w = 5` |
| E10 | C → D | 11 | 14 | Khép kín hợp lệ | `w = 3` |
| E11 | C → D | 15 | 23 | Khép kín hợp lệ | `w = 8` |
| E12 | C → D | 22 | 21 | Không hợp lệ | Không tính `w` |

Kiểm đếm trước khi tính:

- Tổng số phiếu: 12.
- Khép kín hợp lệ: 10.
- Đang mở: 1.
- Không hợp lệ: 1.
- Đối chiếu số lượng: `10 + 1 + 1 = 12`.

E12 có dấu nhận đứng trước dấu sẵn sàng. Không lấy trị tuyệt đối để biến `21 − 22` thành `1`. Làm vậy sẽ tạo ra một quan sát không có trong đề bài.

E04 chưa có dấu nhận. Giá trị `24 − 20 = 4` là chênh lệch đang mở, không nằm trong dãy số dùng tính trung bình khép kín.

### 4.1. Đầu ra và lựa chọn thiết kế của lời giải

Sản phẩm mẫu là **phiếu tổng hợp E-v1**, gồm bảng chi tiết E01–E12 ở trên, bảng theo cặp điểm ở mục 5.4, phép đối chiếu toàn tập ở mục 6 và câu kết luận có giới hạn ở mục 9. Người đọc đi từ bìa phiếu đến kết quả số học mà không cần mở phong bì.

| Thành phần đầu ra E-v1 | Nội dung hoàn chỉnh cần đối chiếu |
|---|---|
| Nhãn bản đề | E-v1; dấu chốt 24; tick không quy đổi; đơn vị đếm là phiếu bàn giao |
| Phạm vi tính | 10 phiếu khép kín hợp lệ trong tổng 12 phiếu khác nhau |
| Phần tổng hợp | Tổng chênh lệch 40 tick; trung bình 4,00 tick; trung vị 3,50 tick |
| Ngoại lệ nhìn thấy | E04 đang mở với `a = 4 tick`; E12 sai thứ tự mốc và không có `w` |
| Giới hạn diễn giải | Không gán danh tính, nối hành trình hoặc suy ra chất lượng, quyền truy cập hay trách nhiệm từ tick |

Bốn điểm thiết kế của phiếu tổng hợp:

1. **Đếm theo mã phiếu của đề**, không theo số dòng in, vì bản sao không tạo thêm quan sát.
2. **Công khai cả ba nhóm phiếu**, vì trung bình của nhóm khép kín không mô tả phiếu còn mở hoặc sai mốc.
3. **Giữ tử số và mẫu số gốc của từng cặp**, vì tổng hợp từ số trung bình đã làm tròn sẽ mất trọng số và độ chính xác.
4. **Gắn kết quả với mã bản chốt**, vì dấu nhận có ở bản sau không được chèn ngược vào lời giải E-v1.

Các tiêu chí chấp nhận dưới đây chỉ kiểm lời giải trên giấy, không phải yêu cầu triển khai phần mềm:

| Mã | Cho trước | Khi đối chiếu | Kết quả cần thấy |
|---|---|---|---|
| AC1 | 12 phiếu E-v1 | Phân loại tại dấu chốt 24 | 10 khép kín, 1 mở, 1 không hợp lệ; tổng vẫn là 12 |
| AC2 | E04 có `g = 20`, `r` trống | Ghi phần ngoại lệ | Chỉ có `a = 4`; không thêm 4 vào tử số khép kín |
| AC3 | E12 có `g = 22`, `r = 21` | Kiểm thứ tự dấu | Không tính `w`, không đảo mốc hoặc lấy trị tuyệt đối |
| AC4 | Tử số các cặp là 10, 14, 16; mẫu số là 3, 4, 3 | Tổng hợp toàn tập | Trung bình `40/10 = 4,00`, không phải trung bình đều của ba nhóm |
| AC5 | Một bản in lặp nguyên trạng của E02 được đặt cạnh tập đề | Đếm phiếu khác nhau | Kết quả E-v1 không thay đổi; vẫn có 12 phiếu, không phải 13 |

Nếu không có phiếu khép kín hợp lệ, ô trung bình và trung vị phải ghi **“không tính được: không có phiếu khép kín hợp lệ”**, không ghi 0. Nhánh biên này khác với một phiếu có `g = r`, vốn có chênh lệch bằng 0 hợp lệ.

## 5. Tính riêng theo cặp điểm

### 5.1. A → B

Ba giá trị khép kín là `3, 1, 6`.

- Tổng chênh lệch dùng làm tử số: `3 + 1 + 6 = 10 tick`.
- Số phiếu khép kín hợp lệ: 3.
- Trung bình: `10 / 3 ≈ 3,33 tick`.
- Dãy tăng dần: `1, 3, 6`.
- Trung vị: `3 tick`.
- Phiếu đang mở: E04, chênh lệch mở `4 tick`.

Số 3,33 chỉ mô tả ba phiếu đã khép kín. Không được viết “cả bốn phiếu A → B có trung bình 3,33”, vì phiếu thứ tư chưa có giá trị kết thúc.

### 5.2. B → C

Bốn giá trị khép kín là `4, 8, 2, 0`.

- Tử số: `4 + 8 + 2 + 0 = 14 tick`.
- Mẫu số: 4.
- Trung bình: `14 / 4 = 3,50 tick`.
- Dãy tăng dần: `0, 2, 4, 8`.
- Trung vị: `(2 + 4) / 2 = 3 tick`.

Có bốn phần tử nên trung vị lấy trung bình hai số ở giữa. Số không của E08 vẫn là một quan sát hợp lệ và vẫn góp một đơn vị vào mẫu số.

### 5.3. C → D

Ba giá trị khép kín hợp lệ là `5, 3, 8`.

- Tử số: `5 + 3 + 8 = 16 tick`.
- Mẫu số: 3.
- Trung bình: `16 / 3 ≈ 5,33 tick`.
- Dãy tăng dần: `3, 5, 8`.
- Trung vị: `5 tick`.
- Một phiếu không hợp lệ: E12, được nêu riêng.

Không đưa E12 vào mẫu số 4 rồi giữ nguyên tử số 16. Cách làm đó ngầm biến một quan sát sai mốc thành chênh lệch bằng không.

### 5.4. Bảng tổng hợp đủ ngữ cảnh

| Cặp điểm | Tổng phiếu | Khép kín hợp lệ | Đang mở | Không hợp lệ | Trung bình khép kín, tick | Trung vị khép kín, tick |
|---|---:|---:|---:|---:|---:|---:|
| A → B | 4 | 3 | 1 | 0 | 3,33 | 3 |
| B → C | 4 | 4 | 0 | 0 | 3,50 | 3 |
| C → D | 4 | 3 | 0 | 1 | 5,33 | 5 |
| Toàn bộ tập phiếu | 12 | 10 | 1 | 1 | 4,00 | 3,50 |

Ghi chú bắt buộc đi cùng bảng: **Chỉ là dấu đếm của phong bì giả lập; bản chốt 24; không có thời gian thực hay thước đo chất lượng chăm sóc.**

## 6. Vì sao kết quả toàn tập là 4,00 chứ không phải 4,06?

Tử số toàn tập được lấy từ 10 phiếu khép kín hợp lệ:

`10 + 14 + 16 = 40 tick`.

Mẫu số toàn tập:

`3 + 4 + 3 = 10 phiếu`.

Trung bình đúng:

`40 / 10 = 4,00 tick/phiếu khép kín`.

Nếu lấy trung bình ba trung bình của từng cặp điểm, với số chưa làm tròn, ta có:

`(10/3 + 14/4 + 16/3) / 3 ≈ 4,06 tick`.

Phép tính sau cho mỗi cặp điểm trọng số bằng nhau, dù B → C có bốn phiếu còn hai cặp kia chỉ có ba phiếu. Nó trả lời một câu hỏi khác, không phải “trung bình của 10 phiếu”. Muốn tính trên phiếu, phải giữ đúng số phiếu làm trọng số.

Dãy toàn tập sau sắp xếp là:

`0, 1, 2, 3, 3, 4, 5, 6, 8, 8`.

Có 10 phần tử nên trung vị là `(3 + 4) / 2 = 3,50 tick`. Không lấy trung bình các trung vị `3, 3, 5` để tìm trung vị của toàn tập.

Tổng 40 chỉ là bước trung gian tính trung bình. Nó không phải độ dài của một hành trình, không phải tổng thời gian một người chờ và không phải thời lượng mà một cơ sở hoạt động.

Giữ phân số hoặc số chưa làm tròn trong phép tính; chỉ làm tròn khi trình bày. Đừng dùng `3,33` và `5,33` làm số gốc cho lần tổng hợp tiếp theo rồi xem sai số là biến động của mẫu.

## 7. Phiếu đang mở làm thay đổi cách đọc báo cáo

Tại dấu chốt 24, E04 có `g = 20`, chưa có `r`. Ta chỉ biết chênh lệch mở là 4 tick.

Ba phát biểu có ý nghĩa khác nhau:

| Phát biểu | Đánh giá trong bộ đề |
|---|---|
| “E04 có chênh lệch mở 4 tick tại dấu chốt 24.” | Đúng, bám sát dữ kiện |
| “E04 hoàn tất với chênh lệch 4 tick.” | Sai, chưa có dấu nhận |
| “A → B có một phiếu đang mở bên cạnh ba phiếu khép kín.” | Đúng, cho thấy giới hạn của mẫu tính |

Giả sử một **bản chốt bài tập mới**, có tên khác, được cung cấp thêm dấu nhận của E04 tại `r = 27`. Chỉ trong bản mới đó, E04 có `w = 27 − 20 = 7 tick`. Giá trị mới không được chèn ngược vào bản chốt 24 rồi vẫn giữ nguyên nhãn cũ.

Ví dụ này chỉ minh họa hai tập số ở hai bản đề khác nhau. Nó không đưa ra thời hạn, thời gian mục tiêu hoặc lời khuyên về cách xử lý phong bì trong hoạt động thật.

## 8. Dấu trùng, bản đính chính và ranh giới diễn giải

### 8.1. Hai dòng in không nhất thiết là hai lần bàn giao

Nếu E02 bị in lặp nguyên trạng thêm một dòng, số phiếu vẫn là 12, không phải 13. Một bản sao giấy của cùng phiếu không tạo thêm lần bàn giao.

Ngược lại, nếu bài tập có một lần bàn giao thứ hai riêng biệt, đề phải chỉ rõ đó là phiếu khác. Không suy ra chỉ từ việc hai dòng có cùng cặp A → B.

### 8.2. Không âm thầm thay dấu của E12

Với E12, bản đề hiện tại không có đủ căn cứ để biết dấu nào sai. Bài học chỉ ghi nhận một phiếu không hợp lệ. Không tự sửa `21` thành `23`, đảo `g` với `r`, hoặc bỏ mã phiếu khỏi bảng.

Nếu sau này đề có bản đính chính được đặt tên rõ, bản tổng hợp mới cần chỉ rõ dùng bản nào và vì sao số lượng hợp lệ khác trước. Đây là yêu cầu để lời giải số học truy lại được, không phải hướng dẫn điều chỉnh một hồ sơ thật.

### 8.3. Nhãn tình huống không cho phép mở phong bì

Các bài tập miền y tế có thể dùng nhãn “đặt trùng lịch”, “gộp hồ sơ trùng”, “hủy dịch vụ đã thu tiền” hoặc “điều chỉnh kết quả”. Trong bài này, chúng chỉ được xem là **tên nhãn bên ngoài phong bì niêm phong**, không có nội dung tình huống thật.

| Nhãn giả lập | Điều có thể đối chiếu trong bảng bàn giao | Điều không thuộc bài này |
|---|---|---|
| Đặt trùng lịch | Một phiếu có bị đếm lặp hay không | Quyết định lịch hẹn hoặc thay đổi hoạt động tiếp nhận |
| Gộp hồ sơ trùng | Bản tổng hợp vẫn phân biệt mã phiếu trước và sau một bản đề đính chính | Thao tác gộp hồ sơ, nhận diện người bệnh hay phê duyệt thật |
| Hủy dịch vụ đã thu tiền | Nhãn tình huống không tự biến thành dấu nhận bàn giao | Tính khoản hoàn, thực hiện thanh toán hay xác định quyền lợi |
| Điều chỉnh kết quả | Bản đề nào được dùng để tính và bản nào đã thay thế | Diễn giải kết quả hoặc sửa nội dung chuyên môn |

Tương tự, một nhãn “nhóm trách nhiệm X” hay “nhóm trách nhiệm Y” không chứa số tiền và không cho phép kết luận ai phải chịu viện phí. Thông tin về quyền truy cập hoặc phần trách nhiệm tài chính không thể suy ra từ chênh lệch tick. Không dùng chỉ số bàn giao thay cho căn cứ phân quyền, thỏa thuận hay xác nhận trách nhiệm.

Bộ đề này không cấp quyền đọc nội dung phong bì. Bảng tổng hợp chỉ có mã phiếu hư cấu, cặp điểm và dấu đếm. Không cần bổ sung thông tin cá nhân để thực hiện các phép tính đã giao.

## 9. Những nhận xét nào được số liệu hỗ trợ?

**Có thể viết:**

“Tại bản chốt 24 của tập phiếu giả lập, 10/12 phiếu khép kín hợp lệ có trung bình 4,00 tick và trung vị 3,50 tick. Một phiếu đang mở, một phiếu không hợp lệ được báo riêng. C → D có trung bình số học lớn hơn hai cặp còn lại trong mẫu này.”

**Không thể viết:**

- “Người bệnh chờ trung bình 4 phút.” Không có phút và không có đối tượng người bệnh trong dữ liệu.
- “C → D là điểm nghẽn của cơ sở.” Các ký hiệu không đại diện cho bộ phận thật; mẫu không chứa nguyên nhân hay bối cảnh đó.
- “B → C đạt thời hạn vì có phiếu bằng không.” Không có thời hạn trong đề; một quan sát không đại diện toàn bộ tập.
- “Nhóm X có lỗi và phải trả tiền.” Không có dữ kiện nhân quả hay nghĩa vụ tài chính.
- “Tổng hành trình là 40 tick.” Mười phiếu là các quan sát độc lập, không phải chuỗi của cùng một hành trình.

Ngay cả khi tính toán đúng, kết luận vẫn sai nếu đổi đơn vị, đổi đối tượng hoặc thêm ý nghĩa không có trong dữ liệu. Kỷ luật quan trọng nhất ở đây là giữ nguyên câu hỏi mà bảng số thật sự trả lời được.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả trong bài toán | Cách sửa cụ thể |
|---|---|---|
| Gán `r = c` cho phiếu chưa nhận | Biến phiếu mở thành khép kín giả | Giữ ô `r` E04 trống; báo riêng `a = 4`, không tạo `w` |
| Lấy trị tuyệt đối của `r − g` cho mọi dòng | Che mất E12 có mốc đảo | Kiểm tra `g ≤ r` trước phép trừ; E12 không có `w` hợp lệ |
| Chia cho 12 khi chỉ cộng 10 chênh lệch | Trộn mẫu hợp lệ với phiếu không có giá trị | Dùng cùng nhóm cho tử số và mẫu số: E-v1 là `40/10` |
| Loại số không của E08 | Đẩy trung bình B → C từ 3,50 lên khoảng 4,67 | Giữ cả 0 trong dãy; E08 vẫn góp 1 vào mẫu số 4 |
| Tính trung bình đều của các trung bình nhóm | Gán sai trọng số cho các nhóm khác số phiếu | Cộng tử số 10 + 14 + 16, cộng mẫu số 3 + 4 + 3 rồi chia |
| Đếm bản in lặp của E02 là phiếu mới | Tăng giả số quan sát vì nhầm dòng in với phiếu | Đối chiếu mã và dấu của bản sao nguyên trạng; vẫn đếm E02 một lần |
| Đổi tick thành phút | Tạo ý nghĩa không có trong đề | Giữ đơn vị tick không quy đổi trên tiêu đề cột và câu kết luận |
| Gọi nhóm có số lớn hơn là “chậm” | Biến mô tả số thành đánh giá hoạt động không có căn cứ | Viết “C → D có trung bình số học lớn hơn trong mẫu E-v1”; không gán nguyên nhân |

## Bài thực hành

Bốn bài sau là bốn bộ đề độc lập; mỗi bài chỉ dùng dữ kiện của chính nó. Mọi mã đều thuộc phong bì hư cấu đã niêm phong, chỉ đọc dấu ngoài bìa và không quy đổi tick.

### Bài 1 — Phân loại và tính trực tiếp

Một tập phong bì khác, hoàn toàn độc lập với E01–E12, có dấu chốt `c = 18`. Không cộng hai tập đề với nhau.

| Phiếu | Cặp điểm | `g` | `r` |
|---|---|---:|---:|
| F01 | P → Q | 1 | 4 |
| F02 | P → Q | 5 | 5 |
| F03 | P → Q | 12 | Trống |
| F04 | Q → R | 2 | 8 |
| F05 | Q → R | 9 | 13 |
| F06 | Q → R | 16 | 15 |

Yêu cầu:

1. Phân loại đủ sáu phiếu.
2. Tính chênh lệch khép kín của từng phiếu hợp lệ và chênh lệch mở của phiếu chưa khép kín.
3. Tính trung bình của mỗi cặp điểm và trung bình toàn tập khép kín.
4. Tính trung vị của toàn tập khép kín.
5. Viết một câu kết luận không dùng đơn vị thời gian thực, không gán nguyên nhân và không suy ra trải nghiệm của người bệnh.
6. Một bản sao F01 được in thêm. Số phiếu hợp lệ có tăng không? Giải thích bằng đối tượng đếm.

### Bài 2 — Không có mẫu khép kín

Bộ đề G-v1 có `c = 12`, chỉ gồm hai phiếu cùng cặp M → N: G01 ghi `g = 4`, `r` trống; G02 ghi `g = 9`, `r = 8`.

Yêu cầu: lập bảng phân loại hai phiếu, tính chênh lệch mở nếu có, xác định số phiếu trong mẫu khép kín và viết nội dung chính xác cho ô trung bình, trung vị. Giải thích tại sao không thể ghi 0 vào hai ô đó.

### Bài 3 — Nhóm khác cỡ và trung vị toàn tập

Bộ đề H-v1 có `c = 30`; năm phiếu độc lập, không có bản sao:

| Phiếu | Cặp điểm | `g` | `r` |
|---|---|---:|---:|
| H01 | U → V | 2 | 3 |
| H02 | U → V | 5 | 8 |
| H03 | V → W | 4 | 4 |
| H04 | V → W | 9 | 14 |
| H05 | V → W | 16 | 23 |

Yêu cầu: tính từng chênh lệch, trung bình của mỗi cặp, trung bình và trung vị toàn tập. Đối chiếu kết quả toàn tập với cách lấy trung bình đều của hai trung bình nhóm; giải thích bằng mẫu số, không gán ý nghĩa hoạt động cho U, V, W.

### Bài 4 — Hai bản đề và một bản sao

Bộ đề J-v1 có `c = 10`:

| Phiếu | Cặp điểm | `g` | `r` trong J-v1 |
|---|---|---:|---:|
| J01 | X → Y | 3 | 7 |
| J02 | X → Y | 8 | Trống |
| J03 | Y → Z | 6 | 5 |

Bộ đề mới **J-v2**, độc lập khi tính lời giải, có `c = 14`: J01 giữ nguyên; J02 được đề cho `r = 12`; J03 có bản đính chính ghi `g = 6`, `r = 9`. Cạnh J-v2 có thêm một bản in lặp nguyên trạng J01. Đây chỉ là hai bản đề trên giấy, không phải yêu cầu sửa hồ sơ hay thay đổi hoạt động thật.

Yêu cầu: lập bảng đối chiếu cho từng bản gồm tổng phiếu khác nhau, số khép kín/mở/không hợp lệ, trung bình và trung vị khép kín. Viết ba tiêu chí kiểm lời giải về dấu chốt, bản đính chính và bản in lặp; nêu vì sao không ghi đè kết quả J-v1 bằng J-v2.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

- F01: khép kín, `4 − 1 = 3 tick`.
- F02: khép kín, `5 − 5 = 0 tick`.
- F03: đang mở, `18 − 12 = 6 tick`, không đưa vào trung bình khép kín.
- F04: khép kín, `8 − 2 = 6 tick`.
- F05: khép kín, `13 − 9 = 4 tick`.
- F06: không hợp lệ vì `15 < 16`, không tính chênh lệch khép kín.
- Có 4 phiếu khép kín hợp lệ, 1 đang mở, 1 không hợp lệ; tổng là 6.
- P → Q: `(3 + 0) / 2 = 1,50 tick`.
- Q → R: `(6 + 4) / 2 = 5,00 tick`.
- Toàn tập: `(3 + 0 + 6 + 4) / 4 = 3,25 tick`.
- Dãy tăng dần: `0, 3, 4, 6`; trung vị `(3 + 4) / 2 = 3,50 tick`.
- Bản in lặp F01 không tạo phiếu mới, nên số phiếu hợp lệ vẫn là 4.

Một câu phù hợp: “Trong bản chốt 18 của tập phong bì giả lập F, bốn phiếu khép kín hợp lệ có trung bình 3,25 tick; còn một phiếu đang mở và một phiếu không hợp lệ, không được gộp vào phép chia đó.”

### Bài 2

G01 đang mở với `a = 12 − 4 = 8 tick`; G02 không hợp lệ vì `8 < 9`. Bảng có 2 phiếu, gồm 0 khép kín, 1 mở, 1 không hợp lệ. Cả trung bình và trung vị phải ghi “không tính được: không có phiếu khép kín hợp lệ”. Số 0 là một giá trị chênh lệch có thể quan sát được, còn bộ đề G không có quan sát khép kín nào để tạo hai thống kê đó.

### Bài 3

Các chênh lệch theo H01–H05 là `1, 3, 0, 5, 7 tick`, đều khép kín hợp lệ. U → V có tổng 4, số phiếu 2 nên trung bình `4/2 = 2 tick`; V → W có tổng 12, số phiếu 3 nên trung bình `12/3 = 4 tick`. Toàn tập có tổng 16 và 5 phiếu, trung bình `16/5 = 3,20 tick`. Dãy tăng dần `0, 1, 3, 5, 7` có trung vị 3 tick. Cách `(2 + 4)/2 = 3` gán trọng số bằng nhau cho hai nhóm, không phải cho năm phiếu; vì vậy nó không trả lời câu hỏi trung bình toàn tập.

### Bài 4

| Bản đề | Tổng phiếu khác nhau | Khép kín | Mở | Không hợp lệ | Trung bình khép kín, tick | Trung vị khép kín, tick |
|---|---:|---:|---:|---:|---:|---:|
| J-v1, chốt 10 | 3 | 1 | 1 | 1 | 4,00 | 4 |
| J-v2, chốt 14 | 3 | 3 | 0 | 0 | 3,67 | 4 |

Ở J-v1, chỉ J01 có `w = 4`; J02 có `a = 2` nhưng không có `w`, còn J03 đảo mốc. Ở J-v2, dãy khép kín là `4, 4, 3`, tổng 11 nên trung bình `11/3 ≈ 3,67`; dãy tăng `3, 4, 4` cho trung vị 4. Bản sao J01 không tạo thêm phiếu.

Ba tiêu chí kiểm lời giải có thể viết: (1) Cho bản J-v1 chốt 10 thì không dùng dấu nhận 12 của J02 trong J-v2; (2) Cho bản đính chính J03 thì chỉ lời giải J-v2 dùng chênh lệch 3 và phải ghi rõ tên bản; (3) Cho bản in lặp nguyên trạng J01 thì số phiếu khác nhau vẫn là 3. Hai kết quả phải giữ nhãn riêng vì dựa trên hai bộ dấu khác nhau, không phải hai cách làm tròn của cùng một mẫu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng cặp điểm A → B không đủ để kết luận hai phiếu thuộc một hành trình?
2. Một phiếu có hai dấu bằng nhau khác gì phiếu chưa có dấu nhận?
3. Nếu dấu nhận 27 chỉ xuất hiện trong một bản đề sau, nó có thuộc bản chốt 24 không? Vì sao?
4. Vì sao cần sắp xếp dãy trước khi tìm trung vị, trong khi tính trung bình không cần thứ tự?
5. Trung bình một cặp lớn hơn các cặp khác có chứng minh bên được gắn nhãn đó gây ra chênh lệch không?
6. Bảng tick có thể tự tạo quyền mở phong bì hoặc xác định phần trách nhiệm của nhóm X, Y không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Cặp điểm chỉ là nhãn nhóm; đơn vị đếm vẫn là mỗi phiếu. Không có dữ kiện nối hai mã phiếu thành chuỗi của cùng một đối tượng, nên cộng chênh lệch thành hành trình là suy diễn thêm.
2. Hai dấu bằng nhau và hợp lệ tạo `w = 0`, vẫn thuộc mẫu khép kín. Chưa có dấu nhận thì chỉ có thể ghi chênh lệch mở theo dấu chốt, không được điền 0 làm giá trị hoàn tất.
3. Không. Dấu nhận 27 nằm ngoài giới hạn 24 và không thuộc bản đề đó; nó chỉ được dùng trong lời giải của bản mới có dấu chốt phù hợp.
4. Trung vị phụ thuộc vị trí giữa của dãy đã xếp, còn trung bình dùng tổng và số phần tử nên không phụ thuộc thứ tự cộng. Bỏ bước xếp có thể chọn sai giá trị giữa.
5. Không. Phép so sánh chỉ mô tả các giá trị của mẫu giả lập; dữ kiện không nêu nguyên nhân hay trách nhiệm của bất kỳ bên nào.
6. Không. Bài tập chỉ cho đọc bìa phong bì niêm phong; một trị số tick không chứa căn cứ về quyền truy cập hoặc phân chia trách nhiệm, nên không thể dùng nó để suy ra các điều đó.

</details>

## Checklist trước khi xuất bản

- [ ] Tên phiếu tổng hợp ghi mã bản đề, dấu chốt và đơn vị tick không quy đổi.
- [ ] Mỗi mã phiếu được tính đúng một lần; bản in lặp nguyên trạng không tăng số quan sát.
- [ ] Hai dấu dùng phép trừ thuộc cùng phiếu và đúng cặp điểm, không nối thành hành trình.
- [ ] Mỗi giá trị khép kín thỏa `g ≤ r ≤ c`; mốc đảo được nêu riêng, không lấy trị tuyệt đối.
- [ ] Phiếu chưa có `r` giữ ở nhóm mở; `a = c − g` không thay vào dãy `w`.
- [ ] Giá trị `w = 0` hợp lệ vẫn được giữ trong dãy và mẫu số.
- [ ] Bảng đối chiếu tổng phiếu với các nhóm, không làm mất dòng không hợp lệ hoặc ngoài chốt nếu có.
- [ ] Tử số và mẫu số cùng tập phiếu; toàn tập được tính từ tổng gốc, không từ trung bình nhóm đã làm tròn.
- [ ] Trung vị được tính trên dãy đã sắp xếp; mẫu rỗng ghi “không tính được”, không giả thành 0.
- [ ] Mỗi bản đính chính có nhãn lời giải riêng, không chèn số của bản sau vào bản chốt trước.
- [ ] Câu kết luận không quy đổi tick, không gán nguyên nhân, chất lượng chăm sóc hay trách nhiệm cho các ký hiệu.
- [ ] Nội dung chỉ dùng dấu ngoài bìa; không mở phong bì hay bổ sung dữ liệu cá nhân, nội dung chuyên môn hoặc số tiền.

## Tóm tắt

Đọc báo cáo bàn giao bắt đầu từ việc xác định đúng đối tượng đếm, hai đầu mốc, đơn vị và tập phiếu được đưa vào phép tính. Trong bộ đề này, chênh lệch khép kín, chênh lệch đang mở và lỗi mốc là ba loại khác nhau. Mỗi loại phải giữ đúng tên của nó.

Các phép trừ và phép chia có thể kiểm chứng hoàn toàn từ bìa những phong bì hư cấu đã niêm phong. Chúng không cung cấp thời gian chờ thực tế, mục tiêu phục vụ, hướng dẫn vận hành, kết luận chuyên môn hay căn cứ phân bổ viện phí. Giữ được ranh giới ấy là một phần của việc đọc báo cáo đúng, không phải ghi chú có thể bỏ qua.

## Tài liệu tham khảo

Các nguồn dưới đây phục vụ cách đọc mẫu số, số tóm tắt và chất lượng dữ liệu của bài toán bìa phong bì; không phải tài liệu đặt thời hạn phục vụ hay hướng dẫn chuyên môn y tế.

1. [NIST/SEMATECH e-Handbook — Measures of Location](https://itl.nist.gov/div898/handbook/eda/section3/eda351.htm): Tra cứu định nghĩa trung bình, trung vị và cách lấy hai vị trí giữa khi số phần tử chẵn, dùng để kiểm phép tính ở mục 5–6.
2. [NIST Dataplot Reference Manual — Weighted Mean](https://www.itl.nist.gov/div898/software/dataplot/refman2/ch2/weigmean.pdf): Tra cứu khái niệm trọng số trong trung bình; trong bài, số phiếu từng nhóm giải thích vì sao phải cộng tử số và mẫu số trước khi chia. Chỉ dùng ý nghĩa số học, không dùng phần lệnh phần mềm.
3. [UK Government Data Quality Hub — The Government Data Quality Framework](https://www.gov.uk/government/publications/the-government-data-quality-framework/the-government-data-quality-framework): Tra cứu tính đầy đủ, tính duy nhất, tính nhất quán và việc công khai giới hạn dữ liệu, để đọc riêng ô trống, bản in lặp và mốc mâu thuẫn. Quy ước tick và nhãn bản đề của bài này là giả lập, không phải quy định của tài liệu.
