# Mô hình hóa các bài toán thực tế bằng loại đồ thị phù hợp

Mô hình hóa bằng đồ thị là chuyển đối tượng, quan hệ và ràng buộc của một bài toán thành đỉnh, cạnh và những thuộc tính tương ứng. Một mô hình tốt giữ lại đúng thông tin ảnh hưởng đến lời giải: hướng đi, danh tính liên kết, chi phí, khả năng sử dụng tài nguyên hoặc trạng thái đã tích lũy.

Việc chọn loại đồ thị đi trước việc chọn thuật toán. Nếu cạnh biểu diễn sai quan hệ hoặc đỉnh thiếu thông tin cần thiết, một thuật toán chạy chính xác trên đồ thị vẫn có thể trả về lời giải sai cho bài toán ban đầu.

## 1. Bắt đầu từ câu hỏi cần trả lời

Cùng một hệ thống có thể tạo nhiều mô hình đồ thị khác nhau.

Ví dụ, với mạng máy tính:

- Muốn biết hai máy có liên lạc được không: xét khả năng đi đến được.
- Muốn tối thiểu số liên kết phải đi qua: xét đường đi ít cạnh nhất.
- Muốn tối thiểu độ trễ: dùng trọng số độ trễ.
- Muốn tối đa lượng truyền: cần dung lượng và các điều kiện dòng chảy.
- Muốn biết điều gì xảy ra khi mất một liên kết: cần giữ danh tính liên kết riêng.

Những câu hỏi này không đồng nhất. Một số nằm trên cùng tập đỉnh và cạnh nhưng dùng thuộc tính hoặc ràng buộc khác nhau.

Trước khi vẽ, hãy viết một câu mô tả mục tiêu, chẳng hạn: “Tìm một tuyến hợp lệ từ s đến t có tổng thời gian nhỏ nhất.” Từ “hợp lệ”, đại lượng “thời gian” và yêu cầu “nhỏ nhất” đều cần được chuyển vào mô hình.

## 2. Xác định đỉnh và ý nghĩa chính xác của cạnh

### 2.1. Đỉnh đại diện cho gì?

Đỉnh có thể đại diện cho:

- Thực thể: người, máy chủ, giao lộ, nhiệm vụ.
- Vị trí: ô lưới, phòng, trạm.
- Trạng thái: vị trí kèm chìa khóa đã có, máy kèm chế độ hoạt động.
- Sự kiện hoặc nhóm: cuộc họp, dự án, lần giao dịch trong một mô hình tham gia.

Một đối tượng có tên giống đối tượng khác chưa chắc cùng một đỉnh. Khi có nhiều loại thực thể, nên dùng danh tính kèm loại, chẳng hạn `worker:1` và `task:1`.

Ngược lại, cùng một đối tượng được ghi ở nhiều nguồn cần có cách nhận diện thống nhất để tránh tạo nhiều đỉnh ngoài ý muốn.

### 2.2. Cạnh biểu diễn quan hệ nào?

Cần mô tả cạnh bằng một mệnh đề có thể kiểm tra. Ví dụ:

\[
(u,v)\in E
\iff
\text{có một tuyến được phép đi trực tiếp từ }u\text{ đến }v.
\]

Hoặc:

\[
\{u,v\}\in E
\iff
\text{hai công việc }u,v\text{ không được dùng cùng một tài nguyên}.
\]

Cạnh trong mô hình thứ nhất biểu diễn khả năng di chuyển; cạnh trong mô hình thứ hai biểu diễn xung đột. Cùng hình vẽ có thể mang ý nghĩa hoàn toàn khác nếu đổi định nghĩa cạnh.

## 3. Những quyết định về loại đồ thị

| Câu hỏi mô hình hóa | Lựa chọn cần xem xét |
|---|---|
| Quan hệ có hai chiều như nhau không? | Vô hướng hoặc có hướng |
| Giữa cùng hai đầu có nhiều liên kết riêng không? | Đồ thị đơn hoặc đa đồ thị |
| Một đối tượng có thể liên hệ với chính nó không? | Có cho phép khuyên không |
| Mỗi liên kết có một đại lượng ảnh hưởng mục tiêu không? | Trọng số và đơn vị của nó |
| Có hai loại đối tượng, cạnh chỉ nối khác loại không? | Đồ thị hai phía |
| Cạnh diễn đạt yêu cầu phải làm trước và không được có vòng phụ thuộc không? | Đồ thị có hướng; kiểm tra điều kiện DAG |
| Một quan hệ gắn đồng thời nhiều hơn hai đối tượng không? | Siêu đồ thị hoặc mô hình có đỉnh sự kiện |
| Khả năng chuyển tiếp phụ thuộc lịch sử đã qua không? | Bổ sung thông tin vào trạng thái đỉnh |

Các thuộc tính có thể kết hợp. Một mạng có thể đồng thời là có hướng, có trọng số và có cạnh song song. Không cần chọn duy nhất một nhãn loại đồ thị cho mọi đặc điểm.

### Hướng cạnh phải được định nghĩa bằng lời

Nếu vẽ \(u\to v\), cần biết đó là “u đi đến v”, “u cần v” hay “u phải xong trước v”. Hai câu cuối có thể dẫn tới hai cách hướng cạnh ngược nhau.

### Số ghi trên cạnh cần có ý nghĩa và đơn vị

Con số 10 có thể là 10 phút, 10 đơn vị chi phí, 10 kết nối song song hoặc dung lượng 10 đơn vị mỗi giây. Chúng không thể được thay thế cho nhau chỉ vì đều là số.

## 4. Ví dụ: mạng đường đi có nhiều tuyến trực tiếp

Giả sử có ba địa điểm A, B, C và các tuyến giả định:

| Mã tuyến | Hướng | Chiều dài | Thời gian |
|---|---|---:|---:|
| \(e_1\) | A→B | 2 km | 8 phút |
| \(e_2\) | A→B | 5 km | 4 phút |
| \(e_3\) | B→C | 3 km | 3 phút |
| \(e_4\) | B→A | 2 km | 6 phút |

Mô hình phù hợp là đồ thị **có hướng**, có thể có **cạnh song song**, và mỗi cạnh mang các thuộc tính chiều dài, thời gian.

- Có hướng vì khả năng đi và thời gian mỗi chiều có thể khác nhau.
- Có cạnh song song vì \(e_1,e_2\) là hai tuyến riêng cùng từ A đến B.
- Cần xác định trọng số theo mục tiêu đang tối ưu.

Từ A đến C:

| Tuyến chọn | Tổng chiều dài | Tổng thời gian |
|---|---:|---:|
| \(e_1,e_3\) | 5 km | 11 phút |
| \(e_2,e_3\) | 8 km | 7 phút |

Đường ngắn nhất theo km và đường nhanh nhất theo phút khác nhau. Nếu chỉ dùng số cạnh, cả hai đều dài hai cạnh và không phân biệt được chất lượng theo hai mục tiêu trên.

Nếu bài toán chỉ quan tâm thời gian nhỏ nhất với mọi tuyến luôn sẵn có, có thể có cách rút gọn các cạnh song song theo thời gian. Nhưng khi còn điều kiện về chiều dài, loại tuyến hoặc thuộc tính khác, việc rút gọn phải được chứng minh vẫn giữ lời giải hợp lệ.

Trong mô hình này, thời gian là số cố định theo giả thiết. Nếu thời gian phụ thuộc thời điểm khởi hành, cần giữ sự phụ thuộc đó bằng mô hình hoặc ràng buộc bổ sung.

## 5. Ví dụ: thứ tự xây dựng và quan hệ phụ thuộc

Có các công việc A, B, C, D:

- B cần kết quả của A.
- C cần kết quả của A.
- D cần kết quả của B và C.

Chọn quy ước cạnh:

\[
u\to v\iff u\text{ phải hoàn thành trước }v.
\]

Mô hình là:

```mermaid
graph LR
    A[A] --> B[B]
    A --> C[C]
    B --> D[D]
    C --> D
```

Hai thứ tự hợp lệ là A, B, C, D và A, C, B, D. Chúng là các thứ tự tôpô của đồ thị có hướng không chu trình, hay DAG.

Không nên mặc nhiên cho rằng dữ liệu phụ thuộc luôn tạo DAG. Cần kiểm tra chu trình. Nếu đồng thời có A phải trước B và B phải trước A, không tồn tại thứ tự tuyến tính thỏa cả hai yêu cầu theo mô hình đã định nghĩa.

Mô hình chỉ quan hệ trước–sau chưa chứa thời lượng, số người thực hiện hoặc số máy dùng chung. Nếu muốn tính thời điểm hoàn thành hoặc lịch sử dụng tài nguyên, cần thêm những thông tin và ràng buộc tương ứng.

## 6. Ví dụ: xung đột tài nguyên và tô màu

Giả sử các công việc đã có khoảng thời gian cố định:

| Công việc | Khoảng thời gian |
|---|---|
| A | \([9{:}00,10{:}00)\) |
| B | \([9{:}30,10{:}30)\) |
| C | \([10{:}00,11{:}00)\) |

Dùng khoảng nửa mở: thời điểm kết thúc không còn bị chiếm. Vì vậy A và C có thể dùng cùng một tài nguyên nếu việc chuyển giao tức thời được phép theo giả thiết.

Tạo một đỉnh cho mỗi công việc; nối hai đỉnh khi hai khoảng thời gian chồng lấn. Đồ thị xung đột có hai cạnh A–B và B–C, không có A–C.

Đây là đồ thị đơn vô hướng:

- Xung đột hai công việc là quan hệ đối xứng.
- Chỉ cần biết có xung đột hay không, không cần nhiều cạnh cho cùng cặp.
- Không cần khuyên vì một công việc không được mô hình hóa là xung đột với chính nó.

Gán tài nguyên tương ứng với tô màu đỉnh: hai đỉnh kề phải khác màu. Có thể gán A, C cùng màu và B màu khác, nên cần hai tài nguyên trong ví dụ.

Kết quả này dựa trên giả thiết tài nguyên cùng loại, mỗi tài nguyên xử lý được một công việc tại một thời điểm, và không có thời gian chuẩn bị giữa các công việc. Nếu có thêm thời gian chuyển đổi, công suất khác nhau hoặc điều kiện nhiều công việc tương tác đồng thời, quan hệ xung đột phải được xây dựng lại hoặc bổ sung ràng buộc.

Tô màu đồ thị xung đột với các khoảng thời gian đã cố định cũng khác bài toán tự chọn thời điểm bắt đầu mọi công việc. Hai bài toán không nên được nhập làm một chỉ vì đều nói về lịch.

## 7. Ví dụ: phân công trên đồ thị hai phía

Có tập người thực hiện \(L=\{u_1,u_2,u_3\}\) và tập nhiệm vụ \(R=\{t_1,t_2,t_3\}\). Cạnh biểu diễn khả năng thực hiện:

\[
u_it_j\in E\iff u_i\text{ đủ điều kiện làm }t_j.
\]

Giả sử:

\[
E=\{u_1t_1,u_1t_2,u_2t_2,u_3t_2,u_3t_3\}.
\]

Đây là đồ thị hai phía vì mỗi cạnh nối một người với một nhiệm vụ. Mỗi phía là một loại đối tượng riêng; cạnh không nối hai người hoặc hai nhiệm vụ trong mô hình này.

Nếu mỗi người nhận nhiều nhất một nhiệm vụ và mỗi nhiệm vụ giao cho nhiều nhất một người, một phương án phân công là một **ghép cặp**: tập cạnh được chọn không chung đầu mút.

Ví dụ, chọn

\[
\{u_1t_1,u_2t_2,u_3t_3\}
\]

giao được cả ba nhiệm vụ.

Cần phân biệt:

- Cạnh của đồ thị nói rằng một phân công **được phép**.
- Cạnh được chọn trong lời giải nói rằng phân công ấy **thực sự được dùng**.

Việc một người có nhiều cạnh kề không có nghĩa họ được giao đồng thời mọi nhiệm vụ đó. Ràng buộc không chung đầu mút thuộc định nghĩa lời giải ghép cặp.

Nếu một người có thể nhận nhiều nhiệm vụ, giới hạn công suất phải được đưa vào mô hình. Nếu mỗi cặp có chi phí khác nhau và cần tối thiểu tổng chi phí, cần giữ trọng số và bài toán tối ưu tương ứng.

## 8. Ví dụ: dung lượng mạng khác với chi phí đường đi

Xét mạng có hướng với nguồn S, nút trung gian B và đích T:

\[
S\to B\text{ có dung lượng }10,
\quad B\to T\text{ có dung lượng }6,
\quad S\to T\text{ có dung lượng }2.
\]

Nếu muốn truyền lượng lớn nhất từ S đến T, cần mô hình **dòng cực đại**:

- Mỗi cạnh có giới hạn dung lượng.
- Lượng đi qua cạnh không vượt giới hạn đó.
- Tại nút trung gian, tổng vào bằng tổng ra.

Có thể truyền 6 đơn vị qua S–B–T và 2 đơn vị trực tiếp, tổng 8. Không thể vượt 8 vì mọi lượng đến T phải qua hai cạnh vào T có tổng dung lượng \(6+2=8\).

Số 10 trên cạnh S→B là giới hạn, không phải chi phí cần cộng để tối thiểu. Chạy thuật toán đường đi ngắn nhất trên những con số này sẽ trả lời một câu hỏi khác.

Một cạnh có thể đồng thời có dung lượng và chi phí, nhưng hai thuộc tính đóng vai trò riêng trong ràng buộc và mục tiêu.

## 9. Khi đỉnh phải là trạng thái, không chỉ là vị trí

Xét một bản đồ có các vị trí S, J, K, D, T:

```mermaid
graph LR
    S[S: bắt đầu] --- J[J: ngã rẽ]
    J --- K[K: chìa khóa]
    J --- D[D: cửa khóa]
    D --- T[T: đích]
```

Muốn đi qua D phải nhặt chìa khóa ở K. Nếu chỉ dùng vị trí làm đỉnh và đánh dấu J đã thăm ngay lần đầu, thuật toán có thể bỏ qua việc quay lại J sau khi có chìa khóa. Nhưng hai lần ở J có khả năng đi tiếp khác nhau.

Trạng thái phù hợp là

\[
(v,b),\qquad b\in\{0,1\},
\]

trong đó \(b=1\) nghĩa là đã có chìa khóa. Cạnh chuyển trạng thái phải cập nhật việc nhặt khóa và kiểm tra điều kiện đi qua cửa.

Một hành trình hợp lệ trong không gian trạng thái là

\[
(S,0)\to(J,0)\to(K,1)\to(J,1)\to(D,1)\to(T,1).
\]

J xuất hiện hai lần về vị trí, nhưng \((J,0)\) và \((J,1)\) là hai đỉnh trạng thái khác nhau. Với mọi bước đi có cùng chi phí, có thể dùng BFS trên đồ thị trạng thái này để tìm số bước nhỏ nhất.

Với \(N\) vị trí và một chìa khóa, có nhiều nhất \(2N\) trạng thái. Với \(k\) loại khóa được lưu bằng tập đã có, cận có thể là \(N2^k\), trước khi loại những trạng thái không thể đạt được.

Nguyên tắc là giữ đủ thông tin để khả năng chuyển tiếp và chi phí tương lai được xác định từ trạng thái hiện tại. Đây là cùng ý tưởng chọn trạng thái đầy đủ trong quy hoạch động và ôtômat.

## 10. Quan hệ nhiều đối tượng và yếu tố thời gian

### 10.1. Một sự kiện có nhiều người tham gia

Giả sử một dự án có đồng thời A, B, C tham gia. Nếu tạo ba cạnh A–B, A–C, B–C, ta giữ được quan hệ từng cặp cùng tham gia, nhưng chưa giữ được thông tin rằng cả ba cạnh đến từ một dự án duy nhất.

Cùng tam giác ấy cũng có thể đến từ ba dự án riêng, mỗi dự án chỉ có hai người. Hai tình huống có cùng đồ thị cặp nhưng khác dữ liệu nhóm.

Nếu cần phân biệt chúng, có thể dùng:

- Siêu đồ thị: một siêu cạnh chứa cả tập người của dự án.
- Đồ thị hai phía người–dự án: tạo thêm đỉnh cho từng dự án và nối người với dự án họ tham gia.

Việc chuyển một quan hệ nhiều ngôi thành các quan hệ từng cặp chỉ phù hợp nếu mục tiêu không cần thông tin đã mất.

### 10.2. Đường đi tĩnh có thể không hợp lệ về thời gian

Giả sử có sự kiện chuyển từ A đến B lúc 10 giờ, và từ B đến C lúc 9 giờ. Gộp mọi sự kiện vào đồ thị tĩnh tạo đường A→B→C, nhưng thứ tự thời gian này không cho phép đi liên tiếp từ A qua B rồi đến C.

Nếu câu hỏi yêu cầu hành trình theo thời gian, cần giữ dấu thời gian và ràng buộc thứ tự, hoặc tạo những đỉnh trạng thái theo thời điểm. Tính liên thông của đồ thị gộp chỉ trả lời câu hỏi sau khi đã bỏ thông tin thời gian.

## 11. Từ mô hình đến nhóm thuật toán phù hợp

| Mục tiêu đã xác định | Cấu trúc hoặc công cụ thường dùng | Điều kiện quan trọng |
|---|---|---|
| Tìm vùng đi đến được | BFS, DFS | Tôn trọng hướng cạnh nếu có |
| Ít bước nhất | BFS | Mọi bước có cùng chi phí |
| Tổng chi phí nhỏ nhất | Thuật toán đường đi ngắn nhất | Chọn thuật toán theo điều kiện trọng số; Dijkstra cần trọng số không âm |
| Thứ tự thực hiện phụ thuộc | Sắp xếp tôpô | Đồ thị có hướng không chu trình |
| Giao một–một giữa hai loại đối tượng | Ghép cặp hai phía | Ràng buộc mỗi đầu mút được dùng nhiều nhất một lần |
| Gán tài nguyên không xung đột | Tô màu đồ thị xung đột | Cạnh phải mã hóa đầy đủ những xung đột cần xét |
| Truyền lượng lớn nhất | Dòng cực đại | Dung lượng và bảo toàn tại đỉnh trung gian |
| Tìm trạng thái đạt mục tiêu | Duyệt đồ thị trạng thái | Trạng thái chứa đủ thông tin ảnh hưởng tương lai |

Nhận diện được bài toán chuẩn không có nghĩa mọi trường hợp đều có thuật toán nhanh giống nhau. Các điều kiện đặc biệt của đồ thị, chẳng hạn cấu trúc khoảng thời gian, DAG hoặc hai phía, có thể tạo ra những phương pháp hiệu quả hơn trường hợp tổng quát.

## 12. Kiểm chứng mô hình bằng hai chiều tương ứng

Một mô hình có thể được đánh giá qua ba yêu cầu.

### Mọi phương án thực tế hợp lệ có được biểu diễn không?

Nếu một tuyến đường được phép nhưng bị thiếu cạnh, mô hình có thể bỏ mất lời giải. Nếu một nhân viên đủ điều kiện nhưng không có cạnh đến nhiệm vụ tương ứng, bài toán ghép cặp bị thu hẹp sai.

### Mọi lời giải của đồ thị có thực hiện được không?

Nếu mô hình bỏ hướng đường một chiều, bỏ điều kiện chìa khóa hoặc bỏ thời gian sự kiện, nó có thể sinh một đường đi không thực hiện được. Cần kiểm tra lời giải đồ thị khi chuyển ngược về ý nghĩa ban đầu.

### Đại lượng tối ưu có được giữ nguyên không?

Nếu mục tiêu là thời gian, tổng trọng số phải đúng bằng tổng thời gian theo giả thiết. Một đường có ít cạnh hơn chưa chắc nhanh hơn. Với bài toán phân công, tổng chi phí chỉ tính các cạnh được chọn, không cộng mọi cạnh khả thi trong đồ thị.

Ba yêu cầu này tương ứng với tránh thiếu phương án, tránh thêm phương án không hợp lệ và tránh tối ưu sai đại lượng. Ví dụ nhỏ do người lập mô hình tự dựng thường giúp nhìn rõ những lỗi này.

## 13. Dữ liệu biểu diễn cần giữ những gì?

Một bản mô tả mô hình có thể gồm:

```text
Đỉnh:
  Danh tính, loại đối tượng hoặc các thành phần trạng thái.

Cạnh:
  Hai đầu mút, hướng, mã cạnh nếu liên kết cần phân biệt.

Thuộc tính:
  Trọng số, đơn vị, dung lượng, thời điểm hoặc điều kiện sử dụng.

Ràng buộc lời giải:
  Đường đi, ghép cặp, tô màu, bảo toàn dòng, giới hạn tài nguyên...

Mục tiêu:
  Kiểm tra tồn tại, đếm, tối thiểu hoặc tối đa đại lượng nào.
```

Hai bản ghi cùng đầu mút có thể là hai cạnh song song thật hoặc chỉ là dữ liệu trùng của một liên kết. Cần xác định danh tính cạnh trước khi gộp.

Tương tự, khuyên có thể là một chuyển trạng thái hợp lệ hoặc là dữ liệu không phù hợp với định nghĩa quan hệ đã chọn. Quyết định xử lý phải dựa trên ý nghĩa của mô hình.

Về lưu trữ, danh sách kề với mã cạnh và thuộc tính phù hợp khi cần giữ nhiều liên kết riêng. Ma trận đúng/sai chỉ giữ sự tồn tại cạnh; ma trận một trọng số mỗi cặp cũng chưa chắc đủ cho các cạnh song song có nhiều thuộc tính.

## 14. Những lỗi thường gặp

- Bắt đầu bằng tên thuật toán rồi ép dữ liệu vào loại đồ thị mà thuật toán đó nhận.
- Không viết rõ cạnh có ý nghĩa gì hoặc hướng nào là trước–sau.
- Gộp mọi đại lượng số thành một loại trọng số dù chúng biểu diễn chi phí và dung lượng khác nhau.
- Cho rằng mọi quan hệ đều đối xứng.
- Gộp cạnh song song trước khi kiểm tra thông tin bị mất.
- Nhầm cạnh khả thi của bài toán phân công với cạnh đã được chọn trong lời giải.
- Biến một sự kiện nhiều người thành các cặp rồi vẫn mong khôi phục đầy đủ sự kiện ban đầu.
- Bỏ thông tin lịch sử cần thiết khỏi đỉnh trạng thái.
- Bỏ thời gian nhưng vẫn diễn giải đường đi là một hành trình theo thời gian.
- Dùng điều kiện cần, như số cạnh tối thiểu, thay cho việc kiểm tra cấu trúc thực sự.

## 15. Bài tập tự luyện có lời giải

### Bài 1. Tuyến một chiều

Có tuyến A→B nhưng không có tuyến đi ngược trực tiếp. Nếu câu hỏi là tìm hành trình đi lại, có nên dùng cạnh vô hướng A–B không?

**Lời giải:** không. Cạnh vô hướng sẽ cho phép một bước B→A không có trong dữ liệu. Cần cạnh có hướng A→B và giữ những tuyến khác theo đúng hướng thực tế của mô hình.

### Bài 2. Hai nhân viên, nhiều nhiệm vụ

Mỗi nhiệm vụ chỉ giao một người, nhưng mỗi người có thể nhận tối đa ba nhiệm vụ. Mô hình ghép cặp một–một có đủ không?

**Lời giải:** không đủ theo nguyên dạng, vì ghép cặp thông thường chỉ cho mỗi đỉnh người tham gia một cạnh được chọn. Cần biểu diễn giới hạn ba nhiệm vụ, chẳng hạn trong mô hình phân công có công suất hoặc một mạng dòng phù hợp.

### Bài 3. Xung đột đối xứng

Hai bài thi không được tổ chức cùng buổi nếu có ít nhất một sinh viên đăng ký cả hai. Hãy chọn ý nghĩa đỉnh và cạnh.

**Lời giải:** đỉnh là bài thi, cạnh vô hướng nối hai bài có sinh viên chung. Gán buổi thi là tô màu đỉnh sao cho hai đỉnh kề khác màu, với giả thiết các ràng buộc khác chưa được đưa vào.

### Bài 4. Trạng thái thiếu thông tin

Trong bản đồ có chìa khóa, vì sao không thể luôn gộp \((J,0)\) và \((J,1)\) thành cùng một đỉnh J?

**Lời giải:** hai trạng thái cho phép những bước đi tương lai khác nhau: chỉ trạng thái đã có khóa được đi qua cửa khóa. Gộp chúng làm mất thông tin quyết định tính hợp lệ của cạnh chuyển tiếp.

### Bài 5. Dung lượng hay chi phí?

Một cạnh ghi số 6 với nghĩa mỗi đơn vị thời gian chuyển được nhiều nhất 6 đơn vị dữ liệu. Muốn tối đa lượng truyền, có nên cộng các số trên một đường và tìm tổng nhỏ nhất không?

**Lời giải:** không. Số 6 là giới hạn dung lượng. Cần điều kiện lượng qua cạnh không vượt 6 và cân bằng dòng tại các nút trung gian; mục tiêu là tổng lượng từ nguồn đến đích.

### Bài 6. Dữ liệu nhóm

Ba người A, B, C cùng tham gia một dự án. Nếu phải trả lời “có bao nhiêu dự án mà cả ba cùng tham gia”, chỉ lưu tam giác quan hệ từng cặp có đủ không?

**Lời giải:** không. Tam giác không giữ số dự án hoặc việc ba quan hệ cặp có đến từ cùng dự án hay không. Cần giữ đỉnh dự án trong đồ thị hai phía hoặc siêu cạnh có danh tính dự án.

Mô hình đồ thị phù hợp được quyết định bởi điều cần bảo toàn trong bài toán: đối tượng nào là khác nhau, quan hệ nào được phép, ràng buộc nào xác định lời giải và đại lượng nào cần tối ưu. Làm rõ những điểm đó tạo cơ sở để chứng minh mô hình và lựa chọn thuật toán có ý nghĩa.
