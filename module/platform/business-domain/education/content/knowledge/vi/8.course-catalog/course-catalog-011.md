# Kiểm tra vòng phụ thuộc trong mạng điều kiện học phần

> **Trọng tâm bài học:** Phát hiện vòng trong mạng điều kiện học phần và chứng minh vòng đó có chặn lộ trình của đúng khóa, chương trình và chính sách đang xét hay không. **Nguyên tắc cốt lõi:** Giữ nguyên ngữ nghĩa tiên quyết, AND/OR và học đồng thời; một vòng cấu trúc chưa đủ để kết luận không thể học, còn một kết quả cá nhân không đủ để xác nhận danh mục đúng.

## Mục tiêu học tập

- Phân biệt vòng tiên quyết bắt buộc, vòng có đường thoát OR và nhóm học đồng thời bằng chứng cứ cụ thể.
- Xác định phạm vi kiểm tra theo cơ sở đào tạo, khóa, phiên bản chương trình và chính sách học vụ.
- Dựng mạng tham chiếu có truy vết điều kiện nguồn mà không làm mất biểu thức AND/OR hoặc loại quan hệ.
- Kiểm chứng kết luận cấu trúc bằng tập có thể đạt được, kết quả cá nhân và giới hạn của mô hình.
- Lập báo cáo phát hiện, tiêu chí nghiệm thu và quy trình kiểm tra lại sau sửa mà không tự thay đổi quyết định học thuật.

## 1. Vấn đề nghiệp vụ cần phát hiện

Trong danh mục học phần, một điều kiện sai có thể làm người học không còn lộ trình hợp lệ: muốn học A phải đạt B, muốn học B phải đạt C, còn muốn học C lại phải đạt A. Nếu cả ba đều là điều kiện phải hoàn tất từ trước, sinh viên chưa đạt học phần nào không có điểm bắt đầu.

Tuy nhiên, không phải mọi đường khép kín trên sơ đồ đều có cùng ý nghĩa:

- Vòng giữa các điều kiện tiên quyết bắt buộc có thể khóa lộ trình.
- Vòng có nhánh “hoặc” có thể có đường thoát hợp lệ.
- Quan hệ cho phép học đồng thời có thể tạo nhóm phải đăng ký cùng kỳ, không phải vòng tiên quyết.
- Dữ liệu từ hai chương trình khác nhau bị trộn có thể tạo vòng không tồn tại trong bất kỳ chương trình thực tế nào.
- Sinh viên có tín chỉ được công nhận có thể vượt qua một nút chặn, nhưng điều đó không chứng minh danh mục đúng cho sinh viên nhập học mới.

Mục tiêu là xác định **vòng nào tồn tại, trong phạm vi nào, vì sao có hoặc không có lộ trình thoát và ai cần xử lý**, thay vì chỉ trả lời “đồ thị có chu trình”.

### Phạm vi của ví dụ

Toàn bộ mã học phần và quy định trong bài là dữ liệu giả định của **Cơ sở đào tạo Minh Hòa**, không phải quy chế chung của các trường:

| Thành phần | Giá trị dùng trong ví dụ |
|---|---|
| Cơ sở đào tạo | Minh Hòa, mã MH |
| Chương trình | CNTT-K2026, bản CT-2026.2 |
| Khóa áp dụng | Khóa nhập học 2026 |
| Chính sách học vụ | QCHV-MH-2026.1 |
| Điều kiện đạt tiên quyết | Kết quả đạt đã được xác lập hợp lệ trước mốc xét điều kiện |
| Học đồng thời | Được dùng kết quả đã đạt hoặc đăng ký cùng kỳ, khi quan hệ cụ thể cho phép |
| Công nhận tín chỉ | Chỉ có hiệu lực sau quyết định và trong phạm vi chương trình được phê duyệt |

Khi triển khai thực tế phải thay bằng chính sách, chương trình và mốc hiệu lực cụ thể của cơ sở đào tạo. Không suy ra các ngưỡng điểm, quyền học lại hoặc ngoại lệ của một trường từ ví dụ này.

## 2. Xác định đúng đối tượng trước khi dựng mạng

### 2.1. Các đối tượng không được đánh đồng

| Đối tượng | Ý nghĩa trong bài toán |
|---|---|
| Học phần | Đơn vị nội dung đào tạo, chẳng hạn Cấu trúc dữ liệu |
| Phiên bản học phần | Định nghĩa học phần tại một lần ban hành, có thể đổi số tín chỉ hoặc điều kiện |
| Chương trình áp dụng cho khóa | Chọn những học phần, nhánh tự chọn và điều kiện mà khóa đó phải tuân theo |
| Kỳ học | Khoảng đào tạo dùng để xác định “trước kỳ” và “cùng kỳ” |
| Lớp học phần | Một lần tổ chức giảng dạy của học phần trong kỳ, có lịch và sức chứa |
| Lần đăng ký | Hồ sơ một sinh viên đăng ký một lớp học phần, có thể bị hủy, chờ hoặc được xác nhận |
| Lần thi | Một lần đánh giá; không tự động đồng nghĩa với việc đã đạt học phần |

Mạng điều kiện của danh mục chủ yếu nối **các học phần hoặc phiên bản học phần trong chương trình**, không nối các mã lớp mở theo kỳ. Một học phần có nhiều lớp học phần không có nghĩa là có nhiều nút kiến thức độc lập.

Khi kiểm tra cho một sinh viên, hệ thống mới kết hợp mạng này với kết quả học tập, quyết định công nhận, các lần đăng ký và các lần thi liên quan. Đăng ký thành công, đã dự thi hay đang phúc khảo đều không tự động tạo ra kết quả “đạt”.

### 2.2. Khóa phạm vi kiểm tra

Trước khi chạy kiểm tra, cần chốt ít nhất:

- Cơ sở đào tạo và đơn vị chịu trách nhiệm danh mục.
- Chương trình, phiên bản, khóa tuyển sinh và nhánh chuyên ngành áp dụng.
- Phiên bản chính sách và kỳ hoặc mốc hiệu lực đang được xét.
- Phiên bản học phần, điều kiện và ánh xạ tương đương có hiệu lực.
- Chế độ kiểm tra: công bố chương trình cho khóa mới hay xét khả năng học của một sinh viên cụ thể.
- Các điều kiện ngoài mạng học phần: số tín chỉ tích lũy, tình trạng học vụ, chứng chỉ hoặc quyết định ngoại lệ.

Có thể dùng một khóa phạm vi dạng:

```text
MH / CNTT-K2026 / CT-2026.2 / Chuyên ngành phần mềm
   / QCHV-MH-2026.1 / mốc xét HK1-2026
```

Không dùng mã học phần trần làm định danh toàn hệ thống nếu mã đó có thể được tái sử dụng. Một nút có thể được nhận diện bằng cơ sở đào tạo, mã học phần và phiên bản; việc chọn phiên bản và điều kiện nào phải do chương trình đang xét quyết định.

Không tự lấy tất cả điều kiện từ phiên bản mới nhất để áp vào mọi khóa. Nếu trường có chính sách chuyển tiếp, phải ghi rõ cách chuyển tiếp đó thay vì âm thầm trộn bản cũ với bản mới.

## 3. Mô hình hóa quan hệ có giữ nguyên ngữ nghĩa

### 3.1. Quy ước chiều cạnh

Trong bài này:

> **A → B nghĩa là học A đòi hỏi B.**

Với tiên quyết nghiêm ngặt, sinh viên phải đạt B trước khi học A theo mốc được quy định. Nếu cần xuất thứ tự học, B phải đứng trước A. Không lấy trực tiếp thứ tự của một hàm sắp xếp đồ thị nếu chưa kiểm tra quy ước chiều cạnh.

Ví dụ:

```text
CTDL → NMLT
NMLT: không có tiên quyết
```

Thứ tự học hợp lệ là NMLT rồi CTDL.

### 3.2. Phân loại điều kiện

| Loại điều kiện | Cách hiểu nghiệp vụ | Cách xử lý khi tìm vòng |
|---|---|---|
| Tiên quyết nghiêm ngặt | B phải đạt trước khi được học A | Đưa vào mạng phụ thuộc trước–sau |
| Học trước | Có thể chỉ yêu cầu từng học hoặc trạng thái khác, tùy chính sách | Giữ riêng điều kiện trạng thái, không tự đổi thành “đạt” |
| Học đồng thời | B được đạt trước hoặc đăng ký cùng kỳ với A nếu quy định cho phép | Kiểm tra kế hoạch đăng ký theo nhóm và theo kỳ |
| Đúng cùng kỳ | B bắt buộc được học cùng A, không chỉ “đã đạt B” | Mô hình riêng nếu trường có quy định này |
| Tương đương, thay thế | Một kết quả hoặc học phần khác có thể thỏa điều kiện | Giữ phạm vi, chiều thay thế và hiệu lực của quyết định |
| Tín chỉ, điểm, chứng chỉ | Ràng buộc không chỉ là một học phần | Lưu dưới dạng điều kiện, không biến thành cạnh học phần giả |

Tên gọi “song hành”, “học trước” hay “tiên quyết” có thể được các trường dùng khác nhau. Cần dựa vào định nghĩa trong chính sách đang áp dụng, không chỉ dựa vào nhãn.

### 3.3. Không làm phẳng biểu thức AND/OR

Giả sử:

```text
A cần: đạt B VÀ đạt C
D cần: đạt B HOẶC đạt E
F cần: đạt ít nhất 2 trong {B, C, E}
```

Ba điều kiện này không tương đương với ba tập cạnh thông thường. Một sơ đồ A → B và A → C thể hiện được các phụ thuộc liên quan, nhưng phải lưu rằng A cần **cả hai**. Với D, hai cạnh chỉ là **hai lựa chọn**, không phải hai nghĩa vụ.

Biểu diễn điều kiện bằng cây biểu thức hoặc cấu trúc tương đương:

```text
Điều kiện của D:
  ANY
    PASSED(B)
    PASSED(E)

Điều kiện của F:
  AT_LEAST(2)
    PASSED(B)
    PASSED(C)
    PASSED(E)
```

Khi xét “ít nhất 2”, phải xác định đơn vị đếm. Hai kết quả tương đương cùng đại diện cho một yêu cầu không được tự động tính thành hai học phần độc lập nếu chính sách không cho phép.

Mạng cạnh đã làm phẳng có ích để **tìm vùng nghi vấn**, nhưng không đủ để kết luận mọi vòng đều làm chương trình không thể thực hiện.

## 4. Những dạng vòng cần phân biệt

### 4.1. Vòng tiên quyết bắt buộc

Trong CT-2026.2 có ba điều kiện:

| Học phần | Điều kiện |
|---|---|
| NMLT | Đạt GT |
| CTDL | Đạt NMLT |
| GT | Đạt CTDL |

Đường phụ thuộc là:

```text
NMLT → GT → CTDL → NMLT
```

Với sinh viên chưa có kết quả nào trong ba học phần, không có học phần đầu tiên được phép học. Đổi thứ tự lớp hoặc mở thêm lớp không giải được lỗi này.

Báo cáo cần kèm từng điều kiện nguồn, phiên bản và vị trí thuộc chương trình. Chỉ nêu “NMLT có lỗi” là không đủ để người quản lý xác định điều kiện nào bị nhập nhầm.

### 4.2. Tự phụ thuộc

```text
CTDL → CTDL
```

Đây là vòng độ dài một. Ngoài lỗi nhập trực tiếp, nó có thể xuất hiện sau khi chuẩn hóa:

- A yêu cầu B nhưng A và B bị ánh xạ về cùng một học phần.
- Mã cũ và mã mới được thay thế sai chiều.
- Điều kiện “được học lại A khi đã có lần học A” bị nhập nhầm thành “phải đạt A trước khi học A”.

Một điều kiện về lịch sử đăng ký không phải là tiên quyết đạt chính học phần đó. Phải sửa loại điều kiện, không chỉ xóa cạnh để công cụ hết cảnh báo.

### 4.3. Vòng có nhánh OR và đường thoát

```text
A cần: đạt B HOẶC đạt C
B cần: đạt A
C không có tiên quyết
```

Mạng làm phẳng có vòng A → B → A. Tuy vậy, nếu C thuộc lựa chọn hợp lệ và có thể học, có lộ trình:

```text
Kỳ 1: C
Kỳ 2: A, dùng kết quả C
Kỳ 3: B, dùng kết quả A
```

Vòng cấu trúc vẫn tồn tại nhưng không khóa toàn bộ lộ trình trong mô hình này.

Nếu C chỉ hợp lệ với khóa khác, hoặc ánh xạ thay thế của C đã hết hiệu lực tại mốc xét, đường thoát không tồn tại trong phạm vi hiện tại. Không được dùng một học phần ngoài chương trình làm chứng cứ “vòng đã được giải”.

Ngược lại:

```text
A cần: đạt B VÀ đạt C
B cần: đạt A
C không có tiên quyết
```

Học C không giải quyết được yêu cầu A và B chờ nhau. Phân biệt AND/OR là yếu tố quyết định.

### 4.4. Nhóm học đồng thời

Theo QCHV-MH-2026.1, giả sử:

```text
LT1 cần: đã đạt TH1 hoặc đăng ký TH1 cùng kỳ
TH1 cần: đã đạt LT1 hoặc đăng ký LT1 cùng kỳ
```

Nếu chính sách cho phép và không có tiên quyết khác ngăn cản, nhóm {LT1, TH1} có thể được học cùng kỳ. Đây không phải bằng chứng về vòng tiên quyết không thể giải.

Tuy nhiên, nhóm chỉ khả thi khi có lớp học phần phù hợp:

- Hai lớp không trùng lịch học hoặc lịch thi theo quy tắc của trường.
- Các lớp đáp ứng điều kiện giảng dạy và còn chỗ.
- Việc đăng ký cặp được bảo đảm theo quy trình, không xác nhận một nửa ngoài ý muốn.
- Các ràng buộc về tín chỉ và trạng thái học vụ đều đạt.

Một lần đăng ký đang trong danh sách chờ không tự động được coi là đăng ký cùng kỳ đã xác nhận. Nếu chỉ có một suất cuối ở TH1, hai sinh viên đồng thời xin cặp lớp phải được xét trên trạng thái chỗ hiện hành; kiểm tra mạng điều kiện không thay cho cơ chế giữ và xác nhận suất.

### 4.5. Vòng trộn tiên quyết và học đồng thời

```text
A cần: đạt B từ trước
B cần: đã đạt A hoặc đăng ký A cùng kỳ
```

Với người chưa đạt cả A lẫn B, không thể giải bằng cách đăng ký cả hai cùng kỳ, vì A vẫn cần B **từ trước**.

Không được gom mọi cụm có cạnh học đồng thời thành một “siêu học phần” rồi bỏ mất các cạnh tiên quyết bên trong. Việc thu gọn chỉ hợp lệ nếu vẫn bảo toàn điều kiện thời gian và các nhánh thay thế.

Nếu người học đã được công nhận B hợp lệ, tình huống cá nhân có thể khác. Kết luận phải tách giữa “mạng có rủi ro cho đầu vào mới” và “sinh viên này có thể học A”.

## 5. Quy trình kiểm tra từ danh mục đến kết luận

### Bước 1: Chụp đúng phiên bản dữ liệu

Tạo một bộ dữ liệu nhất quán để kiểm tra, bao gồm chương trình, điều kiện, chính sách và ánh xạ liên quan. Mỗi lần chạy cần có mã phiên bản hoặc dấu hiệu nhận diện bản dữ liệu.

Nếu một điều kiện đang bị sửa giữa lúc đọc và lúc công bố, kết quả chạy trên bản cũ không thể dùng để xác nhận bản mới. Khi lưu hoặc công bố phải kiểm tra lại rằng phiên bản được kiểm tra chính là phiên bản sắp áp dụng.

### Bước 2: Kiểm tra tính hợp lệ trước khi tìm vòng

Phát hiện riêng:

- Tham chiếu học phần không tồn tại hoặc không chọn được phiên bản áp dụng.
- Thiếu biểu thức điều kiện, sai toán tử hoặc sai ngưỡng.
- Điều kiện tham chiếu nhánh chương trình không áp dụng.
- Ánh xạ tương đương hết hiệu lực, sai phạm vi hoặc không rõ chiều.
- Chính sách chưa xác định, xung đột phiên bản hoặc có điều kiện ngoài hệ thống chưa được xác minh.

Một tham chiếu không giải được phải được báo là **dữ liệu chưa hợp lệ hoặc chưa đủ thông tin**, không giả định nó không có tiên quyết. Nếu làm vậy, công cụ có thể tạo ra một đường thoát giả.

### Bước 3: Tạo các góc nhìn phụ thuộc

Ít nhất cần giữ:

1. Biểu thức gốc của mỗi học phần, gồm AND/OR và loại điều kiện.
2. Mạng tham chiếu tiên quyết để tìm vùng có vòng.
3. Quan hệ học đồng thời để kiểm tra nhóm đăng ký.
4. Các nguồn kết quả bên ngoài được phép dùng, chẳng hạn tín chỉ được công nhận.

Mỗi cạnh hoặc điều kiện nên truy ngược được về bản ghi nguồn: học phần đích, học phần được yêu cầu, loại quan hệ, nhánh biểu thức, chương trình và phiên bản. Không chỉ giữ cặp mã A–B rồi mất nguồn gốc.

### Bước 4: Tìm và diễn giải các cụm có vòng

Có thể dùng:

- **DFS với trạng thái đang duyệt** để tìm một đường vòng cụ thể.
- **Thành phần liên thông mạnh** để tìm các cụm mà mỗi nút có đường đi tới các nút còn lại, thuận tiện khi cần báo cáo nhiều vòng liên quan.

Một thành phần liên thông mạnh có từ hai nút trở lên chứa vòng. Một thành phần chỉ có một nút chỉ là vòng nếu có cạnh tự quay về nút đó.

Đây là kết luận về cấu trúc đồ thị được dựng, chưa phải kết luận cuối cùng về khả năng hoàn thành chương trình có OR, học đồng thời hay tín chỉ công nhận.

### Bước 5: Đánh giá khả năng đi vào và thoát khỏi cụm

Với mỗi cụm nghi vấn, trả lời:

- Những điều kiện nào là bắt buộc và phải đạt trước?
- Có lựa chọn thay thế hợp lệ ngoài cụm không?
- Đường thay thế đó có tự bị khóa bởi cụm hay điều kiện khác không?
- Có thể lập một nhóm học cùng kỳ mà vẫn thỏa tiên quyết từ trước không?
- Kết luận áp dụng cho sinh viên mới hay một người đã có kết quả?
- Cần giả định gì về việc mở lớp, lịch và sức chứa?

Một nhánh đi ra ngoài cụm không tự động là đường thoát. Phải lần theo nhánh đó đến điểm bắt đầu có thể đạt được và kiểm tra đúng biểu thức.

### Bước 6: Kết luận, xử lý và kiểm tra lại

Báo cáo phải đưa ra một trong các kết luận rõ ràng, chẳng hạn:

| Kết luận | Ý nghĩa |
|---|---|
| Vòng tiên quyết chặn lộ trình đã được chứng minh | Không có điểm bắt đầu trong phạm vi và giả định đã xét |
| Có vòng cấu trúc nhưng có đường thoát | Kèm lộ trình hoặc tập lựa chọn làm chứng cứ |
| Nhóm học đồng thời hợp lệ về điều kiện | Vẫn cần xét lớp, lịch, tín chỉ và suất theo kỳ |
| Chưa thể kết luận | Thiếu hoặc mâu thuẫn dữ liệu có ảnh hưởng |
| Không phát hiện vòng trong mạng đã kiểm tra | Không đồng nghĩa chương trình hoàn toàn khả thi |

Người có thẩm quyền học thuật quyết định sửa điều kiện nào. Sau sửa phải chạy lại trên toàn phạm vi bị ảnh hưởng, không chỉ kiểm tra hai đầu của cạnh vừa đổi.

### Sơ đồ kiểm soát một lần kiểm tra

```mermaid
flowchart TD
    S["Chọn cơ sở, khóa, chương trình và chính sách"] --> V["Chụp bản dữ liệu nhất quán"]
    V --> D{"Dữ liệu đủ và hợp lệ?"}
    D -->|Không| X["Trả lỗi dữ liệu và nguồn cần bổ sung"]
    D -->|Có| G["Dựng mạng và giữ biểu thức điều kiện"]
    G --> C["Tìm cụm có vòng và đường chứng cứ"]
    C --> M["Kiểm chứng loại quan hệ, nhánh thoát và đầu vào"]
    M --> R["Lập kết luận kèm giới hạn và đơn vị xử lý"]
    R --> A{"Có sửa điều kiện được phê duyệt?"}
    A -->|Có| V
    A -->|Không| E["Lưu kết quả gắn đúng phiên bản"]
    X --> V
```

Mũi tên trong sơ đồ này biểu diễn luồng xử lý, không phải chiều “học A đòi hỏi B” của mạng học phần. Nhánh dữ liệu thiếu không được đi tắt tới kết luận không có vòng; kết quả chỉ được lưu để dùng cho đúng bản đã kiểm tra.

## 6. Hai tầng thuật toán và giới hạn kết luận

### 6.1. Tầng cấu trúc: tìm đường vòng bằng DFS

Mã giả dưới đây giả định đang xét một mạng tham chiếu đã xác định phạm vi. Nó minh họa cách tìm chứng cứ vòng, không tự giải AND/OR.

```text
trangThai[v] = CHUA_DUYET với mọi v
nganXep = []

duyet(v):
    trangThai[v] = DANG_DUYET
    đưa v vào nganXep

    với mỗi cạnh v -> u:
        nếu trangThai[u] == CHUA_DUYET:
            duyet(u)
        ngược lại nếu trangThai[u] == DANG_DUYET:
            báo đường từ u đến v trên nganXep, rồi quay lại u
            kèm các điều kiện nguồn của từng cạnh

    bỏ v khỏi nganXep
    trangThai[v] = DA_XONG

với mỗi nút v:
    nếu trangThai[v] == CHUA_DUYET:
        duyet(v)
```

Cạnh đi đến một nút đã duyệt xong không đủ để kết luận có vòng. Ví dụ A → C và B → C chỉ là hai học phần cùng yêu cầu C.

Với danh sách kề, DFS hoặc thuật toán thành phần liên thông mạnh có thể chạy theo O(V + E), trong đó V là số nút và E là số cạnh của mạng đang xét. Không vì vậy mà toàn bộ bài toán chọn nhánh, nhóm đồng thời và xếp lịch cũng có cùng độ phức tạp.

Nếu mạng chỉ gồm các tiên quyết bắt buộc, không có ngoại lệ và không có vòng, có thể tìm thứ tự học đáp ứng quan hệ trước–sau. Với chiều A → B của bài này, phải xuất B trước A. Thứ tự đó vẫn chưa bảo đảm có lớp được mở, lịch phù hợp hay đủ suất.

### 6.2. Tầng ngữ nghĩa: tìm tập có thể đạt được

Với **mô hình chỉ có điều kiện tiên quyết dương**, gồm “đạt”, AND, OR hoặc ít nhất k học phần, có thể kiểm tra khả năng bắt đầu bằng phép mở rộng tập:

```text
D0 = tập học phần đã được thỏa hợp lệ ở trạng thái đầu vào

Lặp theo từng bước học giả định:
    Moi = các học phần có biểu thức tiên quyết đúng khi xét D
    nếu Moi không có phần tử mới:
        dừng
    D = D hợp Moi
```

Mỗi bước phải đánh giá trên D đã có **trước bước đó**. Không dùng A vừa được thêm trong cùng bước để thỏa tiên quyết “đạt từ trước” cho B rồi tuyên bố hai học phần học cùng kỳ.

Với A cần B HOẶC C; B cần A; C không có tiên quyết và D0 rỗng:

| Bước | Học phần mới có thể học và đạt | Tập sau bước |
|---|---|---|
| 1 | C | {C} |
| 2 | A | {C, A} |
| 3 | B | {C, A, B} |

Với A cần B VÀ C; B cần A; C không có tiên quyết, phép mở rộng dừng ở {C}. A và B vẫn bị chặn.

Các giả định của phép kiểm tra này phải được nêu rõ:

- Học phần được phép chọn và kết quả đạt giả định được tạo sau mỗi bước.
- Không xét giới hạn mở lớp, tín chỉ tối đa, lịch, suất và thời hạn hoàn thành.
- Không coi một lần thi chưa có kết quả hợp lệ là thành viên D0.
- Chỉ dùng điều kiện có tính chất “đã thỏa thì vẫn thỏa” trong mô hình đang xét.

Vì vậy, phép mở rộng tạo **chứng cứ khả năng đạt về mặt tiên quyết**, không phải lịch đào tạo đã được cam kết. Nếu có điều kiện hết hạn, yêu cầu đúng cùng kỳ hoặc ràng buộc loại trừ, phải dùng mô hình phong phú hơn.

Các học phần còn lại sau khi dừng chưa chắc đều nằm trên vòng: một học phần có thể chỉ bị chặn gián tiếp bởi vòng khác. Cũng có thể nó thiếu chứng chỉ hoặc điều kiện ngoài hệ thống. Phải dùng kết quả cấu trúc và lý do chưa thỏa để phân loại nguyên nhân.

### 6.3. Đánh giá một kế hoạch học đồng thời

Gọi D là kết quả đã thỏa từ trước và B là tập học phần định học cùng kỳ. Một kế hoạch ứng viên phải thỏa:

- Tiên quyết nghiêm ngặt của mỗi học phần trong B được xét từ D.
- Điều kiện cho phép học đồng thời được xét từ D và các đăng ký trong B theo chính sách.
- Những điều kiện khác được xét ở đúng mốc.
- Mỗi học phần trong B có lớp học phần hợp lệ, lịch và suất được xử lý nhất quán.

Chỉ sau khi nhóm có thể được học và đạt mới bổ sung kết quả vào bước sau. Không đưa B vào D trước để hợp thức hóa một vòng tiên quyết nghiêm ngặt.

Việc tìm B có thể đòi hỏi chọn nhánh hoặc giải nhiều ràng buộc. Có thể dùng cụm liên thông để giới hạn vùng phân tích, nhưng không được coi thành phần liên thông mạnh là lời giải nghiệp vụ sẵn có.

## 7. Tín chỉ công nhận, học lại và phúc khảo ảnh hưởng thế nào?

### 7.1. Tín chỉ công nhận là dữ kiện có phạm vi

Giả sử A cần B từ trước và B cần A từ trước. Sinh viên S có quyết định công nhận B hợp lệ cho CT-2026.2:

- Khi xét riêng S, B có thể được đưa vào tập kết quả ban đầu theo QCHV-MH-2026.1, từ đó A được mở.
- Khi kiểm tra tính đúng của chương trình cho đầu vào mới, không được mặc định mọi sinh viên đều có quyết định này.
- Báo cáo vẫn giữ cảnh báo vòng của danh mục, đồng thời ghi rõ điều kiện cá nhân giúp S không bị khóa.

Cần kiểm tra quyết định có hiệu lực, được áp dụng cho chương trình nào, thỏa yêu cầu nào và có giới hạn hay không. Một học phần được công nhận để tích lũy tín chỉ chưa chắc đồng thời thỏa mọi điều kiện tiên quyết nếu chính sách phân biệt hai mục đích.

Không suy tính bắc cầu của thay thế chỉ từ A thay B và B thay C. Chỉ dùng chuỗi thay thế nếu chính sách xác nhận cho phép. Nếu cơ sở đào tạo công nhận một quan hệ tương đương thực sự, phải xác định rõ phạm vi và cách sử dụng quan hệ đó.

### 7.2. Học lại không tạo học phần mới trong mạng

Sinh viên có ba lần đăng ký cùng một học phần vẫn không tạo ra ba học phần khác nhau trong danh mục. Bộ xét kết quả cần xác định lần hoặc kết quả nào được sử dụng theo chính sách, ví dụ cách xử lý lần đạt, lần cải thiện hoặc lần bị hủy.

Không lấy một lần đăng ký cũ làm bằng chứng đã đạt. Cũng không tự cho rằng một kết quả không đạt mới nhất luôn xóa kết quả đạt trước đó; đó là quy tắc phải được cơ sở đào tạo xác nhận.

Nếu một học phần có vòng trong bản danh mục hiện tại nhưng người học đã đạt theo bản cũ, cần giải quyết theo chương trình và quy định chuyển tiếp của người học, không “sửa lịch sử” theo điều kiện mới.

### 7.3. Phúc khảo làm thay đổi dữ kiện kết quả, không tự sửa mạng

Giả sử B đang có kết quả không đạt và được phúc khảo. Với giả định của ví dụ, khi chưa có kết quả điều chỉnh hợp lệ, không đưa B vào tập đã đạt.

Sau quyết định điều chỉnh:

1. Xác định thời điểm kết quả mới được dùng để xét điều kiện.
2. Tính lại các điều kiện phụ thuộc vào B.
3. Xác định các lần đăng ký hoặc vị trí danh sách chờ cần được xét lại theo chính sách.
4. Lưu dấu vết kết quả và quyết định đã dùng.

Kết quả đổi từ không đạt sang đạt có thể giúp một sinh viên đi vào cụm phụ thuộc. Nó không xóa cạnh trong danh mục và không chứng minh vòng danh mục đã hết.

## 8. Đưa kết quả kiểm tra vào quản trị danh mục và đăng ký

### 8.1. Những thời điểm cần kiểm tra

- Khi tạo hoặc sửa điều kiện học phần.
- Khi thay phiên bản chương trình, thêm nhánh tự chọn hoặc thay thế học phần.
- Trước khi công bố chương trình áp dụng cho khóa.
- Khi thay đổi chính sách có ảnh hưởng đến cách thỏa điều kiện.
- Khi chuyển đổi dữ liệu từ hệ thống cũ.
- Khi có kết quả hoặc quyết định cá nhân làm thay đổi khả năng đăng ký, trong phạm vi người học liên quan.

Kiểm tra sớm khi nhập giúp người biên soạn sửa nhanh. Kiểm tra lại trước công bố bảo đảm các thay đổi đồng thời không tạo vòng mới mà từng lần sửa riêng lẻ chưa nhìn thấy.

### 8.2. Một thay đổi có thể tạo vòng gián tiếp

Bản hiện tại:

```text
A → B
B → C
C: không có tiên quyết
```

Đề xuất thêm C → A. Chỉ kiểm tra điều kiện của C về cú pháp sẽ không thấy vấn đề; cần lần theo A → B → C để phát hiện vòng.

Ngược lại, xóa một nhánh OR có thể làm mất đường thoát dù không thêm cạnh nào:

```text
Trước: A cần B HOẶC C; B cần A; C không có tiên quyết
Sau:   A chỉ cần B;       B cần A
```

Vì vậy, không chỉ kích hoạt kiểm tra khi “thêm cạnh”; sửa toán tử, ngưỡng, phiên bản áp dụng và hiệu lực thay thế cũng có thể làm đổi kết luận.

### 8.3. Chính sách xử lý cảnh báo phải có thẩm quyền

Có thể đề xuất cho Minh Hòa một cơ chế kiểm soát bản nháp như sau; đây không phải quy định áp dụng chung:

| Loại phát hiện | Cách xử lý bản nháp đề xuất |
|---|---|
| Tự phụ thuộc tiên quyết hoặc vòng bắt buộc đã chứng minh chặn lộ trình | Chặn công bố, chuyển đơn vị chuyên môn sửa |
| Vòng cấu trúc có đường thoát hợp lệ | Lưu cảnh báo và chứng cứ, xét theo quy định phê duyệt của trường |
| Nhóm học đồng thời | Xác nhận ý nghĩa quan hệ, kiểm tra kế hoạch mở lớp |
| Dữ liệu thiếu hoặc mâu thuẫn ảnh hưởng kết luận | Không xác nhận “đã qua kiểm tra”, yêu cầu hoàn thiện dữ liệu |
| Không có vòng | Cho qua riêng cổng kiểm tra vòng, không bỏ các cổng kiểm tra khác |

Công cụ không tự hạ điều kiện tiên quyết xuống học đồng thời, tự miễn học phần hay tự mở nhánh thay thế. Những thay đổi đó tác động đến chuẩn đầu ra, tiến độ và trách nhiệm học thuật.

### 8.4. Liên hệ với đăng ký, danh sách chờ và suất cuối

Kiểm tra danh mục trả lời “mạng điều kiện có hợp lý không”. Kiểm tra đăng ký còn phải trả lời “sinh viên này được vào lớp này ở thời điểm này không”.

Khi đưa sinh viên từ danh sách chờ vào lớp, cần xét lại dữ liệu hiện hành theo chính sách: kết quả, công nhận tín chỉ, quan hệ đồng thời, trùng lịch, tải học và suất còn lại. Không dựa duy nhất vào kết luận đủ điều kiện ở lúc vào danh sách chờ.

Nếu đăng ký nhóm đồng thời được cho phép, hệ thống phải xác định rõ xử lý nguyên nhóm hay có trạng thái tạm giữ. Không để tranh suất cuối làm một sinh viên bị xác nhận LT1 nhưng mất TH1 trong khi LT1 bắt buộc có TH1 cùng kỳ.

Vòng phụ thuộc học phần khác với vòng chờ giữ suất trong xử lý đồng thời. Hai hiện tượng có thể cùng làm đăng ký thất bại nhưng nguyên nhân, chứng cứ và cách xử lý khác nhau.

## 9. Báo cáo phát hiện đủ để xử lý

Một báo cáo hữu ích nên có:

| Thông tin | Ví dụ |
|---|---|
| Phạm vi | MH / CNTT-K2026 / CT-2026.2 / QCHV-MH-2026.1 |
| Bản dữ liệu | Mã bản nháp hoặc phiên bản đã kiểm tra |
| Loại kiểm tra | Danh mục cho đầu vào mới, không giả định công nhận tín chỉ |
| Mã phát hiện | CYCLE-CT-01 |
| Đường vòng | NMLT → GT → CTDL → NMLT |
| Chứng cứ từng bước | Điều kiện nguồn và loại quan hệ của từng cạnh |
| Ngữ nghĩa | Cả ba đều bắt buộc đạt từ trước |
| Ảnh hưởng | Không có điểm bắt đầu cho ba học phần; học phần phụ thuộc phía sau cần được rà soát |
| Kết luận | Chặn lộ trình trong mô hình tiên quyết đã xét |
| Đơn vị xử lý | Đơn vị phụ trách chương trình hoặc hội đồng có thẩm quyền |
| Trạng thái | Chưa xử lý, đã sửa chờ kiểm tra lại, hoặc đã xác nhận |
| Giới hạn | Chưa xét lịch mở lớp, sức chứa và các quy định ngoài phạm vi |

Với vòng có OR, bổ sung chứng cứ đường thoát: học phần bắt đầu, nhánh được chọn, trình tự và phiên bản cho phép. Với nhóm học đồng thời, bổ sung giả định và kết quả kiểm tra kế hoạch cùng kỳ.

Không chỉ xuất ảnh một vòng bất kỳ nếu có nhiều cụm độc lập. Cần báo đầy đủ phạm vi phát hiện; có thể liệt kê cụm và một số đường minh họa thay vì cố liệt kê mọi đường vòng có thể có.

## Sản phẩm mẫu: Hồ sơ kiểm tra và sửa một vòng tiên quyết

### Bối cảnh và đầu vào

Đơn vị quản lý CT-2026.2 của Minh Hòa chuẩn bị rà soát bản nháp **D7** cho CNTT-K2026 theo QCHV-MH-2026.1. Chế độ kiểm tra là sinh viên đầu vào mới, tập kết quả ban đầu rỗng, chưa có công nhận tín chỉ. Ba học phần sau đều thuộc đúng phiên bản chương trình; chỉ xét tiên quyết nghiêm ngặt, bỏ qua điều kiện khác để kiểm chứng riêng mạng này.

| Mã điều kiện nguồn | Học phần được xét | Biểu thức trong D7 |
|---|---|---|
| R01 | NMLT | PASSED(GT) |
| R02 | CTDL | PASSED(NMLT) |
| R03 | GT | PASSED(CTDL) |

Quy tắc xử lý bản nháp được đề xuất trong mục 8.3 được đơn vị có thẩm quyền chấp thuận cho **tình huống giả định này**: vòng bắt buộc đã chứng minh chặn lộ trình phải được xử lý trước khi qua cổng kiểm tra vòng. Công cụ chỉ phát hiện và kiểm chứng, không được tự xóa R03.

### Đầu ra hoàn chỉnh và luồng xử lý

1. Chụp D7; kiểm tra cả ba mã học phần, phiên bản và biểu thức đều giải được. Tạo ba cạnh có truy vết R01–R03.
2. Tìm cụm {NMLT, GT, CTDL}, lấy chứng cứ NMLT → GT → CTDL → NMLT. Từ tập rỗng, không có học phần mới có thể đạt ở bước đầu nên cả cụm bị chặn.
3. Lập hồ sơ **CYCLE-CT-01** dưới đây và gửi vào quy trình xử lý nội bộ đã được cơ sở đào tạo xác định. Không coi tăng sức chứa là biện pháp sửa mạng.
4. Trong giả định của ca này, đơn vị chuyên môn xác minh **GT phải là học phần đầu vào không có tiên quyết**, phê duyệt sửa R03 và tạo bản nháp **D8**. Đây là quyết định học thuật của đơn vị, không phải quy tắc suy ra từ thuật toán.
5. Chạy lại toàn mạng của phạm vi bị ảnh hưởng trên D8. Với ba học phần trong ca, lần lượt có thể đạt GT, rồi NMLT, rồi CTDL. Đóng phát hiện cho D8 bằng chứng cứ mới, giữ lịch sử D7; không dùng kết quả này thay các cổng lịch, suất hoặc phê duyệt công bố.

| Trường hồ sơ | Giá trị đầu ra |
|---|---|
| Mã và phạm vi | CYCLE-CT-01 / MH / CNTT-K2026 / CT-2026.2 / QCHV-MH-2026.1 |
| Bản phát hiện | D7; đầu vào mới; không có kết quả cá nhân |
| Cụm và chứng cứ | {NMLT, GT, CTDL}; NMLT → GT qua R01; GT → CTDL qua R03; CTDL → NMLT qua R02 |
| Kết luận D7 | Vòng tiên quyết bắt buộc chặn cả ba học phần; không có điểm bắt đầu trong mô hình đã xét |
| Đơn vị chịu trách nhiệm | Đơn vị chuyên môn phụ trách CT-2026.2; công cụ không tự phê duyệt sửa |
| Thay đổi đã phê duyệt trong ca | D8 bỏ tiên quyết của GT theo quyết định học thuật; R01, R02 giữ nguyên |
| Chứng cứ D8 | Tập sau từng bước: {GT}; {GT, NMLT}; {GT, NMLT, CTDL}; không còn vòng trong mạng ba học phần |
| Trạng thái phát hiện | D7: lưu lịch sử phát hiện; D8: đã xử lý và kiểm chứng lại |
| Giới hạn | Chỉ xác nhận mạng ba học phần trong ca; phạm vi thực tế lớn hơn phải được chạy lại đầy đủ; chưa xác nhận mở lớp hoặc đăng ký |

**Bảng quyết định tại cổng kiểm tra vòng:**

| Điều kiện kiểm tra | Kết quả cổng | Hành động tiếp theo |
|---|---|---|
| Tham chiếu hoặc chính sách chưa giải được | Chưa thể kết luận | Bổ sung dữ liệu, không ghi nhận đạt cổng |
| Dữ liệu hợp lệ, D7 có vòng bắt buộc và không có đầu vào | Không đạt | Giữ CYCLE-CT-01 mở, chờ quyết định học thuật |
| D8 đã sửa có thẩm quyền, kiểm tra lại đúng D8 và có chứng cứ | Đạt riêng cổng vòng của phạm vi đã kiểm | Lưu chứng cứ, chuyển các cổng kiểm tra khác |
| Kết quả gắn D7 nhưng bản đang xét đã đổi sang D8 | Kết quả cũ không dùng được | Kiểm tra lại D8, không sao chép nhãn đạt/không đạt |

**Tiêu chí nghiệm thu Given–When–Then:**

- **AC1:** Given D7 và đầu vào rỗng, When kiểm tra mạng, Then trả đúng cụm ba học phần, ba mã điều kiện và kết luận chặn lộ trình; không chỉ trả một thông báo lỗi chung.
- **AC2:** Given quyết định sửa đã được phê duyệt và D8 có GT không tiên quyết, When kiểm tra lại, Then đưa ra chứng cứ GT → NMLT → CTDL theo **thứ tự học**, khác chiều cạnh phụ thuộc, và gắn kết quả với D8.
- **AC3:** Given một sinh viên có công nhận GT hợp lệ trong D7, When xét riêng sinh viên đó, Then có thể dùng GT làm đầu vào theo chính sách nhưng không đóng phát hiện danh mục D7 cho đầu vào mới.
- **AC4:** Given bản dữ liệu thay đổi sau khi bắt đầu kiểm tra, When hệ thống định dùng kết quả cho cổng kiểm tra, Then từ chối dùng kết quả khác phiên bản và yêu cầu kiểm tra lại; không xác nhận bản chưa được kiểm.

### Vì sao chọn thiết kế này?

1. **Hai tầng chứng cứ:** Đường vòng chỉ vùng lỗi; tập có thể đạt được chứng minh tác động trước–sau. Cách này vẫn dùng được khi các bài toán sau thêm OR, thay vì mặc định mọi vòng đều khóa học.
2. **Truy vết nguồn và thẩm quyền:** R01–R03 giúp xác minh chính xác điều kiện; quyết định sửa GT được tách khỏi công cụ phát hiện để không biến một thao tác kỹ thuật thành thay đổi chuẩn học thuật.
3. **Kết quả gắn bản dữ liệu:** D7 và D8 có kết luận riêng, tránh dùng lần kiểm tra cũ cho bản sửa mới. Ngoại lệ thay đổi giữa lúc kiểm tra và sử dụng được AC4 chặn rõ ràng.
4. **Tách danh mục và cá nhân:** AC3 giữ công nhận tín chỉ đúng phạm vi người học. Việc một người có đường vào không hợp thức hóa danh mục cho cả khóa.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Thấy A → B → A là chặn mọi sinh viên | Làm phẳng OR thành nghĩa vụ, mất đường thoát hợp lệ | Sai: A cần B OR C nhưng bắt buộc B. Đúng: giữ ANY và kiểm chứng C có thể đạt trong đúng chương trình trước khi kết luận |
| Trộn điều kiện CT-2026.2 với khóa cũ vì cùng mã học phần | Tạo vòng giả hoặc bỏ sót vòng thật do chọn sai phiên bản | Sai: lấy bản mới nhất toàn trường. Đúng: khóa phạm vi cơ sở, khóa, chương trình, chính sách và chọn bản có hiệu lực cho phạm vi đó |
| Gặp cạnh tới nút đã duyệt là báo vòng | Nhầm nút đang duyệt với nút đã hoàn tất; hai nhánh cùng đòi C bị báo sai | Chỉ dùng cạnh tới nút DANG_DUYET trên ngăn xếp làm chứng cứ DFS; kiểm thử A → C và B → C không thành vòng |
| Gộp A và B học cùng kỳ dù A phải đạt B từ trước | Mất ràng buộc thời gian khi thu gọn nhóm học đồng thời | Giữ điều kiện đạt trước xét trên D, điều kiện đồng thời xét riêng trên D và nhóm đăng ký; nếu A vẫn cần B trước thì cặp không giải được vòng |
| Lấy lần đăng ký học lại hoặc lần thi đang phúc khảo làm kết quả đạt | Dùng sai đối tượng dữ liệu làm đầu vào, tạo đường thoát cá nhân giả | Chỉ đưa kết quả hoặc quyết định có hiệu lực vào D; tra quy tắc chọn kết quả học lại và mốc dùng điểm phúc khảo của QCHV đang áp dụng |
| Đóng cảnh báo vì đã kiểm bản cũ hoặc vì có lớp còn chỗ | Nhầm phiên bản hoặc nhầm cổng kiểm tra, có thể công nhận bản chưa kiểm và bỏ qua tranh suất | Kiểm tra lại đúng bản trước sử dụng; sau cổng vòng vẫn kiểm lịch, giữ suất và xác nhận nguyên nhóm theo chính sách, xét lại điều kiện khi rời danh sách chờ |

## Bài thực hành

### Đề bài

Dùng đúng phạm vi giả định MH / CNTT-K2026 / CT-2026.2 / QCHV-MH-2026.1. Các ca dưới đây độc lập, không cộng dồn dữ liệu.

**Bài 1 — Tiên quyết bắt buộc**

- P cần đạt Q từ trước.
- Q cần đạt R từ trước.
- R cần đạt P từ trước.
- Sinh viên đầu vào chưa đạt học phần nào.

Hãy xác định đường vòng, kết luận về điểm bắt đầu và một biện pháp không thể giải quyết nguyên nhân.

**Bài 2 — Hai biểu thức gần giống nhau**

- B cần đạt A từ trước.
- C không có tiên quyết.
- Bản X: A cần đạt B HOẶC C.
- Bản Y: A cần đạt B VÀ C.
- C hợp lệ trong chương trình đang xét; bỏ qua lịch, suất và giới hạn tải học.

Hãy đối chiếu kết luận và đưa ra chứng cứ.

**Bài 3 — Nhóm học đồng thời**

- L cần đã đạt T hoặc đăng ký T cùng kỳ.
- T cần đã đạt L hoặc đăng ký L cùng kỳ.
- Chính sách cho phép nhóm này; sinh viên chưa đạt L, T.
- Có lớp L01 và T01 không trùng lịch; T01 chỉ còn một suất.
- Hai sinh viên cùng xin đăng ký cặp; cả hai hiện đủ các điều kiện còn lại.

Hãy phân biệt kết luận về mạng điều kiện và kết luận về đăng ký thực tế.

Đầu ra gồm hai kết luận riêng và ba bước xử lý suất cuối, xác nhận cặp lớp, đưa người còn lại vào quy trình danh sách chờ. Không tự đặt thứ tự ưu tiên khi đề chưa cho chính sách phân xử.

**Bài 4 — Kết quả cá nhân và hồ sơ tổng hợp**

- A cần đạt B từ trước; B cần đạt A từ trước.
- S1 có quyết định công nhận B đã có hiệu lực, dùng được để thỏa tiên quyết trong chương trình này.
- S2 đang phúc khảo B; chưa có kết quả điều chỉnh hợp lệ và chưa có kết quả đạt B.
- Không có ngoại lệ hoặc nhánh thay thế khác.

Hãy xác định khả năng học A của từng người và liệu cảnh báo danh mục có được đóng hay không.

Đầu ra gồm bảng cho S1, S2 với các cột: dữ kiện hợp lệ dùng làm đầu vào, điều kiện B của A đã thỏa chưa, kết luận về khả năng đăng ký A, tác động lên cảnh báo danh mục. Viết thêm hai tiêu chí Given–When–Then: một cho S2 đang phúc khảo, một để ngăn đóng cảnh báo toàn khóa chỉ vì S1 có công nhận tín chỉ.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1:** P → Q → R → P là vòng tiên quyết bắt buộc; không có điểm bắt đầu. Mở thêm lớp hoặc tăng sức chứa không giải quyết phụ thuộc trước–sau. Cần đơn vị có thẩm quyền xác minh và sửa điều kiện theo thiết kế chương trình, không tự xóa tùy ý.

**Bài 2:** Cả hai bản đều có vòng trên mạng tham chiếu làm phẳng. Bản X có lộ trình C, rồi A, rồi B. Bản Y chỉ mở được C; A vẫn chờ B và B vẫn chờ A. Không thể dùng cùng kết luận cho AND và OR.

**Bài 3:** Nhóm {L, T} có thể hợp lệ về điều kiện đồng thời. Chưa thể xác nhận cả hai sinh viên đăng ký thành công vì T01 chỉ còn một suất. Phải phân xử suất và xác nhận nhóm nhất quán theo quy trình, sau đó xử lý người còn lại theo chính sách danh sách chờ. Không gọi tình huống thiếu suất này là vòng tiên quyết.

Ba bước đề xuất: (1) xét lại điều kiện hiện hành và phân xử suất T01 theo chính sách đã được xác định; (2) chỉ xác nhận cặp L01–T01 khi bảo đảm điều kiện, lịch và suất cho cả cặp, không để một nửa được xác nhận ngoài ý muốn; (3) xử lý yêu cầu không thắng suất theo quy trình chờ, rồi xét lại khi có thể tiếp nhận. Không đủ dữ kiện để nêu sinh viên nào thắng hoặc tự xác lập ưu tiên.

**Bài 4:** S1 có thể thỏa yêu cầu B để học A, sau khi xét các điều kiện đăng ký khác. S2 chưa thỏa yêu cầu B theo dữ kiện và mốc của ví dụ. Cảnh báo danh mục không được đóng chỉ vì S1 có kết quả cá nhân giúp đi qua vòng.

| Sinh viên | Đầu vào hợp lệ liên quan B | B của A đã thỏa? | Khả năng đăng ký A | Cảnh báo danh mục |
|---|---|---|---|---|
| S1 | Quyết định công nhận B có hiệu lực trong chương trình | Có | Có thể qua riêng điều kiện B; phải xét các cổng đăng ký khác | Giữ mở cho đầu vào mới vì mạng A–B chưa sửa |
| S2 | Chưa có kết quả đạt B hay quyết định điều chỉnh hợp lệ | Chưa | Chưa qua điều kiện B theo dữ kiện hiện tại | Giữ mở; đơn phúc khảo không làm đổi mạng |

- Given S2 đang phúc khảo và chưa có kết quả điều chỉnh hợp lệ, When xét điều kiện A, Then không dùng B như kết quả đã đạt; lý do là trạng thái yêu cầu phúc khảo chưa phải kết quả học phần.
- Given S1 có công nhận B hợp lệ, When đánh giá điều kiện cá nhân rồi lập báo cáo danh mục, Then tách hai kết luận và không đóng vòng A–B cho cả khóa; lý do là quyết định cá nhân không xóa các cạnh tiên quyết.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao DFS phải phân biệt nút đang duyệt và nút đã duyệt xong khi tìm vòng có hướng?
2. Một thành phần liên thông mạnh chỉ có một nút có luôn là vòng không? Cần kiểm tra thêm điều gì?
3. Với chiều A → B là “A đòi hỏi B”, thứ tự học có thể lấy nguyên thứ tự nút xuất ra từ một hàm sắp xếp bất kỳ không? Vì sao?
4. Vì sao một tham chiếu học phần không giải được không thể coi là học phần không có tiên quyết?
5. Khi điều kiện có thời hạn hiệu lực hoặc bắt buộc đúng cùng kỳ, vì sao phép mở rộng tập đã đạt đơn giản chưa đủ?
6. Một lần học lại tạo ra đối tượng mới nào và không tạo đối tượng mới nào trong mạng danh mục? Tại sao điều này quan trọng với việc đếm học phần đã thỏa?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Nút đang duyệt nằm trên đường đi hiện tại, nên cạnh quay về nó khép một đường có hướng. Nút đã xong không nhất thiết là tổ tiên trên đường hiện tại; báo vòng khi gặp nó có thể nhầm hai nhánh cùng phụ thuộc một học phần.
2. Không. Thành phần một nút chỉ chứa vòng nếu có cạnh tự phụ thuộc; chỉ thuộc một thành phần liên thông mạnh không đủ chứng minh lỗi.
3. Không. Phải kiểm tra quy ước của thuật toán và chiều cạnh: B phải được học trước A. Thứ tự học là quan hệ trước–sau về thời gian, không phải việc sao chép thứ tự duyệt.
4. Đây là dữ liệu thiếu hoặc không đúng phạm vi, chưa biết điều kiện thực sự của nó. Coi như không có tiên quyết sẽ tạo điểm bắt đầu giả và có thể bỏ sót vòng chặn lộ trình.
5. Phép mở rộng giả định điều kiện đã thỏa không mất hiệu lực và kết quả được dùng ở bước sau. Thời hạn hoặc yêu cầu đúng cùng kỳ phụ thuộc thời gian, nên cần thêm mốc và nhóm kế hoạch, không chỉ một tập tích lũy tăng dần.
6. Nó tạo một lần đăng ký mới và có thể có các lần thi, kết quả liên quan; không tạo một học phần mới trong danh mục. Bộ xét phải chọn kết quả theo chính sách, không đếm các lần học cùng học phần thành nhiều yêu cầu độc lập.

</details>

## Checklist nghiệm thu

- [ ] Đã chốt cơ sở đào tạo, chương trình áp dụng cho khóa, nhánh, chính sách và phiên bản dữ liệu.
- [ ] Đã phân biệt học phần, lớp học phần, kỳ học, lần đăng ký và lần thi.
- [ ] Đã giữ đúng AND/OR, ngưỡng chọn và chiều quan hệ.
- [ ] Đã tách tiên quyết đạt từ trước khỏi học trước và học đồng thời.
- [ ] Đã phát hiện tham chiếu thiếu, tự phụ thuộc và các cụm có vòng.
- [ ] Đã kiểm chứng đường thoát thay vì chỉ thấy một cạnh đi ra ngoài cụm.
- [ ] Đã tách tính đúng của danh mục khỏi điều kiện cá nhân và công nhận tín chỉ.
- [ ] Đã nêu rõ ảnh hưởng của học lại, kết quả phúc khảo và thời điểm xét.
- [ ] Đã không coi kiểm tra vòng là kiểm tra xong lịch, suất cuối hoặc danh sách chờ.
- [ ] Đã lưu chứng cứ và kiểm tra lại đúng bản dữ liệu sau sửa.

## Ghi nhớ

**Điểm cốt lõi:** phát hiện chu trình là bước kỹ thuật để tìm vùng nghi vấn; kết luận nghiệp vụ phải dựa vào loại điều kiện, biểu thức lựa chọn, chương trình áp dụng cho khóa và phiên bản chính sách. Một danh mục không có vòng chưa chắc khả thi, và một sơ đồ có vòng chưa chắc khóa mọi lộ trình.

## Tài liệu tham khảo

1. [Princeton University, Algorithms 4th Edition, §4.2 Directed Graphs](https://algs4.cs.princeton.edu/42digraph/). Tra cứu phát hiện chu trình có hướng bằng DFS, thứ tự topo và thành phần liên thông mạnh; đây là cơ sở kỹ thuật, không phải chính sách tiên quyết của cơ sở đào tạo.
2. [European Commission, ECTS Users’ Guide 2015, mục 7.1 Course Catalogue](https://education.ec.europa.eu/sites/default/files/document-library-docs/ects-users-guide_en.pdf). Tra cứu thông tin chương trình và học phần cần công bố, gồm prerequisites và co-requisites; dùng để kiểm tra độ đầy đủ dữ liệu điều kiện, không áp các ngưỡng ECTS vào Minh Hòa.
3. [The University of Western Australia, Handbook 2026, Applicability of student procedures](https://www.handbooks.uwa.edu.au/year2026/student-procedures). Tra cứu ví dụ chính thức về cách một cơ sở đào tạo định nghĩa và xử lý prerequisite, co-requisite, credit và ngoại lệ; phải đọc trong đúng UWA/năm 2026, không coi là quy chế chung hay là QCHV-MH-2026.1.
