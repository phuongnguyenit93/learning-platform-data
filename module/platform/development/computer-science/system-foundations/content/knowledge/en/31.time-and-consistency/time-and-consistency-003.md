# Quan hệ happened-before, đồng hồ Lamport và đồng hồ vector

Trong hệ thống phân tán, nhiều tiến trình chạy trên các máy khác nhau và trao đổi thông điệp qua mạng. Mỗi máy có đồng hồ vật lý riêng; đồng hồ có thể lệch nhau và thông điệp có thể bị trì hoãn. Vì vậy, chỉ nhìn thời điểm trên đồng hồ của hai máy không đủ để xác định chắc chắn sự kiện nào đã ảnh hưởng đến sự kiện nào.

Để mô tả thứ tự nhân quả mà không cần một đồng hồ vật lý toàn cục, hệ thống phân tán dùng **quan hệ happened-before** và các loại **đồng hồ logic**. Đồng hồ Lamport cung cấp dấu thời gian vô hướng để giữ đúng chiều nhân quả. Đồng hồ vector lưu thêm thông tin về tiến độ quan sát của từng tiến trình, nhờ đó có thể phân biệt hai sự kiện có quan hệ nhân quả với hai sự kiện đồng thời.

Các khái niệm này là nền tảng để hiểu thứ tự thông điệp, nhất quán nhân quả, phát hiện xung đột trong dữ liệu sao chép và phân tích hoạt động của hệ thống nhiều nút.

## 1. Vì sao hệ thống phân tán cần đồng hồ logic?

Trong một máy đơn, hệ điều hành có thể quan sát thứ tự thực thi của các lệnh trong một luồng. Trong hệ thống phân tán, các tiến trình có thể chạy độc lập và chỉ trao đổi thông tin qua mạng. Không có một bộ đếm thời gian vật lý chung mà mọi máy đều đọc được với độ chính xác tuyệt đối.

Một số nguyên nhân làm thời gian vật lý khó dùng để xác định quan hệ nhân quả:

- **Độ lệch đồng hồ (clock skew):** đồng hồ hai máy có thể chỉ các thời điểm khác nhau dù được đồng bộ.
- **Trôi đồng hồ (clock drift):** tốc độ chạy của đồng hồ vật lý có thể khác nhau một chút.
- **Độ trễ mạng:** thông điệp có thể đến muộn hoặc có thời gian truyền thay đổi.
- **Tạm dừng tiến trình:** một máy có thể bị tạm dừng bởi scheduler, garbage collection, snapshot máy ảo hoặc quá tải.
- **Không có quan sát toàn cục tức thời:** mỗi tiến trình chỉ biết các sự kiện cục bộ và những thông điệp nó đã nhận.

Ví dụ, máy A ghi log sự kiện lúc 10:00:01.200, còn máy B ghi log nhận thông điệp lúc 10:00:01.150. Không thể kết luận B nhận trước khi A gửi chỉ vì timestamp trên B nhỏ hơn. Đồng hồ B có thể chạy nhanh hơn A hoặc hai máy chưa được đồng bộ chính xác.

Đồng hồ logic không cố gắng cho biết thời gian thực là mấy giờ. Nó biểu diễn thứ tự sự kiện theo thông tin nhân quả mà tiến trình quan sát được.

## 2. Sự kiện và quan hệ happened-before

Một **sự kiện** (*event*) là một hành động có thể xác định trong quá trình thực thi của tiến trình, chẳng hạn:

- Một phép tính hoặc cập nhật trạng thái cục bộ.
- Gửi một thông điệp.
- Nhận một thông điệp.
- Ghi một giá trị vào nhật ký hoặc trạng thái ứng dụng.

Lamport định nghĩa quan hệ **happened-before**, ký hiệu a → b, để biểu diễn rằng sự kiện a có thể ảnh hưởng nhân quả đến sự kiện b.

Quan hệ này được xây dựng từ ba quy tắc:

1. **Thứ tự trong cùng tiến trình:** nếu a và b xảy ra trong cùng một tiến trình và a xuất hiện trước b, thì a → b.
2. **Gửi trước nhận:** nếu a là sự kiện gửi một thông điệp và b là sự kiện nhận chính thông điệp đó, thì a → b.
3. **Tính bắc cầu:** nếu a → b và b → c, thì a → c.

Đây là quan hệ thứ tự bộ phận (*partial order*). Nó không bắt buộc mọi cặp sự kiện đều so sánh được.

### Khi nào hai sự kiện đồng thời?

Hai sự kiện a và b được gọi là **đồng thời** (*concurrent*) nếu:

    a không xảy ra trước b  và  b không xảy ra trước a

Có thể ký hiệu a || b. Điều này không có nghĩa hai sự kiện xảy ra đúng cùng một thời điểm vật lý. Nó có nghĩa không có chuỗi quan hệ nhân quả nào trong mô hình đã quan sát chứng minh sự kiện này xảy ra trước sự kiện kia.

### Ví dụ với ba tiến trình

Giả sử có ba tiến trình P1, P2 và P3:

    P1:  a -------- b: gửi thông điệp m -------->
                                               |
                                               v
    P2:       c ---------------------------- d: nhận m ---- e

    P3:  f ---------------- g

- Trong P1: a → b vì a đứng trước b.
- Trong thông điệp: b → d vì gửi xảy ra trước nhận.
- Trong P2: c → d → e.
- Theo tính bắc cầu: a → d và a → e; b → e; c → e.
- Nếu P3 không trao đổi thông điệp hay nhận thông tin từ P1/P2 trong khoảng này, f và g không có quan hệ happened-before với các sự kiện trên. f → g do thứ tự cục bộ trong P3, còn các sự kiện của P3 có thể đồng thời với các sự kiện của P1/P2.

Điểm quan trọng là thứ tự nhân quả chỉ được xác lập khi có thứ tự cục bộ hoặc có đường truyền thông tin qua thông điệp.

## 3. Đồng hồ Lamport

**Đồng hồ Lamport** (*Lamport logical clock*) gán cho mỗi sự kiện một số nguyên tăng dần. Mỗi tiến trình duy trì một bộ đếm logic riêng, không cần đồng bộ đồng hồ vật lý với tiến trình khác.

Giả sử tiến trình Pi có bộ đếm Ci, ban đầu bằng 0. Quy tắc cập nhật:

| Loại sự kiện | Cách cập nhật |
|---|---|
| Sự kiện cục bộ | Tăng Ci lên 1 rồi gán giá trị mới cho sự kiện |
| Gửi thông điệp | Tăng Ci lên 1, gắn giá trị đó vào thông điệp |
| Nhận thông điệp có timestamp T | Đặt Ci = max(Ci, T) + 1 rồi gán giá trị mới cho sự kiện nhận |

Quy tắc nhận bảo đảm sự kiện nhận có timestamp lớn hơn timestamp của sự kiện gửi, ngay cả khi đồng hồ logic của bên nhận đang thấp hơn.

### 3.1. Ví dụ tính đồng hồ Lamport

Ban đầu C1 = 0 và C2 = 0.

| Tiến trình | Sự kiện | Cách tính | Timestamp |
|---|---|---|---:|
| P1 | a: sự kiện cục bộ | C1 = 0 + 1 | 1 |
| P1 | b: gửi m | C1 = 1 + 1; gửi T = 2 | 2 |
| P2 | c: sự kiện cục bộ | C2 = 0 + 1 | 1 |
| P2 | d: nhận m có T = 2 | C2 = max(1, 2) + 1 | 3 |
| P2 | e: sự kiện cục bộ | C2 = 3 + 1 | 4 |

Vì b gửi m và d nhận m nên b → d. Timestamp thỏa mãn L(b) = 2 nhỏ hơn L(d) = 3.

Nếu P3 có một sự kiện độc lập với timestamp 1, nó có thể không có quan hệ nhân quả với a, b, c, d hoặc e dù các giá trị Lamport có thể bằng nhau hoặc nhỏ hơn. Đồng hồ Lamport không tự biến mọi cặp timestamp thành quan hệ nhân quả.

### 3.2. Tính chất quan trọng

Tính chất cốt lõi của đồng hồ Lamport:

    Nếu a → b thì L(a) < L(b)

Nói cách khác, đồng hồ Lamport **bảo toàn chiều của quan hệ happened-before**: sự kiện có quan hệ nhân quả trước luôn có timestamp nhỏ hơn sự kiện sau.

Chiều ngược lại không đúng:

    L(a) < L(b) không suy ra a → b

Hai sự kiện độc lập có thể có timestamp khác nhau chỉ vì bộ đếm cục bộ của một tiến trình đã tăng nhiều hơn. Vì vậy, chỉ dùng đồng hồ Lamport không thể xác định chắc chắn hai sự kiện là đồng thời.

### 3.3. Tạo thứ tự toàn phần từ timestamp Lamport

Trong một số thuật toán, cần chọn một thứ tự toàn phần (*total order*) để mọi tiến trình sắp xếp sự kiện giống nhau. Có thể ghép timestamp Lamport với định danh tiến trình:

    key(event) = (L(event), process_id)

So sánh theo timestamp trước; nếu bằng nhau thì so sánh process_id theo một quy tắc cố định. Vì nếu a → b thì L(a) < L(b), thứ tự toàn phần này vẫn tôn trọng quan hệ happened-before.

Tuy nhiên, thứ tự toàn phần có thể sắp xếp cả những sự kiện đồng thời. Thứ tự được thêm vào giữa các sự kiện đồng thời là quy tắc phá hòa mang tính quy ước, không phải bằng chứng rằng một sự kiện đã gây ra sự kiện kia.

## 4. Đồng hồ vector

Đồng hồ Lamport dùng một số nguyên nên không giữ được thông tin về tiến độ của từng tiến trình. **Đồng hồ vector** (*vector clock*) mở rộng timestamp thành một vector gồm N thành phần khi hệ thống có N tiến trình được theo dõi.

Với tiến trình Pi, vector:

    V = [v1, v2, ..., vN]

thể hiện hiểu biết của tiến trình hiện tại về tiến độ nhân quả của từng tiến trình. Thành phần thứ k ghi nhận chỉ số sự kiện mới nhất của Pk mà tiến trình hiện tại biết được qua thứ tự cục bộ và các thông điệp đã nhận; nó không phải thời gian vật lý.

Mỗi tiến trình duy trì một vector cục bộ. Ban đầu, mọi thành phần đều bằng 0.

### 4.1. Quy tắc cập nhật vector clock

Giả sử có N tiến trình và Pi là tiến trình hiện tại:

| Loại sự kiện | Cách cập nhật |
|---|---|
| Sự kiện cục bộ tại Pi | Tăng thành phần i của vector lên 1 |
| Gửi thông điệp | Tăng thành phần i lên 1 rồi đính kèm toàn bộ vector vào thông điệp |
| Nhận thông điệp có vector W | Lấy max theo từng thành phần giữa vector cục bộ V và W, sau đó tăng thành phần i của Pi lên 1 |

Phép hợp nhất khi nhận được định nghĩa:

    V[k] = max(V[k], W[k]) với mọi k
    V[i] = V[i] + 1

Việc tăng thành phần của tiến trình nhận sau khi hợp nhất ghi nhận chính sự kiện nhận thông điệp.

### 4.2. Ví dụ với ba tiến trình

Giả sử có P1, P2 và P3, vector có ba thành phần theo thứ tự [P1, P2, P3]. Ban đầu cả ba vector đều là [0, 0, 0].

**Bước 1 — P1 tạo sự kiện cục bộ và gửi thông điệp cho P2**

| Sự kiện | Vector sau cập nhật |
|---|---|
| P1 tạo a | [1, 0, 0] |
| P1 gửi m tại b | [2, 0, 0] |

P1 gửi kèm vector [2, 0, 0] trong thông điệp m.

**Bước 2 — P2 có một sự kiện riêng rồi nhận m**

| Sự kiện | Cách tính | Vector sau cập nhật |
|---|---|---|
| P2 tạo c trước khi nhận m | Tăng thành phần P2 | [0, 1, 0] |
| P2 nhận m tại d | max([0,1,0], [2,0,0]) = [2,1,0], rồi tăng P2 | [2, 2, 0] |
| P2 tạo e | Tăng thành phần P2 | [2, 3, 0] |
| P2 gửi n | Tăng thành phần P2 và đính kèm vector | [2, 4, 0] |

**Bước 3 — P3 có sự kiện độc lập rồi nhận n**

| Sự kiện | Cách tính | Vector sau cập nhật |
|---|---|---|
| P3 tạo f trước khi nhận n | Tăng thành phần P3 | [0, 0, 1] |
| P3 nhận n tại g | max([0,0,1], [2,4,0]) = [2,4,1], rồi tăng P3 | [2, 4, 2] |

P3 biết thông tin về các sự kiện của P1 và P2 nhờ thông điệp n. Vì vậy, vector tại g phản ánh tiến độ mà P2 đã mang theo từ P1.

### 4.3. So sánh hai vector

Định nghĩa quan hệ nhỏ hơn giữa hai vector:

    V(a) < V(b)

nếu mọi thành phần của V(a) nhỏ hơn hoặc bằng thành phần tương ứng của V(b), và có ít nhất một thành phần nhỏ hơn nghiêm ngặt.

Với quy tắc cập nhật đúng và vector được truyền qua mọi thông điệp liên quan:

    a → b khi và chỉ khi V(a) < V(b)

Nếu hai vector không so sánh được theo quan hệ trên, hai sự kiện là đồng thời:

    a || b khi V(a) không < V(b) và V(b) không < V(a)

Ví dụ trong bảng trên:

- d có vector [2, 2, 0].
- f có vector [0, 0, 1].
- d không nhỏ hơn f vì thành phần P1 và P2 của d lớn hơn.
- f cũng không nhỏ hơn d vì thành phần P3 của f lớn hơn.
- Do đó d || f: P2 nhận thông điệp từ P1 và P3 tạo f độc lập, không có quan hệ nhân quả giữa hai sự kiện này.

Ngược lại, d có vector [2, 2, 0] nhỏ hơn g có vector [2, 4, 2], nên d → g. P2 gửi n sau d và P3 nhận n tại g.

## 5. Lamport clock và vector clock khác nhau thế nào?

| Tiêu chí | Đồng hồ Lamport | Đồng hồ vector |
|---|---|---|
| Dạng timestamp | Một số nguyên | Một vector có N thành phần |
| Kích thước metadata | O(1) cho mỗi timestamp | O(N) cho mỗi timestamp |
| Bảo toàn quan hệ nhân quả | Nếu a → b thì L(a) < L(b) | Nếu a → b thì V(a) < V(b) |
| Phát hiện đồng thời | Không thể xác định chắc chắn chỉ từ hai timestamp | Có thể xác định bằng hai vector không so sánh được |
| Chi phí truyền | Nhỏ | Tăng theo số tiến trình được theo dõi |
| Ứng dụng | Sắp xếp sự kiện nhất quán, tạo thứ tự toàn phần khi cần | Phân tích quan hệ nhân quả, phát hiện cập nhật đồng thời |

Lamport clock phù hợp khi hệ thống cần một thứ tự logic gọn và chỉ cần bảo đảm sự kiện nhân quả không bị đảo ngược. Vector clock phù hợp khi cần biết hai cập nhật có quan hệ nhân quả hay là các thay đổi độc lập có thể xung đột.

## 6. Ứng dụng trong hệ thống phân tán

### 6.1. Sắp xếp sự kiện và nhật ký

Đồng hồ Lamport có thể gắn timestamp logic cho sự kiện trong các tiến trình. Hệ thống thu thập log có thể sắp xếp theo timestamp và định danh tiến trình để tạo một thứ tự toàn phần ổn định. Thứ tự này hữu ích cho phân tích và tái dựng một trình tự nhất quán với các quan hệ nhân quả đã biết.

Tuy nhiên, thứ tự đó không cho biết chính xác thời gian vật lý giữa các sự kiện và không thể chứng minh các sự kiện được sắp liên tiếp thực sự có quan hệ nhân quả.

### 6.2. Nhất quán nhân quả

Một hệ thống có **nhất quán nhân quả** (*causal consistency*) cố gắng bảo đảm nếu một thao tác phụ thuộc nhân quả vào thao tác khác, các tiến trình quan sát không thấy thao tác sau trước thao tác trước.

Ví dụ, người dùng đăng một bài viết rồi một người khác bình luận dựa trên bài viết đó. Nếu bài viết và bình luận được sao chép đến nhiều replica, hệ thống nên bảo đảm replica không hiển thị bình luận trước khi bài viết mà nó tham chiếu xuất hiện.

Quan hệ happened-before mô tả phụ thuộc; vector clock hoặc metadata nhân quả tương đương có thể giúp hệ thống theo dõi những phụ thuộc đó.

### 6.3. Phát hiện cập nhật đồng thời trong dữ liệu sao chép

Giả sử hai replica cùng lưu một đối tượng. Replica A cập nhật đối tượng khi chưa thấy thay đổi mới từ B; đồng thời B cũng cập nhật dựa trên phiên bản cũ. Nếu vector timestamp của hai phiên bản không so sánh được, hệ thống có bằng chứng rằng hai cập nhật là đồng thời theo thông tin nhân quả đã ghi nhận.

Khi đó, hệ thống có thể:

- Giữ cả hai phiên bản để ứng dụng hoặc người dùng hợp nhất.
- Áp dụng quy tắc giải quyết xung đột theo nghiệp vụ.
- Dùng cấu trúc dữ liệu CRDT nếu kiểu dữ liệu và phép cập nhật hỗ trợ hợp nhất tự động.

Vector clock phát hiện quan hệ giữa các phiên bản; nó không tự quyết định giá trị nào đúng về mặt nghiệp vụ.

## 7. Giới hạn và chi phí của đồng hồ logic

### Lamport clock

- Không phân biệt được hai sự kiện đồng thời chỉ từ timestamp.
- Không thể suy ra khoảng cách thời gian thực giữa hai sự kiện.
- Bộ đếm có thể tăng lớn theo thời gian; triển khai cần chọn kiểu số đủ rộng hoặc quy tắc xử lý tràn.
- Timestamp nhỏ hơn chỉ bảo đảm không có quan hệ nhân quả theo chiều ngược; nó không tự cung cấp toàn bộ lịch sử thông điệp.

### Vector clock

- Kích thước vector tăng theo số tiến trình hoặc số thực thể được theo dõi.
- Khi membership thay đổi, hệ thống phải quản lý thành phần mới, tiến trình rời cụm và cách diễn giải vector cũ.
- Với số lượng nút lớn hoặc dữ liệu tồn tại lâu, metadata vector có thể tốn băng thông và dung lượng lưu trữ.
- Vector chỉ ghi nhận quan hệ nhân quả đã được truyền qua các thông điệp. Nếu ứng dụng bỏ qua một đường truyền thông tin hoặc không gắn metadata vào thông điệp, vector có thể không phản ánh đầy đủ quan hệ thực tế của ứng dụng.
- Vector clock không thay thế đồng hồ vật lý khi cần đo thời gian trôi qua, tính thời hạn hoặc hiển thị thời điểm cho người dùng.

Trong hệ thống lớn, có thể dùng các biến thể như version vector, dotted version vector hoặc cơ chế theo dõi nhân quả gọn hơn. Các biến thể này điều chỉnh cách biểu diễn và quản lý phiên bản, nhưng vẫn cần giữ nguyên mục tiêu phân biệt thứ tự nhân quả với cập nhật đồng thời.

## 8. Những nhầm lẫn thường gặp

- **Happened-before không phải thứ tự thời gian trên đồng hồ treo tường.** Nó biểu diễn quan hệ nhân quả từ thứ tự cục bộ và trao đổi thông điệp.
- **Không phải mọi cặp sự kiện đều có thể so sánh.** Hai sự kiện không có đường nhân quả giữa chúng là đồng thời trong mô hình.
- **Lamport timestamp nhỏ hơn không chứng minh sự kiện xảy ra trước về nhân quả.** Nó chỉ bảo đảm chiều ngược lại: có nhân quả thì timestamp phải tăng.
- **Thứ tự toàn phần dùng Lamport timestamp và process ID có thể sắp xếp cả sự kiện đồng thời.** Việc phá hòa không tạo ra quan hệ nhân quả mới.
- **Vector clock không phải đồng hồ vật lý dạng nhiều kim.** Mỗi thành phần ghi nhận tiến độ nhân quả mà tiến trình biết về một tiến trình.
- **Hai vector không so sánh được biểu thị đồng thời, không có nghĩa hai sự kiện xảy ra đúng cùng thời điểm vật lý.**
- **Vector clock không tự giải quyết xung đột dữ liệu.** Nó chỉ giúp phát hiện các phiên bản có quan hệ nhân quả hoặc đồng thời.
- **Đồng hồ logic không thay thế deadline hoặc timeout.** Muốn đo thời gian chờ vẫn cần đồng hồ thời gian phù hợp.

## 9. Tự kiểm tra

1. Vì sao timestamp vật lý từ hai máy khác nhau không đủ để xác định quan hệ nhân quả?
2. Ba quy tắc nào tạo nên quan hệ happened-before?
3. Hai sự kiện đồng thời có nhất thiết xảy ra đúng cùng thời điểm vật lý không?
4. Khi nhận một thông điệp có Lamport timestamp T, tiến trình cập nhật bộ đếm của mình như thế nào?
5. Tính chất nào của Lamport clock được bảo đảm, và chiều suy luận nào không hợp lệ?
6. Vì sao có thể ghép Lamport timestamp với process ID để tạo thứ tự toàn phần mà vẫn tôn trọng happened-before?
7. Vector clock cập nhật ra sao khi gửi và khi nhận thông điệp?
8. Điều kiện so sánh hai vector để kết luận a → b là gì?
9. Nếu hai vector không so sánh được, ta có thể kết luận điều gì về hai sự kiện?
10. Vì sao vector clock hữu ích khi phát hiện hai phiên bản dữ liệu được cập nhật đồng thời?

Khi trả lời được các câu hỏi này, người học có thể mô hình hóa thứ tự nhân quả trong hệ thống phân tán, tính được Lamport timestamp và vector timestamp, phân biệt sự kiện có quan hệ happened-before với sự kiện đồng thời, đồng thời hiểu cách các đồng hồ logic hỗ trợ nhất quán nhân quả và phát hiện xung đột dữ liệu.
