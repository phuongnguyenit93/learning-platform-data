# Tách chuỗi số ngẫu nhiên của bố cục và trang trí để thay cây cỏ mà vẫn giữ đường đi

> **Trọng tâm bài học:** Tách quyền sở hữu các nguồn số ngẫu nhiên để đổi cây cỏ mà không làm thay đổi dữ liệu đường đi. **Nguyên tắc cốt lõi:** Định danh nguồn theo công việc, ô và kênh thuộc tính; xác minh bằng dữ liệu bố cục đầy đủ cùng phiếu tái hiện có phiên bản, không bằng seed hay fingerprint đơn lẻ.

## Mục tiêu học tập

Sau khi hoàn thành bài, bạn có thể:

1. Chỉ ra vì sao một lời gọi ngẫu nhiên dành cho trang trí có thể làm thay đổi bố cục nếu dùng chung trạng thái.
2. Phân chia quyền sở hữu các nguồn ngẫu nhiên theo tên công việc thay vì thứ tự khởi tạo.
3. Dẫn xuất seed con bằng một biểu diễn đầu vào có ranh giới rõ ràng, không dùng phép nối chuỗi mơ hồ.
4. Tạo định danh ô và các kênh thuộc tính ổn định để đổi thứ tự duyệt mà không đổi kết quả của ô đó.
5. Viết kiểm thử hồi quy so sánh dữ liệu bố cục đầy đủ trước và sau thay đổi trang trí, không chỉ so hash.
6. Ghi lại seed, cấu hình, thuật toán, phiên bản và bằng chứng dữ liệu đủ để phát hiện việc tái hiện không còn khớp.

Một người thiết kế đổi ba loại bụi cây thành bốn loại. Người chơi thử lại cùng mã màn nhưng cửa ra nằm ở chỗ khác. Cả hai thay đổi đều “có seed”, vậy tại sao bản đồ vẫn khác? Thường lỗi không nằm ở việc quên seed, mà ở việc bố cục và cây cỏ đang cùng tiêu thụ một trạng thái ngẫu nhiên.

Bài này xây dựng một nhà kính ảo: lối đi là dữ liệu gameplay, cây cỏ là lớp trình bày không va chạm. Ta thay mật độ, danh sách cây và số lần lấy ngẫu nhiên của một thuộc tính, nhưng giữ nguyên dữ liệu đường đi. Đồng thời, ta kiểm tra trường hợp tải ô theo thứ tự khác, sinh lại một vùng nhỏ và phát lại từ một phiếu tái hiện có phiên bản.

“Giữ đường đi” ở đây có nghĩa chính xác: cùng đầu vào bố cục và cùng bộ sinh đã khóa phiên bản thì danh sách ô sàn, điểm đầu, điểm ra và tuyến chính chuẩn hóa giống hệt. Nó chưa có nghĩa camera, bóng đổ, collider trong prefab, độ dễ đọc hay trải nghiệm chơi của bản dựng thật đều không thay đổi.

## 1. Bối cảnh và kiến thức đầu vào

Kiến thức cần có là mảng/tập hợp, hàm thuần, vòng lặp, chỉ số lưới và khái niệm seed. Chương trình chính là JavaScript chạy bằng Node.js hiện đại, không dùng engine, gói ngoài hay tài nguyên hình ảnh. Bạn cần hiểu rằng Number của JavaScript không phải một kiểu số nguyên 32 bit cố định; phần mã sẽ quy định rõ nơi dùng phép nhân 32 bit và phép dịch không dấu.

Bài không triển khai nguồn ngẫu nhiên cho mật khẩu, xác thực, tiền bạc hoặc hệ thống cần chống đoán. Bộ sinh số nhỏ trong ví dụ là công cụ học về quyền sở hữu trạng thái và khả năng tái hiện, không phải một thư viện ngẫu nhiên đã được chứng nhận chất lượng thống kê.

## 2. Seed không thay thế được hợp đồng tiêu thụ ngẫu nhiên

### 2.1. Một bộ sinh là một máy có trạng thái

Mô hình đơn giản:

- Trạng thái hiện tại là \(S_i\).
- Một lần gọi tạo ra giá trị \(r_i\).
- Máy chuyển sang \(S_{i+1}\).
- Seed khởi tạo máy, nhưng không nói giá trị thứ mấy dành cho ai.

Cùng seed, cùng thuật toán, cùng lịch gọi thì ta có thể tái hiện cùng chuỗi. Nhưng một lịch gọi khác có thể phân phối cùng chuỗi cho những công việc khác nhau. “Bộ sinh vẫn đúng” và “bản đồ vẫn giống” là hai mệnh đề riêng.

Giả sử một nguồn duy nhất lần lượt cung cấp các giá trị tượng trưng A, B, C, D, E, F:

| Lịch cũ | Giá trị nhận | Lịch sau khi thêm biến thể lá | Giá trị nhận |
|---|---|---|---|
| Chọn hướng đường đầu | A | Chọn hướng đường đầu | A |
| Chọn loại cây | B | Chọn loại cây | B |
| Chọn hướng đường tiếp | C | Chọn biến thể lá mới | C |
| Chọn hướng xoay cây | D | Chọn hướng đường tiếp | D |
| Chọn nhánh phụ | E | Chọn hướng xoay cây | E |

Mọi lời gọi đều có vẻ hợp lệ. Tuy nhiên, quyết định đường thứ hai đã chuyển từ C sang D. Điều kiện rẽ nhánh có thể làm lệch nhiều lần gọi tiếp theo, không chỉ một ô.

Nếu chương trình sinh xong toàn bộ bố cục rồi mới sinh cây, lỗi có thể chưa xuất hiện trong lượt chạy đầu. Nhưng một nguồn toàn cục vẫn có thể bị tiêu thụ bởi màn trước, preview trong editor, log “xem thử giá trị”, một nút con hoặc tác vụ bất đồng bộ. Không nên dựa vào việc “hiện tại hàm trang trí được gọi sau” để thay thế một ranh giới kiến trúc.

### 2.2. Ba điều thường bị gọi chung là độc lập

| Điều cần phân biệt | Câu hỏi đúng | Bài này kiểm tra được gì? |
|---|---|---|
| Tách trạng thái | Trang trí có làm tiến bộ đếm của bố cục không? | Có, bằng sở hữu nguồn riêng và hồi quy |
| Ổn định theo danh tính | Đổi thứ tự tải ô có đổi cây của cùng ô không? | Có, bằng seed theo ô/kênh |
| Độc lập thống kê | Hai dãy có tương quan thế nào trên tập lớn? | Không được chứng minh bởi các kiểm thử này |

Hai đối tượng RNG khác nhau chưa tự động tạo ra hai dãy không tương quan. Nếu khởi tạo chúng bằng cùng seed và cùng thuật toán, chúng còn có thể cho cùng chuỗi. Hash tên cũng không biến một bộ sinh học tập thành nguồn ngẫu nhiên mật mã hoặc bảo đảm không có trùng seed.

Tài liệu PCG phân biệt khả năng nhiều stream của một họ bộ sinh cụ thể với cách khởi tạo thông thường. Không nên lấy tính chất của PCG để gán cho một hàm trộn tự viết chỉ vì cả hai đều có tham số mang tên “stream”. [PCG C++: các tính năng và stream](https://www.pcg-random.org/using-pcg-cpp.html).

## 3. Quyền sở hữu: bố cục quyết định gì, trang trí được phép biết gì?

### 3.1. Chốt dữ liệu gameplay trước

Trong nhà kính:

- Lưới gồm width × height ô, tọa độ nguyên, gốc ở góc trên trái.
- Điểm bắt đầu là ô (1, 1).
- Lối ra là (width − 2, height − 2).
- Viền ngoài không được đi vào.
- Tuyến chính tiến sang phải hoặc xuống dưới cho đến lối ra.
- Các nhánh phụ chỉ thêm ô sàn bên trong.
- Các ô sàn đã được xác minh liên thông rồi mới được giao cho trang trí.

Trang trí nhận một snapshot bố cục chỉ đọc. Nó không có quyền sửa sàn, đổi lối ra hoặc thêm vật thể va chạm. Trong mã, cây chỉ xuất hiện ở ô bên trong không thuộc sàn và được gắn solid: false.

Đây là chính sách cụ thể của ví dụ, không phải luật bắt buộc cho mọi trò chơi. Bạn có thể cho phép cỏ trên đường nếu cỏ thật sự chỉ là hình ảnh. Nhưng khi một bụi cây che biển chỉ dẫn, có collider, làm chậm nhân vật hoặc đổi trạng thái tìm đường, nó đã vượt khỏi phạm vi “trang trí không ảnh hưởng gameplay” và phải được đánh giá ở hợp đồng khác.

### 3.2. Không truyền một chiếc hộp quá nhiều quyền

Một API như “generateDecor(world, globalRng)” cho phép sửa quá nhiều thứ. API rõ hơn là:

- Đầu vào: snapshot bố cục đã xác minh, cấu hình cây, thứ tự duyệt.
- Đầu ra: danh sách đề xuất trình bày có ID ổn định.
- Không đọc: thời gian hiện tại, Math.random, trạng thái RNG của engine.
- Không ghi: bố cục, trạng thái di chuyển, kết quả kiểm tra khả năng đi.
- Khi lỗi: báo lỗi, không âm thầm sửa seed hay sinh một bố cục khác.

Snapshot được đóng băng sâu trong JavaScript để bắt các thao tác sửa nhầm thông thường. Đây là một hàng rào phát triển, không phải cơ chế cách ly mã độc. Một adapter engine vẫn phải tuân thủ hợp đồng: không được biến solid: false thành một prefab có collider đang bật rồi tuyên bố các kiểm thử lưới đã chứng minh an toàn.

### 3.3. Một thay đổi nên tác động đến miền nào?

| Thay đổi | Bố cục có được đổi trong ví dụ? | Trang trí có được đổi? |
|---|---|---|
| Tăng mật độ cây | Không | Có |
| Thêm loại cây vào palette | Không | Có, loại được chọn có thể đổi |
| Lấy thêm số cho lựa chọn loại cây | Không | Có, chỉ kênh loại cây |
| Duyệt các ô theo chiều ngược | Không | Không, nếu tập ô không đổi |
| Chỉ tải một nửa số ô trang trí | Không | Các ô còn tải phải giống bản đầy đủ |
| Đổi width hoặc height | Có | Có |
| Đổi branchAttempts | Có | Có |
| Đổi thuật toán dẫn xuất seed | Có thể | Có thể |
| Đổi phiên bản engine/RNG tích hợp | Không được tự giả định | Phải xác minh |

Trong mã, toàn bộ cấu hình bố cục được dùng làm một gói định danh. Vì vậy đổi tham số nhánh cũng có thể đổi tuyến chính. Hai stream main/branches tách việc tiêu thụ trạng thái, nhưng bài không hứa rằng mọi thay đổi cấu hình nhánh đều giữ tuyến chính. Nếu cần mức ổn định đó, phải tách cả tập tham số của main và branches, rồi bổ sung kiểm thử tương ứng.

## 4. Tạo cây tên thay vì tạo seed theo số thứ tự

### 4.1. Tên biểu đạt công việc

Cách dễ vỡ:

- Con thứ nhất nhận một số làm seed.
- Con thứ hai nhận số tiếp theo.
- Người thiết kế chèn thêm một hệ thống trước con thứ hai.
- Tất cả seed sau đó thay đổi.

Thay vào đó, định danh nguồn theo công việc:

- garden-layout-v1 / main
- garden-layout-v1 / branches
- garden-decor-v1 / cell:3,4 / presence
- garden-decor-v1 / cell:3,4 / species
- garden-decor-v1 / cell:3,4 / rotation

Không gọi nguồn để “cấp số thứ tự” cho một nguồn khác. Tên được dẫn xuất trực tiếp từ root seed cùng đường dẫn tên đã chốt.

Tên phải là khóa kỹ thuật ổn định. “Cây bên trái”, văn bản dịch, tên hiển thị trong editor hoặc thứ tự con trong scene tree không phải định danh bền vững. Đổi ngôn ngữ giao diện không nên thay vị trí cây.

### 4.2. Nối chuỗi thiếu ranh giới tạo lỗi logic trước khi nói tới hash

Nếu nối trực tiếp, hai bộ thành phần:

- ["ab", "c"]
- ["a", "bc"]

đều thành "abc". Đây không phải một va chạm khó tìm của hàm hash; đó là mất thông tin ngay ở bước mã hóa.

Ví dụ dùng JSON của một mảng có vị trí trường cố định. Dấu nháy, dấu phẩy và ký tự escape được mã hóa theo cú pháp. Tên đầu vào bị giới hạn ở ASCII in được để bài không phải ngầm chọn một chính sách chuẩn hóa Unicode cho ID. Tiếng Việt vẫn dùng đầy đủ trong nội dung hiển thị; chỉ khóa kỹ thuật có ràng buộc này.

Nếu dự án dùng tên Unicode, hãy quy định rõ chuẩn hóa, mã hóa byte, giới hạn độ dài và phiên bản. Không âm thầm thay normalization giữa hai bản dựng rồi vẫn gọi cùng một thuật toán dẫn xuất.

### 4.3. Hash seed không phải khóa duy nhất tuyệt đối

Hàm FNV-1a 32 bit trong bài giúp biến tuple kỹ thuật thành một từ 32 bit. Nó có thể va chạm. Với nhiều tên hơn số giá trị 32 bit, va chạm là điều không thể tránh về nguyên lý. Hai tuple khác nhau cho cùng seed không vi phạm hợp đồng tách trạng thái: chúng vẫn có máy trạng thái riêng, nhưng chất lượng biến thiên của nội dung có thể kém hơn mong muốn.

Do đó:

- Không dùng hash 32 bit làm bằng chứng dữ liệu bằng nhau.
- Không đặt ID của thực thể chỉ bằng hash này rồi bỏ khóa gốc.
- Không dùng nó cho xác thực phiếu tái hiện hoặc chống sửa dữ liệu.
- Khi cần bảo đảm thống kê/không gian rộng hơn, chọn thư viện thích hợp, định dạng khóa rộng hơn và kiểm thử trên miền nội dung thực.

RFC về FNV mô tả đây là họ hash phi mật mã; tài liệu là RFC thông tin, không phải một bảo đảm an toàn cho ứng dụng của bạn. [RFC 9923: FNV](https://www.rfc-editor.org/rfc/rfc9923.html).

## 5. Từ stream theo lớp đến kết quả ổn định theo ô

### 5.1. Hai stream riêng chưa đủ chống thay đổi thứ tự duyệt

Một nguồn riêng cho toàn bộ cây cỏ đã bảo vệ bố cục. Nhưng giả sử nguồn đó sinh lần lượt:

- Ô A nhận giá trị 1.
- Ô B nhận giá trị 2.
- Ô C nhận giá trị 3.

Tải C trước A sẽ làm cùng một ô nhận một giá trị khác. Tách bố cục/trang trí đã giải quyết một vấn đề, chưa giải quyết vấn đề tải vùng theo thứ tự.

Để một ô giữ kết quả, ta tạo nguồn theo ID của ô. Đầu vào của ô (x, y) bao gồm root seed, phiên bản trang trí, định danh đầu vào bố cục, cell:x,y và tên kênh. Nó không bao gồm vị trí của ô trong mảng đang duyệt.

### 5.2. Tách kênh thuộc tính có giá trị gì?

Một ô được xét theo ba nguồn:

1. presence: có cây hay không.
2. species: chọn loại cây.
3. rotation: góc xoay theo bốn phần tư vòng.

Thêm năm lần lấy số cho species không làm đổi presence hoặc rotation. Nhờ vậy, kiểm thử có thể so danh sách [ID, góc xoay] trước và sau thay đổi species, thay vì đòi mọi thuộc tính đều bất biến.

Tách quá nhiều kênh cũng có chi phí về mã, tên và quản lý phiên bản. Không cần tạo một tên mới cho từng phép toán tạm. Hãy tách tại những ranh giới thay đổi mà nhóm thực sự muốn bảo vệ. Nếu màu và loài được thiết kế phụ thuộc nhau, lấy chúng từ cùng một lựa chọn có thể hợp lý hơn việc giả lập “độc lập” rồi tạo tổ hợp không mong muốn.

### 5.3. ID ổn định luôn có phạm vi

cell:3,4 ổn định trong cùng một bố cục có quy ước tọa độ đã khóa. Nó không có nghĩa là cùng một khu vực khi:

- Kích thước lưới thay đổi.
- Gốc hoặc hướng trục đổi.
- Phòng bị dịch sang tọa độ khác.
- Bộ sinh layout được nâng phiên bản.

Một bản lưu thực thể đang hoạt động cần thêm định danh màn/lượt sinh. Callback tải prefab cũng cần generation hoặc ticket tương ứng để không lắp cây của màn cũ vào màn mới. Ví dụ chính chỉ sinh dữ liệu đồng bộ; nó không triển khai lifecycle bất đồng bộ của engine.

### 5.4. Quan hệ với bộ sinh theo bộ đếm

Một hướng chuyên sâu là tính kết quả từ một cặp khóa/bộ đếm tường minh thay vì chia sẻ trạng thái tiến dần. Random123 là ví dụ thư viện như vậy. Bài này chỉ dùng ý tưởng định danh truy vấn để giải thích quyền sở hữu; counter-mix32-v1 bên dưới không phải Random123, Philox hay Threefry và không thừa hưởng kết quả kiểm định của chúng. [Kho chính thức Random123](https://github.com/DEShawResearch/random123).

## 6. Luồng dữ liệu và ranh giới kiểm tra

```mermaid
flowchart TD
    A["Seed gốc và cấu hình đã xác minh"] --> B["Khóa bố cục có phiên bản"]
    B --> C["Nguồn main riêng"]
    B --> D["Nguồn branches riêng"]
    C --> E["Snapshot bố cục"]
    D --> E
    E --> F{"Tuyến chính và sàn hợp lệ?"}
    F -- "Không" --> X["Dừng và giữ thông tin lỗi"]
    F -- "Có" --> G["Đóng băng dữ liệu bố cục"]
    G --> H["Khóa ô ổn định và kênh thuộc tính"]
    H --> I["Sinh cây không va chạm"]
    G --> J["Chuỗi bố cục chuẩn hóa"]
    I --> K["Kiểm thử đảo thứ tự và đổi cây"]
    J --> K
    K --> L{"Bố cục còn giống hệt?"}
    L -- "Không" --> X
    L -- "Có" --> M["Ghi phiếu tái hiện và chuyển adapter"]
```

Mũi tên từ bố cục sang trang trí chỉ có một chiều. Không có đường ngược từ trang trí tới nguồn main. “Chuyển adapter” không có nghĩa là bỏ kiểm tra bản dựng thật; nó chỉ kết thúc trách nhiệm của mô hình dữ liệu này.

Một pipeline thực tế nên lưu chẩn đoán trước khi một lỗi khiến người thiết kế đổi seed khác. Nếu chỉ bấm sinh lại cho đến khi hết lỗi mà không giữ đầu vào hỏng, khả năng tái hiện bị mất đúng lúc cần nhất.

## 7. Ví dụ hoàn chỉnh: đổi cây trong nhà kính mà giữ nguyên sàn

### 7.1. Dữ kiện và đầu ra cần quan sát

Đầu vào cố định:

| Trường | Giá trị |
|---|---|
| Root seed | 20261217 |
| Kích thước | 12 × 8 ô |
| Nhánh phụ | 8 lần thử, tối đa 4 bước mỗi lần |
| Bố cục | garden-layout-v1 |
| PRNG học tập | counter-mix32-v1 |
| Dẫn xuất | fnv1a32-json-ascii-v1 |
| Cây ban đầu | 300 phần nghìn, fern/flower/moss |
| Cây sửa | 850 phần nghìn, thêm reed, bỏ qua 5 số ở kênh species |
| Chính sách vật lý cây | Không va chạm, không đặt lên sàn |

Bộ sinh tuyến chính phải tạo 15 nút: từ (1,1) đến (10,6) có 9 bước ngang và 5 bước dọc, tổng 14 cạnh. Cộng điểm đầu thành 15 nút. Các nhánh có thể thêm sàn nhưng không xóa tuyến chính.

Sau khi đổi cây, cần chứng minh:

- Chuỗi bố cục chuẩn hóa còn giống hệt trước thay đổi.
- Cây thay đổi được về số lượng hoặc loại.
- Duyệt ngược vẫn cho cùng danh sách cây sau chuẩn hóa.
- Một tập con ô cho đúng phần tương ứng của kết quả đầy đủ.
- Lấy thêm số ở species không đổi ID/góc xoay đã thuộc các kênh khác.
- Phiếu tái hiện qua JSON round-trip sinh lại cùng bố cục và cây.
- Dữ liệu sai hoặc phiên bản không hỗ trợ bị từ chối, không được âm thầm sửa.

### 7.2. Vì sao chọn các quyết định này?

**Đóng băng bố cục trước trang trí.** Nó làm lộ lỗi sửa nhầm ngay trong phát triển. Kiểm thử vẫn so dữ liệu trước/sau, vì freeze không thay thế kiểm tra ranh giới.

**Tuyến chính đơn điệu.** Ta biết một bằng chứng kết nối đơn giản mà không kéo bài sang thuật toán mê cung phức tạp. Các nhánh chỉ là phụ. Đây không phải bộ sinh màn hấp dẫn đã hoàn thiện.

**Dùng số nguyên và phần nghìn.** Mật độ 300 nghĩa là so một số nguyên trong [0,999] với 300. Ta tránh thay đổi biểu diễn xác suất trong ví dụ. Điều này không bảo đảm chính xác 30% số ô có cây trong một bản đồ nhỏ.

**Dùng danh sách đầy đủ làm bằng chứng.** Fingerprint 32 bit chỉ tiện đọc log. Phép bằng nhau chính so JSON chuẩn hóa đầy đủ.

**Định danh palette bằng khóa tài nguyên.** Vị trí trong palette có ý nghĩa với lựa chọn ngẫu nhiên. Sắp xếp lại palette có thể đổi loài, nhưng không đổi presence, rotation hoặc bố cục. Nếu muốn loài cũng không đổi khi chèn mục mới, cần một hợp đồng chọn khác, ví dụ một phép xếp hạng ổn định theo asset ID, rồi kiểm thử riêng.

**Giới hạn đầu vào và số lần từ chối.** Ví dụ có trần kích thước, số bước nhánh và vòng lặp lấy số. Khi một nguồn không trả giá trị hợp lệ, dừng có lý do tốt hơn treo hoặc tự chèn giá trị thay thế.

### 7.3. Bộ sinh số trong mã không được hiểu nhầm

counter-mix32-v1 cộng một hằng số vào trạng thái 32 bit rồi trộn bằng phép XOR/dịch/nhân. Nó được ghi cụ thể để người học chạy lại cùng chương trình; không phải lời khuyên chọn một thuật toán tự chế cho dự án sản xuất. Không có kiểm định chất lượng thống kê, mật mã hay đánh giá tương quan giữa các seed trong bài.

Math.imul thực hiện phép nhân theo quy tắc 32 bit của ECMAScript; >>> 0 được dùng tại ranh giới biểu diễn không dấu. Thay Math.imul bằng phép nhân Number thông thường có thể làm mất các bit thấp của tích lớn trước khi ép về 32 bit. Cần giữ phép toán và golden vector, không chỉ tên hàm. [ECMAScript 2026: Math.imul](https://tc39.es/ecma262/2026/#sec-math.imul).

bounded dùng phương pháp loại phần dư trên miền từ 0 đến 2³² − 1. Nó tránh sai lệch do ánh xạ modulo trên một miền có số phần tử không chia hết cho n, dưới giả định nguồn từ 32 bit phù hợp. Nó không sửa chất lượng thống kê của nguồn. Sau 64 lần từ chối liên tiếp, hàm báo RNG_BUDGET. Đây là lỗi xác định, không phải kết quả “không có cây”.

### 7.4. Chạy chương trình

Lưu khối JavaScript sau thành một tệp thử nghiệm của riêng bạn và chạy bằng Node.js hiện đại có hỗ trợ Array.at. Không cần cài thư viện. Chương trình không tạo ảnh, không phát âm thanh, không kết nối mạng và không ghi tệp.

```javascript
"use strict";

const U32 = 0x100000000;
const RNG_ID = "counter-mix32-v1";
const DERIVE_ID = "fnv1a32-json-ascii-v1";
const LAYOUT_ID = "garden-layout-v1";
const DECOR_ID = "garden-decor-v1";
let checks = 0;

function check(ok, message) {
  checks++;
  if (!ok) throw new Error("CHECK: " + message);
}
function throws(fn, fragment) {
  let found = false;
  try { fn(); } catch (e) { found = String(e.message).includes(fragment); }
  check(found, "expected " + fragment);
}
function integer(n, lo, hi, label) {
  if (!Number.isSafeInteger(n) || n < lo || n > hi)
    throw new Error("INVALID_" + label);
  return n;
}
function exactKeys(o, names, label) {
  if (o === null || typeof o !== "object" || Array.isArray(o) ||
      Object.getPrototypeOf(o) !== Object.prototype)
    throw new Error("INVALID_" + label);
  const keys = Object.keys(o).sort();
  if (JSON.stringify(keys) !== JSON.stringify([...names].sort()))
    throw new Error("INVALID_" + label + "_KEYS");
}
function freeze(x) {
  if (x !== null && typeof x === "object") {
    Object.values(x).forEach(freeze);
    Object.freeze(x);
  }
  return x;
}
function ascii(s) {
  if (typeof s !== "string" || !/^[\x20-\x7e]{1,4096}$/.test(s))
    throw new Error("INVALID_NAMESPACE");
  return s;
}
function fnv1aAscii(s) {
  let h = 0x811c9dc5;
  for (let i = 0; i < s.length; i++) {
    const b = s.charCodeAt(i);
    if (b > 127) throw new Error("ASCII_ONLY");
    h = Math.imul(h ^ b, 0x01000193) >>> 0;
  }
  return h;
}
function derive(root, ...parts) {
  integer(root, 0, U32 - 1, "ROOT");
  if (parts.length === 0) throw new Error("EMPTY_NAMESPACE");
  parts.forEach(ascii);
  return fnv1aAscii(JSON.stringify([DERIVE_ID, root, ...parts]));
}
function bounded(next, n) {
  integer(n, 1, U32, "BOUND");
  const limit = U32 - (U32 % n);
  for (let attempt = 0; attempt < 64; attempt++) {
    const r = integer(next(), 0, U32 - 1, "RANDOM_WORD");
    if (r < limit) return r % n;
  }
  throw new Error("RNG_BUDGET");
}
function stream(seed, saved = null) {
  integer(seed, 0, U32 - 1, "SEED");
  let state = seed, draws = 0;
  if (saved !== null) {
    exactKeys(saved, ["algorithm", "state", "draws"], "STATE");
    if (saved.algorithm !== RNG_ID) throw new Error("RNG_VERSION");
    state = integer(saved.state, 0, U32 - 1, "STATE_WORD");
    draws = integer(saved.draws, 0, Number.MAX_SAFE_INTEGER - 1, "DRAWS");
  }
  const next = () => {
    if (draws >= Number.MAX_SAFE_INTEGER - 1) throw new Error("DRAW_BUDGET");
    state = (state + 0x9e3779b9) >>> 0;
    let z = state;
    z = Math.imul(z ^ (z >>> 16), 0x21f0aaad);
    z = Math.imul(z ^ (z >>> 15), 0x735a2d97);
    draws++;
    return (z ^ (z >>> 15)) >>> 0;
  };
  return Object.freeze({
    next,
    int: n => bounded(next, n),
    snapshot: () => ({algorithm: RNG_ID, state, draws})
  });
}
function layoutConfig(c) {
  exactKeys(c, ["width", "height", "branchAttempts", "branchLength"], "LAYOUT_CONFIG");
  return {
    width: integer(c.width, 6, 30, "WIDTH"),
    height: integer(c.height, 6, 30, "HEIGHT"),
    branchAttempts: integer(c.branchAttempts, 0, 100, "BRANCH_ATTEMPTS"),
    branchLength: integer(c.branchLength, 0, 30, "BRANCH_LENGTH")
  };
}
function configWire(c) {
  return JSON.stringify([c.width, c.height, c.branchAttempts, c.branchLength]);
}
function index(x, y, w) { return y * w + x; }
function coord(i, w) { return [i % w, Math.floor(i / w)]; }
function cellId(x, y) { return "cell:" + x + "," + y; }
function layoutInputKey(l) {
  return JSON.stringify([LAYOUT_ID, RNG_ID, DERIVE_ID, l.rootSeed, configWire(l.config)]);
}
function generateLayout(rootSeed, input) {
  integer(rootSeed, 0, U32 - 1, "ROOT");
  const config = layoutConfig(input), {width:w, height:h} = config;
  const route = stream(derive(rootSeed, LAYOUT_ID, "main", configWire(config)));
  const branch = stream(derive(rootSeed, LAYOUT_ID, "branches", configWire(config)));
  let x = 1, y = 1;
  const main = [[x, y]], floor = new Set([index(x, y, w)]);
  while (x !== w - 2 || y !== h - 2) {
    if (x === w - 2) y++;
    else if (y === h - 2) x++;
    else if (route.int(2) === 0) x++;
    else y++;
    main.push([x, y]);
    floor.add(index(x, y, w));
  }
  const dirs = [[1,0], [0,1], [-1,0], [0,-1]];
  for (let a = 0; a < config.branchAttempts; a++) {
    [x, y] = main[branch.int(main.length)];
    for (let s = 0; s < config.branchLength; s++) {
      const [dx, dy] = dirs[branch.int(dirs.length)];
      const nx = x + dx, ny = y + dy;
      if (nx <= 0 || ny <= 0 || nx >= w - 1 || ny >= h - 1) continue;
      x = nx; y = ny;
      floor.add(index(x, y, w));
    }
  }
  const l = {
    schema: "grid-v1", algorithm: LAYOUT_ID, rootSeed, config,
    start: [1,1], exit: [w-2,h-2], main,
    floor: [...floor].sort((a,b) => a-b)
  };
  validateLayout(l);
  return freeze(l);
}
function validateLayout(l) {
  exactKeys(l, ["schema","algorithm","rootSeed","config","start","exit","main","floor"], "LAYOUT");
  if (l.schema !== "grid-v1" || l.algorithm !== LAYOUT_ID)
    throw new Error("LAYOUT_VERSION");
  integer(l.rootSeed, 0, U32-1, "ROOT");
  const c = layoutConfig(l.config), w=c.width, h=c.height;
  const point = p => {
    if (!Array.isArray(p) || p.length !== 2) throw new Error("INVALID_POINT");
    integer(p[0],1,w-2,"POINT_X"); integer(p[1],1,h-2,"POINT_Y");
  };
  point(l.start); point(l.exit);
  if (JSON.stringify(l.start)!=="[1,1]" ||
      JSON.stringify(l.exit)!==JSON.stringify([w-2,h-2]))
    throw new Error("ENDPOINT");
  if (!Array.isArray(l.main) || l.main.length !== w+h-5 ||
      !Array.isArray(l.floor) || l.floor.length > (w-2)*(h-2))
    throw new Error("INVALID_ARRAY");
  const floor=new Set(), seenMain=new Set();
  for (const i of l.floor) {
    integer(i,0,w*h-1,"FLOOR_INDEX");
    const [x,y]=coord(i,w); point([x,y]);
    if (floor.has(i)) throw new Error("DUPLICATE_FLOOR");
    floor.add(i);
  }
  for (let k=0;k<l.main.length;k++) {
    const p=l.main[k]; point(p);
    const i=index(p[0],p[1],w);
    if (!floor.has(i) || seenMain.has(i)) throw new Error("MAIN_FLOOR");
    seenMain.add(i);
    if (k>0) {
      const q=l.main[k-1], dx=p[0]-q[0], dy=p[1]-q[1];
      if (!((dx===1 && dy===0)||(dx===0 && dy===1))) throw new Error("MAIN_STEP");
    }
  }
  if (JSON.stringify(l.main[0])!==JSON.stringify(l.start) ||
      JSON.stringify(l.main.at(-1))!==JSON.stringify(l.exit))
    throw new Error("MAIN_ENDPOINT");
  const reached=new Set([index(...l.start,w)]), queue=[...reached];
  for(let at=0;at<queue.length;at++) {
    const [x,y]=coord(queue[at],w);
    for(const [dx,dy] of [[1,0],[-1,0],[0,1],[0,-1]]) {
      const nx=x+dx,ny=y+dy;
      if(nx<0||ny<0||nx>=w||ny>=h) continue;
      const n=index(nx,ny,w);
      if(floor.has(n)&&!reached.has(n)){ reached.add(n);queue.push(n); }
    }
  }
  if(reached.size!==floor.size) throw new Error("DISCONNECTED_FLOOR");
  return true;
}
function canonicalLayout(l) {
  validateLayout(l);
  return JSON.stringify([l.schema,l.algorithm,l.rootSeed,
    [l.config.width,l.config.height,l.config.branchAttempts,l.config.branchLength],
    l.start,l.exit,l.main,[...l.floor].sort((a,b)=>a-b)]);
}
function decorConfig(c) {
  exactKeys(c, ["version","densityPermille","palette","extraSpeciesDraws"], "DECOR_CONFIG");
  if(c.version!==DECOR_ID) throw new Error("DECOR_VERSION");
  integer(c.densityPermille,0,1000,"DENSITY");
  integer(c.extraSpeciesDraws,0,16,"EXTRA_DRAWS");
  if(!Array.isArray(c.palette)||c.palette.length<1||c.palette.length>32)
    throw new Error("INVALID_PALETTE");
  const ids=c.palette.map(id=>{
    if(typeof id!=="string"||!/^[a-z][a-z0-9-]{0,31}$/.test(id))
      throw new Error("INVALID_ASSET_ID");
    return id;
  });
  if(new Set(ids).size!==ids.length) throw new Error("DUPLICATE_ASSET");
  return {version:c.version,densityPermille:c.densityPermille,palette:ids,
    extraSpeciesDraws:c.extraSpeciesDraws};
}
function candidates(l) {
  const occupied=new Set(l.floor), out=[], w=l.config.width, h=l.config.height;
  for(let y=1;y<h-1;y++) for(let x=1;x<w-1;x++)
    if(!occupied.has(index(x,y,w))) out.push([x,y]);
  return out;
}
function generateDecor(l,input,order="forward",subset=null) {
  validateLayout(l); const c=decorConfig(input), key=layoutInputKey(l);
  if(order!=="forward"&&order!=="reverse") throw new Error("ORDER");
  let cells=candidates(l);
  if(subset!==null) {
    if(!Array.isArray(subset)||subset.some(s=>typeof s!=="string")||
       new Set(subset).size!==subset.length) throw new Error("SUBSET");
    const valid=new Set(cells.map(([x,y])=>cellId(x,y)));
    if(subset.some(s=>!valid.has(s))) throw new Error("SUBSET");
    const wanted=new Set(subset); cells=cells.filter(([x,y])=>wanted.has(cellId(x,y)));
  }
  if(order==="reverse") cells.reverse();
  const result=[];
  for(const [x,y] of cells) {
    const id=cellId(x,y);
    const source=channel=>stream(derive(l.rootSeed,c.version,key,id,channel));
    const presence=source("presence");
    if(presence.int(1000)>=c.densityPermille) continue;
    const species=source("species"), rotation=source("rotation");
    for(let n=0;n<c.extraSpeciesDraws;n++) species.next();
    result.push({
      id:"plant@"+id, cell:id,
      species:c.palette[species.int(c.palette.length)],
      quarterTurn:rotation.int(4), solid:false
    });
  }
  result.sort((a,b)=>a.id<b.id?-1:a.id>b.id?1:0);
  return freeze(result);
}
function makeTicket(l,input) {
  validateLayout(l); const d=decorConfig(input);
  return {
    schema:"repro-v1", rng:RNG_ID, derive:DERIVE_ID, layout:LAYOUT_ID,
    rootSeed:l.rootSeed, config:{...l.config}, decor:d,
    assets:"garden-props-v1", model:"node-data-only",
    layoutWire:canonicalLayout(l)
  };
}
function replayTicket(t) {
  exactKeys(t,["schema","rng","derive","layout","rootSeed","config","decor",
    "assets","model","layoutWire"],"TICKET");
  if(t.schema!=="repro-v1"||t.rng!==RNG_ID||t.derive!==DERIVE_ID||
     t.layout!==LAYOUT_ID||t.assets!=="garden-props-v1"||
     t.model!=="node-data-only") throw new Error("TICKET_VERSION");
  if(typeof t.layoutWire!=="string"||t.layoutWire.length>30000)
    throw new Error("INVALID_WITNESS");
  const l=generateLayout(t.rootSeed,t.config);
  if(canonicalLayout(l)!==t.layoutWire) throw new Error("REPLAY_MISMATCH");
  return {layout:l,decor:generateDecor(l,t.decor)};
}
const cfg={width:12,height:8,branchAttempts:8,branchLength:4};
const basic={version:DECOR_ID,densityPermille:300,
  palette:["fern","flower","moss"],extraSpeciesDraws:0};
const richer={...basic,densityPermille:850,
  palette:["fern","flower","moss","reed"],extraSpeciesDraws:5};

check(fnv1aAscii("")===0x811c9dc5,"FNV empty vector");
check(fnv1aAscii("hello")===0x4f9f2cab,"FNV hello vector");
const golden=stream(1), words=Array.from({length:5},()=>golden.next());
check(JSON.stringify(words)===JSON.stringify([1580013426,350525680,3524174333,3011703609,643872864]),"RNG golden vector");
check(derive(7,"ab","c")!==derive(7,"a","bc"),"framed tuple fixture");
throws(()=>derive(-1,"layout"),"INVALID_ROOT");
throws(()=>derive(1,"cây"),"INVALID_NAMESPACE");
throws(()=>generateLayout(1,{...cfg,width:5}),"INVALID_WIDTH");
throws(()=>generateLayout(1,{...cfg,extra:true}),"INVALID_LAYOUT_CONFIG_KEYS");
throws(()=>stream(1,{algorithm:"unknown",state:2,draws:0}),"RNG_VERSION");
const r=stream(123);r.next();r.next(); const saved=r.snapshot(), expected=r.next();
check(stream(999,saved).next()===expected,"state continuation");
let injected=[U32-1,7];
check(bounded(()=>injected.shift(),10)===7,"reject overflowing remainder");
throws(()=>bounded(()=>U32-1,10),"RNG_BUDGET");
check(bounded(()=>U32-1,U32)===U32-1,"full u32 bound");
throws(()=>bounded(()=>0,0),"INVALID_BOUND");

for(let seed=0;seed<128;seed++) {
  const l=generateLayout(seed,cfg), wire=canonicalLayout(l);
  check(canonicalLayout(generateLayout(seed,{...cfg}))===wire,"same layout");
  check(l.main.length===15,"monotone witness length");
  const a=generateDecor(l,basic), b=generateDecor(l,richer);
  check(canonicalLayout(l)===wire,"decor does not mutate floor");
  check(JSON.stringify(a)===JSON.stringify(generateDecor(l,basic,"reverse")),"order independent");
  const allowed=candidates(l).map(([x,y])=>cellId(x,y));
  const half=allowed.filter((_,n)=>n%2===0);
  check(JSON.stringify(generateDecor(l,basic,"reverse",half))===
    JSON.stringify(a.filter(p=>half.includes(p.cell))),"subset stable");
  const changed=generateDecor(l,{...basic,extraSpeciesDraws:8});
  check(JSON.stringify(a.map(p=>[p.id,p.quarterTurn]))===
    JSON.stringify(changed.map(p=>[p.id,p.quarterTurn])),"species draws isolated");
  for(const p of b) {
    const m=/^cell:(\d+),(\d+)$/.exec(p.cell), x=Number(m[1]),y=Number(m[2]);
    check(!l.floor.includes(index(x,y,cfg.width)),"decoration not on floor");
    check(p.solid===false,"noncolliding decor policy");
  }
  check(generateDecor(l,{...basic,densityPermille:0}).length===0,"zero density");
  check(generateDecor(l,{...basic,densityPermille:1000}).length===allowed.length,"full density");
  const ticket=JSON.parse(JSON.stringify(makeTicket(l,basic)));
  const replay=replayTicket(ticket);
  check(canonicalLayout(replay.layout)===wire,"ticket layout");
  check(JSON.stringify(replay.decor)===JSON.stringify(a),"ticket decor");
}
const demo=generateLayout(20261217,cfg), before=canonicalLayout(demo);
const a=generateDecor(demo,basic), b=generateDecor(demo,richer);
const ticket=makeTicket(demo,basic);
throws(()=>{demo.floor.push(1);},"extensible");
throws(()=>generateDecor(demo,{...basic,palette:["fern","fern"]}),"DUPLICATE_ASSET");
throws(()=>generateDecor(demo,basic,"reverse",["cell:1,1"]),"SUBSET");
throws(()=>replayTicket({...ticket,rng:"future"}),"TICKET_VERSION");
throws(()=>replayTicket({...ticket,rootSeed:20261218}),"REPLAY_MISMATCH");
const reordered={...demo,floor:[...demo.floor].reverse()};
check(canonicalLayout(reordered)===before,"canonical floor order");
check(canonicalLayout(demo)===before,"final no mutation");
console.log(JSON.stringify({
  rootSeed:demo.rootSeed,mainNodes:demo.main.length,floorCells:demo.floor.length,
  decorBefore:a.length,decorAfter:b.length,
  layoutUnchanged:canonicalLayout(demo)===before,
  reverseStable:JSON.stringify(a)===JSON.stringify(generateDecor(demo,basic,"reverse")),
  layoutFingerprint:fnv1aAscii(before).toString(16).padStart(8,"0"),
  checks
},null,2));
```

### 7.5. Kết quả đã đối chiếu

Với đúng chương trình trên, phần JSON cuối là:

```json
{
  "rootSeed": 20261217,
  "mainNodes": 15,
  "floorCells": 21,
  "decorBefore": 9,
  "decorAfter": 37,
  "layoutUnchanged": true,
  "reverseStable": true,
  "layoutFingerprint": "329ffa6c",
  "checks": 8977
}
```

Đây là kết quả của mô hình dữ liệu trong bài, không phải đo đạc engine. Tập kiểm thử chạy 128 seed từ 0 đến 127 cùng các ca đầu vào sai, tái hiện và đóng băng. Con số checks gồm nhiều kiểm tra theo từng cây, nên có thể đổi nếu bạn cố ý đổi thuật toán hoặc dữ liệu kiểm thử.

Những điều cần đọc đúng:

- 21 là số ô sàn, không phải chiều dài tuyến chính. Tuyến chính có 15 nút.
- 39 ô nội thất còn lại là ứng viên trang trí; 9 và 37 không phải các tỷ lệ phải đúng ở mọi seed.
- Fingerprint chỉ là nhãn chẩn đoán ngắn của chuỗi bố cục. Hai fingerprint giống không chứng minh hai bố cục giống.
- layoutUnchanged được tạo bằng so sánh chuỗi bố cục đầy đủ, không bằng fingerprint.
- reverseStable so sánh danh sách cây đã sắp theo ID, không so thứ tự tạo object trong scene.
- Việc sinh nhiều cây hơn không chứng minh hình ảnh sẽ đẹp hơn, không che lối hoặc chạy đủ nhanh trên thiết bị mục tiêu.

### 7.6. Đọc các lớp trong chương trình

| Nhóm hàm | Trách nhiệm | Không làm thay |
|---|---|---|
| integer, exactKeys | Chặn sai miền và sai schema cơ bản | Xác thực dữ liệu không tin cậy ở quy mô sản xuất |
| derive | Ánh xạ tuple kỹ thuật sang seed con | Bảo đảm không có va chạm hoặc độc lập thống kê |
| stream | Sở hữu trạng thái PRNG riêng | Nguồn mật mã hay chứng minh chất lượng ngẫu nhiên |
| bounded | Quy tắc lấy số trong một miền hữu hạn | Cân bằng thiết kế hoặc đúng tỷ lệ trên mẫu nhỏ |
| generateLayout | Sinh sàn/tuyến chính và nhánh | Cửa khóa, checkpoint bắt buộc, navmesh vật lý |
| validateLayout | Kiểm tra hợp đồng lưới của ví dụ | Khả năng chơi của mọi cơ chế trong game |
| generateDecor | Sinh cây theo ô và kênh | Nạp prefab, collider hoặc xử lý callback engine |
| canonicalLayout | Chuẩn hóa dữ liệu cần so sánh | Chuẩn JSON phổ quát cho mọi đối tượng |
| makeTicket/replayTicket | Ghi và kiểm tra khả năng tái hiện | Save game, xác thực tác giả hoặc migration phiên bản |

canonicalLayout không phải một thư viện canonical JSON tổng quát. Nó chỉ xử lý schema hữu hạn này: số nguyên, chuỗi ASCII cố định và các mảng xác định. Danh sách floor được sắp theo số chỉ mục; thứ tự main được giữ vì thứ tự đi có ý nghĩa. Nếu sau này thêm cửa, cờ nhiệm vụ hoặc trọng số, phải đưa những phần gameplay đó vào biểu diễn chuẩn hóa và phiên bản schema.

Thử nghiệm cũng không yêu cầu mọi seed khác nhau phải tạo màn khác nhau. Một bộ sinh có thể hợp lệ nhưng nhiều seed tạo cùng bố cục. Đó là câu hỏi về độ đa dạng, tách biệt với câu hỏi “đổi cây có làm xê dịch đường không”.

## 8. Kiểm thử hồi quy theo quan hệ, không chỉ theo một ảnh chụp

### 8.1. Một ảnh golden giải quyết được gì?

Golden vector PRNG trong mã dùng seed 1 và khóa năm đầu ra:

| Lần lấy | Từ 32 bit mong đợi |
|---|---:|
| 1 | 1580013426 |
| 2 | 350525680 |
| 3 | 3524174333 |
| 4 | 3011703609 |
| 5 | 643872864 |

Nếu vector này sai sau một lần chuyển ngôn ngữ hoặc sửa phép toán, chưa nên kiểm tra cây hay bố cục. Tầng số học đã khác. Golden không chứng minh nguồn có thống kê tốt; nó chỉ là kiểm tra câu trả lời đã biết.

Một golden layout cho seed 20261217 giúp phát hiện thay đổi đầu ra cụ thể. Nhưng chỉ có golden đó thì một lỗi phụ thuộc kích thước hoặc thứ tự tải vẫn có thể lọt qua.

### 8.2. Kiểm thử biến đổi đầu vào có kiểm soát

Ta cần các quan hệ sau:

1. **Lặp lại:** cùng seed/cấu hình/bản mã tạo cùng chuỗi bố cục.
2. **Thay cây:** đổi density/palette/extraSpeciesDraws không đổi bố cục.
3. **Đảo duyệt:** tập ô giống nhau nhưng thứ tự duyệt ngược cho cùng kết quả theo ID.
4. **Sinh tập con:** kết quả của các ô được tải giống đúng phần lọc từ bản đầy đủ.
5. **Tách thuộc tính:** thêm số ở species không đổi presence và rotation.
6. **Phiếu tái hiện:** serialize rồi parse phiếu không làm mất dữ kiện cần phát lại.
7. **Từ chối phiên bản lạ:** không “cố chạy” một thuật toán chưa biết.
8. **Bắt lỗi đầu vào:** seed âm, chiều rộng ngoài miền, asset trùng hoặc tập ô không hợp lệ đều báo lỗi.
9. **Không sửa snapshot:** gọi trang trí không được thay sàn hoặc tuyến chính.
10. **Kiểm tra hình học lưới:** mọi cây của chính sách này nằm ngoài sàn.

Đây là kiểm thử theo quan hệ biến đổi: không phải lúc nào cũng cần biết trước mọi loại cây, nhưng biết điều gì không được đổi khi chỉ sửa một miền.

Không biến “chạy qua 128 seed” thành chứng minh trên mọi seed 32 bit. Tập kiểm thử là tập hồi quy hữu ích, không thay thế lý luận về luồng dữ liệu. Lý do chính cho việc bố cục không đổi là generateLayout không nhận đầu vào trang trí, còn generateDecor không sửa layout. Kiểm thử hỗ trợ phát hiện việc triển khai đi ngược lý do đó.

### 8.3. Chọn ca biên có chủ đích

Các seed 0 và 2³² − 1 đều là đầu vào hợp lệ của stream học tập; đừng ép seed bằng >>> 0 trước khi xác minh. Làm vậy sẽ biến −1 thành một seed khác hoặc 2³² thành 0 một cách âm thầm.

Nên thêm vào bộ hồi quy của dự án:

- Bản đồ nhỏ nhất và lớn nhất được hỗ trợ.
- Không nhánh, không bước nhánh.
- Mật độ 0 và 1000 phần nghìn.
- Palette một phần tử.
- Palette có ID trùng hoặc ID sai định dạng.
- Tập con rỗng và tập con chứa ô không phải ứng viên.
- Bố cục được đọc lại từ dữ liệu không đóng băng.
- Một tập floor bị đảo thứ tự nhưng không đổi nội dung.
- Một đoạn main bị đảo thứ tự, vốn phải bị từ chối.
- Phiếu đúng schema nhưng sai layoutWire.
- Nguồn giả luôn rơi vào vùng bị bounded từ chối.
- Bản mã mới cố giữ tên phiên bản cũ nhưng golden cũ không còn khớp.

Một lỗi kiểm thử không nên được sửa bằng cách cập nhật expected ngay lập tức. Trước hết xác định thay đổi có nằm trong miền được cho phép hay không. Nếu muốn đổi bố cục, đó có thể là một thay đổi hợp lệ cần phiên bản mới. Nếu chỉ thêm màu lá, việc đổi expected của sàn là che giấu hồi quy.

## 9. Phiếu tái hiện: “seed bao nhiêu?” là câu hỏi chưa đủ

### 9.1. Các lớp dữ kiện cần giữ

Một báo cáo “seed 20261217 bị kẹt” thiếu nhiều thông tin. Phiếu tối thiểu nên phân biệt:

| Lớp | Ví dụ trong bài | Lý do cần |
|---|---|---|
| Schema phiếu | repro-v1 | Biết cách đọc trường |
| Root seed | 20261217 | Khởi tạo phép dẫn xuất |
| Thuật toán RNG | counter-mix32-v1 | Khóa quy tắc sinh từ |
| Dẫn xuất tên | fnv1a32-json-ascii-v1 | Khóa mã hóa và hash |
| Thuật toán bố cục | garden-layout-v1 | Khóa cách tiêu thụ số |
| Cấu hình bố cục | 12, 8, 8, 4 | Khóa miền và các vòng lặp |
| Cấu hình trang trí | version, density, palette, extra draws | Tái hiện phần hình ảnh dữ liệu |
| Bộ tài nguyên | garden-props-v1 | Gắn khóa loài với bộ asset |
| Môi trường mô hình | node-data-only | Không ngộ nhận đã chạy engine |
| Bằng chứng bố cục | layoutWire đầy đủ | Phát hiện replay lệch |

Trong game thật cần bổ sung build ID, phiên bản engine/thư viện, nền tảng mục tiêu, cấu hình có tác động, mã lỗi và có thể bản chụp dữ liệu đã chuẩn hóa. Có log seed nhưng thiếu phiên bản bộ sinh chỉ đủ để bắt đầu hỏi, chưa đủ để tái hiện chính xác.

Asset ID ổn định không có nghĩa nội dung asset ổn định. Cùng ID “fern” nhưng bản mới có collider hoặc mesh lớn hơn có thể làm thay đổi gameplay/độ dễ đọc mà layoutWire không đổi. Hãy tách phiên bản nội dung và đánh giá bản dựng thật, không chỉ tên trong palette.

### 9.2. Dùng schema chặt để lộ nhầm cấu hình

exactKeys trong ví dụ từ chối khóa lạ. Nếu cấu hình viết nhầm densityPerMille thay vì densityPermille, mã không lặng lẽ bỏ qua để dùng mặc định. Đây là lựa chọn giúp chẩn đoán trong bài.

Trong một pipeline sản xuất có migration, bạn có thể chấp nhận nhiều schema. Khi đó phải có đường chuyển đổi được định danh và kiểm thử, không phải bỏ qua các trường chưa hiểu. Trường bị bỏ có thể chính là trường làm một lối đi bị chặn.

replayTicket từ chối phiên bản không biết hoặc layoutWire không khớp. Nó không tự sinh lại bằng phiên bản mới rồi báo “đã phục hồi”. Muốn hỗ trợ nội dung cũ có ba lựa chọn rõ ràng:

1. Giữ bộ sinh cũ và cấu hình/tài nguyên phù hợp để phát lại.
2. Lưu snapshot bố cục đã sinh thay vì chỉ lưu seed.
3. Chuyển đổi dữ liệu có kiểm thử và thông báo ý nghĩa thay đổi.

Không phải dự án nào cũng cần lưu toàn bộ layoutWire trong mọi save. Nó hữu ích như bằng chứng trong bài và trong bộ fixture. Với dữ liệu lớn, có thể lưu snapshot ở kho chẩn đoán rồi dùng digest mạnh để tra cứu, nhưng digest không thay thế kiểm tra quyền truy cập hay tính xác thực.

### 9.3. Seed và state phục vụ hai thời điểm khác nhau

Tái tạo toàn bộ màn từ đầu thường dùng seed + phiên bản + cấu hình. Tiếp tục một nguồn đang chạy từ giữa chừng có thể cần state.

Trong stream(seed, saved), khi saved khác null, state và draws trong snapshot là điểm tiếp tục; tham số seed không được dùng để quay về đầu. Test cố tình truyền seed 999 cùng snapshot để chứng minh điều đó. Đây là một API học tập cho trạng thái đã kiểm soát, không phải lời mời chấp nhận state tùy ý từ tệp không tin cậy.

Nếu một bộ sinh bố cục dở dang có thêm stack tìm kiếm, tập ô đã thăm và chỉ số vòng lặp, chỉ lưu state RNG không đủ để tiếp tục. Phải lưu toàn bộ trạng thái thuật toán hoặc sinh lại từ đầu. Ngược lại, cây theo ô trong bài có thể dẫn xuất lại trực tiếp nên không cần giữ state dài hạn cho từng bụi.

Với RNG engine, cần tuân thủ hợp đồng riêng. Chẳng hạn tài liệu Godot 4.5 phân biệt seed và state, đồng thời lưu ý không gán state tùy ý; state phải đến từ trạng thái đã lưu của chính bộ sinh. Không lấy API restore đơn giản trong bài để suy ra có thể gán bất kỳ số nào cho RNG engine. [Godot 4.5: RandomNumberGenerator](https://docs.godotengine.org/en/4.5/classes/class_randomnumbergenerator.html).

## 10. Đưa vào engine mà không làm mất sự tách biệt

### 10.1. Một adapter tốt không quyết định lại kết quả

Trình tự gợi ý:

1. Nhận phiếu sinh với ID phiên chạy rõ ràng.
2. Sinh/xác minh dữ liệu bố cục ở tầng thuần.
3. Chốt snapshot và xuất dữ liệu va chạm, tìm đường theo hợp đồng của dự án.
4. Sinh danh sách cây bằng khóa ổn định.
5. Nạp tài nguyên theo asset ID, không theo thứ tự thư mục.
6. Lắp tài nguyên vào vị trí dữ liệu đã quyết định.
7. Xác minh collider, vùng che khuất và ngân sách của bản dựng.
8. Chỉ công bố scene sẵn sàng sau các xác nhận cần thiết.

Không đặt một lời gọi RNG toàn cục trong callback “asset vừa tải xong” để chọn loại cây. Thứ tự hoàn tất tải có thể thay đổi theo cache, thiết bị và mạng. Loài nên được quyết định trước; callback chỉ lắp đúng đề xuất đã được giao.

Nếu prefab tự random trong hàm khởi tạo, cần cho nó đầu vào trình bày riêng đã xác định hoặc một nguồn thuộc quyền của chính instance. Việc nó gọi RNG engine toàn cục có thể không sửa layout đã đóng băng ở lượt hiện tại, nhưng vẫn làm lệch những hệ thống khác hoặc lần sinh sau.

### 10.2. Luồng song song không có quyền đổi danh tính

Per-cell derivation giúp tác vụ trang trí chạy theo thứ tự khác. Nó chưa giải quyết:

- Hai tác vụ cùng công bố một ID hai lần.
- Callback cũ lắp vật thể sau khi scene đã bị thay.
- Tài nguyên cùng ID nhưng khác manifest.
- Renderer nhận dữ liệu chưa hoàn tất.
- Một hệ thống engine sửa lại transform vì collider hoặc parent scale.
- Khác biệt số học khi chuyển mã sang ngôn ngữ khác.

Bổ sung một result ticket gồm generationId, layout identity và decor revision. Khi công bố, xác minh ticket còn hiện hành. Một hệ thống giữ bản đồ instance theo ID để việc lắp lại có chính sách rõ ràng: thay thế, cập nhật hoặc từ chối, không nhân đôi vô hạn.

Cần có kiểm thử tích hợp thật cho hủy tải, chuyển scene, object pool, mất tài nguyên và lắp lại vùng. Chương trình Node không thực hiện những thao tác đó.

### 10.3. Dùng instance RNG riêng trong Godot

Godot có các hàm ngẫu nhiên toàn cục và lớp RandomNumberGenerator với seed/state riêng cho từng instance. Điều này hỗ trợ biểu đạt quyền sở hữu. Nhưng tài liệu cũng nêu thuật toán bên dưới là chi tiết triển khai; không cam kết một seed engine sẽ cho cùng nội dung qua mọi bản nâng cấp. [Godot 4.5: hướng dẫn sinh số ngẫu nhiên](https://docs.godotengine.org/en/4.5/tutorials/math/random_number_generation.html).

Các bước áp dụng là:

- Tạo instance cho đúng miền công việc.
- Khởi tạo seed tại thời điểm bắt đầu một lượt sinh xác định.
- Không gọi randomize ở mỗi ô hay mỗi callback để “tránh bị trùng”.
- Không giữ một instance dùng chung giữa layout và decor.
- Nếu yêu cầu replay bền qua phiên bản, khóa một thuật toán/định dạng riêng đã kiểm thử hoặc lưu snapshot nội dung.

Ví dụ JavaScript không cung cấp một seed để bạn gán vào Godot rồi kỳ vọng cùng đường đi. Các phép toán, chuẩn hóa và cách lấy số đều phải được chuyển đúng; thay PRNG bằng Godot RNG là một thuật toán khác cần golden riêng.

### 10.4. Trang trí “không va chạm” vẫn có thể làm màn khó chơi hơn

Giữ nguyên danh sách ô đi được là một tiêu chí cần, chưa đủ:

- Cây quá cao có thể che lối ra hoặc nhân vật.
- Nền quá nhiều chi tiết làm biển chỉ dẫn khó đọc.
- Màu lá trùng màu gợi ý khiến người chơi khó phân biệt.
- Hiệu ứng gió mạnh có thể gây khó chịu cho một số người chơi.
- Số instance tăng có thể làm giảm tốc độ khung hình, ảnh hưởng thao tác.

Vì vậy cần kiểm tra hình ảnh, khả năng tiếp cận và hiệu năng trên bản dựng mục tiêu. Đừng sửa bố cục chỉ để che lỗi collider của một prefab trang trí. Xác định đúng miền gây vấn đề, sửa đúng ranh giới và thêm ca hồi quy tương ứng.

## 11. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân có thể | Cách kiểm tra và sửa |
|---|---|---|
| Cùng seed nhưng đường khác sau khi thêm cây | Dùng chung instance hoặc derive seed bằng cách lấy số tuần tự | Log khóa nguồn; dẫn xuất theo tên, không theo vị trí khởi tạo |
| Main khác khi chỉ đổi decor config | Decor version/palette bị đưa vào khóa layout | So cấu trúc khóa đầu vào; chỉ giữ tham số thực sự thuộc layout |
| Tải vùng từ phải sang trái làm cây đổi | Một stream tuần tự chung cho toàn bộ decor | Derive theo cell ID rồi so tập con/đảo thứ tự |
| Thêm xoay lá làm loài đổi ở hàng loạt ô | Các thuộc tính tiêu thụ chung chuỗi và thêm draw ở đầu | Tách kênh cần ổn định hoặc chấp nhận đổi có phiên bản |
| Thêm một loài làm mọi cây đổi | Chọn bằng chỉ số palette nên phép chia miền đã đổi | Ghi palette có thứ tự; đừng hứa ổn định loài nếu chưa có thuật toán khác |
| Hai vùng có cùng cây bất thường | Seed con trùng, ID lặp hoặc reuse instance | Giữ tuple gốc để chẩn đoán, kiểm tra ID và chọn khóa/PRNG phù hợp |
| Bố cục log nói giống nhưng bản dựng bị chặn | Prefab “cây” có collider hoặc script gameplay | Xác minh adapter/collider thật; không dùng tag dữ liệu thay bằng chứng tích hợp |
| Hash giống nên bỏ qua khác biệt sàn | Dùng fingerprint 32 bit thay phép so đầy đủ | So canonicalLayout hoặc dữ liệu trường cụ thể trong fixture |
| Khôi phục giữa chừng cho số tiếp theo sai | Nhầm seed với state hoặc thiếu trạng thái thuật toán | Chọn rõ replay từ đầu hay continue; lưu đủ trạng thái cần thiết |
| Chuyển ngôn ngữ làm RNG khác | Nhân/ép dấu/tràn số khác hoặc đổi mã hóa tên | Khóa golden PRNG/derive trước khi so bố cục |
| Engine mới không tái hiện được màn cũ | Dựa vào chi tiết RNG hoặc thứ tự asset engine | Khóa phiên bản hoặc snapshot; không âm thầm dùng phiên bản mới |
| Bấm sinh lại làm mất lỗi | Chỉ ghi seed hiện tại sau khi đã thay thế | Lưu phiếu lỗi trước retry, kèm phiên bản và đầu ra chuẩn hóa |
| Seed âm được chấp nhận như một seed khác | Ép >>> 0 trước validation | Từ chối đầu vào ngoài miền, không tự chuyển đổi |
| Chương trình treo khi nguồn giả lỗi | Rejection sampling không có trần hoặc nguồn trả sai | Giới hạn, báo RNG_BUDGET; không đổi sang giá trị tùy ý |
| Đường không đổi nhưng khó nhìn | Chỉ kiểm tra logic, chưa xem hình ảnh | Thử bản dựng với mật độ mới, camera, tương phản, reduced motion |
| Đổi tên hiển thị làm mọi cây xáo trộn | Namespace dùng văn bản bản địa hóa | Tách ID kỹ thuật ổn định khỏi nhãn cho người đọc |

Log seed/state có thể hữu ích nhưng cũng có thể rất nhiều. Không cần ghi mọi draw của mọi cây trong bản phát hành. Có thể log tên miền, phiên bản, số lần gọi tổng hợp, ID ca và phiếu tái hiện khi lỗi; bật trace chi tiết có giới hạn trong bản phát triển. Việc bật log không được tự gọi next để “in thử số tiếp theo”.

## 12. Bài thực hành

Mỗi bài dùng đầu vào riêng; không cộng dồn thay đổi của bài trước. Các bài có mã có thể thêm vào cuối chương trình đã chạy thành công, trước hoặc sau phần in JSON tùy nhu cầu. Nếu thêm check, tổng checks sẽ tăng; không cập nhật kết quả chuẩn gốc để che sự khác nhau này.

### Bài 1 — Chỉ ra chỗ tiêu thụ bị lệch

Một nguồn duy nhất cho dãy 10, 20, 30, 40, 50, 60. Lịch cũ là:

1. Chọn hướng đầu.
2. Chọn loài cây.
3. Chọn hướng tiếp.
4. Chọn góc cây.

Lịch mới chèn “chọn biến thể lá” ngay sau chọn loài cây.

Yêu cầu:

- Ghi giá trị của hai quyết định hướng trước/sau.
- Nêu vì sao reset cùng root seed không giải quyết kiến trúc này.
- Đề xuất hai lớp tách để vừa giữ bố cục vừa giữ góc cây khi thêm thuộc tính loài.

Đầu ra là bảng ánh xạ lời gọi và một sơ đồ quyền sở hữu, không cần suy luận hướng thực tế từ các số tượng trưng.

### Bài 2 — Đếm ứng viên khi không có nhánh

Dùng seed 20261217, width 12, height 8, branchAttempts 0, branchLength 4. Dùng một palette ["fern"] và densityPermille 1000.

Yêu cầu:

- Tính số bước/cạnh và số nút tuyến chính.
- Tính số ô bên trong, số ô sàn và số ứng viên trang trí.
- Viết kiểm tra số cây và kiểm tra loài của mọi cây.
- Giải thích vì sao số cây không phải số ô toàn lưới trừ số sàn.

Không cần đoán hình dạng tuyến chính, vì kết quả đếm không phụ thuộc vào cách xếp các bước ngang/dọc của mô hình.

### Bài 3 — Chỉ đổi species

Dùng cấu hình bố cục và basic của chương trình chính. Tạo a với extraSpeciesDraws 0 và b với extraSpeciesDraws 8; không đổi density hay palette.

Yêu cầu:

- Viết phép so danh sách ID và góc xoay giữa a và b.
- Nêu những thuộc tính bắt buộc giữ và những thuộc tính được phép đổi.
- Giải thích vì sao không nên viết kiểm tra “ít nhất một loài phải đổi” cho mọi seed hoặc palette.

Đầu ra là kiểm tra quan hệ đúng trên 32 seed từ 0 đến 31, không chỉ một seed.

### Bài 4 — Tiếp tục stream, không quay về đầu

Tạo stream(1), lấy hai số rồi lưu snapshot. Lấy tiếp một số làm kỳ vọng. Tạo một stream mới bằng stream(999, snapshot).

Yêu cầu:

- Ghi số tiếp theo mong đợi của stream mới.
- So với stream(1) mới hoàn toàn ở lần lấy đầu.
- Giải thích tham số 999 có ý nghĩa gì khi có saved.
- Nêu hai thứ khác ngoài state RNG có thể cần nếu muốn tiếp tục một thuật toán layout bị ngắt giữa vòng lặp.

Không dùng snapshot giả tự đặt để suy luận hợp đồng state của một engine khác.

### Bài 5 — Phiếu hợp lệ, phiên bản lạ và bằng chứng lệch

Dùng demo và basic của chương trình chính. Tạo phiếu bằng makeTicket rồi JSON.stringify/parse.

Xét độc lập ba ca:

A. Phiếu giữ nguyên.

B. Phiếu đổi rng thành "future".

C. Phiếu giữ rootSeed/cấu hình, nhưng đổi layoutWire thành "[]".

Yêu cầu ghi kết quả hoặc tên lỗi của từng ca, rồi nêu vì sao một công cụ không được tự nâng phiếu B sang phiên bản hiện hành và báo replay thành công.

### Bài 6 — Chỉ tải một vùng cây

Sinh layout với seed 7 và cfg gốc. Lấy danh sách ứng viên bằng candidates. Chọn các ô có x < 6, đổi thành cell ID. So:

- Sinh đầy đủ bằng basic rồi lọc các cây có cell thuộc tập vừa chọn.
- Sinh trực tiếp tập con đó theo thứ tự reverse.

Yêu cầu:

- Viết kiểm tra JSON của hai kết quả bằng nhau.
- Thêm một ca tập con rỗng.
- Thêm một ca tập con chứa cell:1,1.
- Nêu ID bổ sung cần cho callback nếu sau đó bạn tải prefab bất đồng bộ và chuyển scene trước khi tải xong.

Không cần có engine hay hình ảnh để giải phần dữ liệu. Không được kết luận đã kiểm tra việc hủy nạp asset chỉ từ bài này.

<details>
<summary>Đáp án và hướng tự đối chiếu</summary>

**Bài 1.** Hướng đầu vẫn nhận 10. Hướng tiếp từng nhận 30, nay nhận 40. Reset cùng seed chỉ phát lại cùng chuỗi; nó không đưa 30 trở lại đúng công việc nếu lịch tiêu thụ đã đổi. Tách nguồn main/branches của layout khỏi decor. Trong decor, tách species khỏi rotation và presence tại ranh giới cần ổn định. Nếu muốn ổn định khi đổi thứ tự ô, cần thêm khóa theo cell ID; chỉ hai stream toàn cục chưa đủ.

**Bài 2.** Có 9 bước ngang + 5 bước dọc = 14 cạnh; 15 nút. Số ô nội thất là (12 − 2) × (8 − 2) = 60. Không có nhánh nên sàn có 15 ô khác nhau, còn 45 ứng viên. Mật độ 1000 chọn cả 45. Mọi cây có species là fern vì palette chỉ một phần tử. Ô viền ngoài không phải ứng viên, nên không lấy 96 − 15. Đoạn kiểm tra có thể tạo cfg riêng với branchAttempts: 0; không sửa cfg đang dùng ở ca khác.

**Bài 3.** Với từng seed, lấy hai danh sách từ cùng layout. So a.map(p => [p.id, p.quarterTurn]) với ánh xạ tương ứng của b sau khi JSON hóa. Chúng phải bằng nhau. Presence và rotation giữ nguyên; species được phép đổi. Với palette một loại, species không thể đổi; ngay cả nhiều loại, một vài lần rút khác vẫn có thể tình cờ cho cùng loại. Vì thế “mọi seed phải có ít nhất một cây đổi loài” là yêu cầu không thuộc hợp đồng.

**Bài 4.** Hai số đầu của stream(1) là 1580013426 và 350525680. Số tiếp theo là 3524174333. Stream mới hoàn toàn từ seed 1 lại cho 1580013426 ở lần lấy đầu. Khi saved được cung cấp, snapshot quyết định state/draws để tiếp tục; 999 không phải seed khởi tạo lại trạng thái đó. Một thuật toán layout dở dang còn có thể cần chỉ số bước, tập sàn đã sinh, hàng đợi tìm kiếm hoặc stack quay lui. State RNG không tự chứa chúng.

**Bài 5.** A phát lại được cùng layout và decor. B báo TICKET_VERSION trước khi cố diễn giải bằng thuật toán lạ. C báo REPLAY_MISMATCH vì chuỗi vừa sinh không thể bằng "[]". Nếu tự thay phiên bản B, kết quả có thể là nội dung mới chứ không phải phục hồi nội dung cũ; báo thành công sẽ đánh tráo ý nghĩa replay. Giữ bộ sinh cũ, dùng snapshot hoặc migration có kiểm thử là những lựa chọn phải được nêu tường minh.

**Bài 6.** Tạo ids từ candidates(l).filter(([x]) => x < 6).map(([x,y]) => cellId(x,y)). Dùng new Set(ids) để lọc kết quả đầy đủ, rồi so với generateDecor(l, basic, "reverse", ids). Hai danh sách đều đã được sắp theo ID. Tập con [] cho []; cell:1,1 phải báo SUBSET vì đó là sàn bắt đầu, không phải ứng viên cây. Callback engine cần ít nhất danh tính lượt sinh/scene, layout identity và decor revision hoặc ticket tương đương; khi callback trả về, phải xác minh các giá trị còn khớp trước công bố. Thêm token vào giấy thiết kế không có nghĩa đã kiểm thử adapter thật.

</details>

## 13. Câu hỏi tự kiểm tra

1. Hai RNG riêng có bảo đảm không tương quan thống kê không?
2. Vì sao hash tuple theo JSON vẫn không loại bỏ mọi va chạm seed?
3. Tại sao cùng cell ID nhưng layout khác không nhất thiết là cùng một thực thể?
4. Trong ví dụ, đổi branchAttempts có được phép đổi main không?
5. Nếu hai fingerprint bố cục bằng nhau, bước kiểm tra tiếp theo là gì?
6. Tại sao mật độ 300 không buộc đúng 30% số ứng viên trong một màn nhỏ?
7. Vì sao RNG của engine phải có kiểm thử/phiên bản riêng dù ví dụ JavaScript chạy ổn?
8. Bố cục chuẩn hóa không đổi nhưng người chơi không thấy lối ra: kiểm tra lớp nào trước?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. **Không.** Tách instance chỉ tách trạng thái được tiêu thụ; hai máy cùng seed còn có thể trả cùng chuỗi. Các kiểm thử ổn định không chứng minh độc lập thống kê, nên không gán tính chất của PCG hoặc Random123 cho bộ sinh học tập.
2. **JSON chỉ giữ ranh giới thành phần, không mở rộng miền hash.** Hai tuple không còn bị nối mơ hồ thành cùng văn bản, nhưng hàm 32 bit vẫn chỉ có 2³² đầu ra và vẫn có thể va chạm. Giữ khóa gốc khi chẩn đoán và không dùng seed con làm ID duy nhất.
3. **ID ô cần phạm vi bố cục/lượt sinh.** Cùng tọa độ có thể thuộc căn phòng khác sau khi đổi kích thước, thuật toán hoặc gốc. Instance và callback cần thêm layout identity, scene/generation cùng revision liên quan để không nhận nhầm dữ liệu cũ.
4. **Có.** Mã dùng toàn bộ configWire trong khóa main và branches, nên đổi branchAttempts được phép đổi main. Tách instance ngăn nhánh tiêu thụ trạng thái của main, không tự tách tập tham số; muốn giữ main phải đổi hợp đồng khóa và kiểm thử.
5. **So chuỗi bố cục chuẩn hóa đầy đủ hoặc các trường gameplay tương ứng.** Fingerprint 32 bit chỉ phục vụ log, có thể trùng cho dữ liệu khác. Nếu có khác biệt hợp lệ, cần phiên bản/schema và expected mới được giải thích, không bỏ qua vì nhãn hash giống.
6. **Vì 300 là xác suất chọn của từng ứng viên trong mô hình, không phải chỉ tiêu số lượng toàn màn.** Một mẫu hữu hạn có thể lệch khỏi 30%; nếu cần đúng số cây thì phải dùng thuật toán chọn số lượng cụ thể và hợp đồng khác. Không suy chất lượng thống kê của nguồn chỉ từ tỷ lệ một màn.
7. **Vì nguồn engine có thuật toán, state và cách lấy miền riêng.** Thay Math.imul hoặc đổi PRNG có thể đổi golden và mọi quyết định sau đó; Godot còn ghi thuật toán dưới là chi tiết triển khai. Khóa phiên bản, kiểm tra golden/adapter hoặc giữ snapshot thay vì suy tương thích từ ví dụ Node.
8. **Kiểm tra lớp trình bày và adapter thực tế trước.** Xem cây/mesh, bóng đổ, collider, occlusion, tương phản, camera và hiệu năng trên build mục tiêu. Dữ liệu sàn giống chỉ chứng minh bất biến của mô hình lưới, không chứng minh người chơi nhìn, đọc hoặc thao tác được.

</details>

## 14. Checklist nghiệm thu

- [ ] Root seed có miền, kiểu và quy tắc đọc rõ ràng.
- [ ] Các nguồn bố cục không nhận cấu hình trang trí.
- [ ] Seed con được dẫn xuất bằng tên ổn định, không bằng thứ tự cấp phát.
- [ ] Tuple kỹ thuật có mã hóa ranh giới và phiên bản rõ ràng.
- [ ] Trang trí không giữ tham chiếu sửa được vào bố cục.
- [ ] Khóa ô không phụ thuộc thứ tự scene tree hoặc văn bản dịch.
- [ ] Các thuộc tính cần ổn định có kênh riêng được kiểm thử.
- [ ] Đảo thứ tự và sinh tập con cho kết quả đúng theo ID.
- [ ] Hồi quy so dữ liệu bố cục đầy đủ, không chỉ hash.
- [ ] Phiếu tái hiện có thuật toán, cấu hình, phiên bản và bằng chứng cần thiết.
- [ ] Phiên bản không hỗ trợ bị từ chối hoặc migration rõ ràng.
- [ ] Collider, occlusion, font/biển chỉ dẫn và hiệu năng được kiểm tra trong build thật trước khi kết luận thay đổi chỉ là hình ảnh.

## 15. Tài liệu tham khảo

Các nguồn sau được kiểm tra khi biên soạn. Mã nhà kính, tên counter-mix32-v1, bộ fixture và các kết quả 9/37 cây là mô hình tự chứa của bài; không phải mã chuẩn hoặc benchmark được các nguồn dưới đây chứng nhận.

1. [Godot 4.5 — RandomNumberGenerator](https://docs.godotengine.org/en/4.5/classes/class_randomnumbergenerator.html): seed/state, giới hạn phụ thuộc thuật toán bên dưới và cách khôi phục state theo hợp đồng của engine.
2. [Godot 4.5 — Random number generation](https://docs.godotengine.org/en/4.5/tutorials/math/random_number_generation.html): phân biệt hàm toàn cục với instance có trạng thái riêng. Đối chiếu đúng phiên bản engine của dự án.
3. [PCG — Using the C++ implementation](https://www.pcg-random.org/using-pcg-cpp.html): ví dụ một họ RNG có khái niệm stream được định nghĩa cụ thể; không suy rộng sang mọi phép cộng seed.
4. [RFC 9923 — FNV Non-Cryptographic Hash Algorithm](https://www.rfc-editor.org/rfc/rfc9923.html): công thức, các hằng FNV và giới hạn phi mật mã/va chạm; tài liệu thông tin, không phải bảo đảm ứng dụng.
5. [ECMAScript 2026 — Math.imul](https://tc39.es/ecma262/2026/#sec-math.imul): quy tắc số học 32 bit cần giữ khi chuyển hoặc refactor ví dụ.
6. [D. E. Shaw Research — Random123](https://github.com/DEShawResearch/random123): mô hình nguồn theo khóa/bộ đếm và bộ kiểm thử của thư viện; một hướng chuyên sâu khi cần kiểm soát truy vấn ngẫu nhiên ở quy mô lớn. Thuật toán học tập trong bài không phải một triển khai Random123.
