# Thực hành nghiệm thu bước chốt đơn có thay đổi địa chỉ vào phút cuối

> **Trọng tâm bài học:** Nghiệm thu một lần chốt đơn khi khách thay nơi nhận sát thời điểm xác nhận, nối đúng phiên bản giỏ, địa chỉ, báo giá, giữ hàng, thực thu và quyền hoàn từng đơn vị. **Nguyên tắc cốt lõi:** Không biến một bản khách chưa đồng ý thành cam kết mới, không để gửi lại tạo thêm đơn hoặc quyền, và không viết lại phân bổ tiền lịch sử chỉ vì địa chỉ hay giỏ hiện tại đã thay đổi.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Đối chiếu phiên bản giỏ, nơi nhận, báo giá và bản đồng ý để xác định một yêu cầu có đủ căn cứ được nhận hay không.
2. Tính và giải thích chênh lệch giá hàng, phạm vi mã, phí tiêu chuẩn, phụ phí và hỗ trợ khi đổi vùng nhận.
3. Viết tiêu chí nghiệm thu cho phản hồi đánh giá tới sai thứ tự, gửi lại yêu cầu, xung đột nội dung và hai khách cùng cần hàng cuối.
4. Phân biệt hạn báo giá, hạn nhận ưu đãi mới và hạn chờ thu để xử lý đơn đã nhận hoặc khoản tiền đến muộn đúng nhánh.
5. Đối soát quyền hoàn theo từng đơn vị đã mua, bao gồm khoản đang chờ, hoàn lặp và tồn hàng trả chưa được kiểm định.

## 1. Bài toán nghiệm thu: khách đổi nơi nhận, không chỉ đổi một chuỗi chữ

Khách đã xem tổng tiền, chuẩn bị xác nhận mua rồi chọn một địa chỉ nhận khác. Nếu hệ thống chỉ thay dòng địa chỉ trong bản tóm tắt, số tiền có thể vẫn thuộc vùng cũ, mã giảm không còn đúng phạm vi, một mặt hàng không giao được và kho đang giữ hàng không phục vụ nơi mới. Ngược lại, tính lại tất cả nhưng vẫn để nút xác nhận gửi bản cũ cũng không tạo ra một giao dịch đúng.

Bài thực hành này yêu cầu nghiệm thu **một quyết định mua có nơi nhận thay đổi sát thời điểm chấp nhận đơn**. Kết quả phải giải thích được khách đồng ý bản nào, cửa hàng chấp nhận hàng gì, giao đến đâu, thu bao nhiêu và còn phải hoàn bao nhiêu khi chỉ trả một món. Một thông báo “đã cập nhật địa chỉ” hoặc một tổng tiền trông hợp lý chưa đủ làm bằng chứng.

Trong thương mại điện tử, địa chỉ là đầu vào của ít nhất bốn quyết định:

- Nơi nào và dịch vụ nào có thể thực hiện từng phần hàng.
- Giá, ưu đãi và quyền hỗ trợ giao nào còn đủ điều kiện.
- Nguồn hàng nào có thể được dành cho lần mua này.
- Thông tin nào phải được khách xác nhận và lưu vào đơn.

Không phải mọi thay đổi chữ đều buộc áp một biểu phí khác. Sửa ghi chú chỉ đường trong cùng địa chỉ đã xác định có thể không đổi vùng phục vụ. Tuy nhiên, hệ thống vẫn cần biết trường nào đổi, tác động nào được kiểm lại và vì sao kết quả tiền hoặc nguồn giữ không đổi. Không lấy “cùng quận” hoặc “cùng tổng tiền” làm bằng chứng duy nhất rằng cam kết mua là như cũ.

Bài học không thiết kế lại toàn bộ biểu mẫu checkout, cơ chế vận chuyển hay cổng thanh toán. Những phần đó chỉ xuất hiện tại nơi chúng làm đổi điều kiện nhận đơn, số tiền hoặc quyền lợi khách hàng. Các chính sách bên dưới là **giả định học tập được công bố**, không phải quy tắc áp dụng mặc định cho mọi cửa hàng.

## 2. Bộ dữ kiện cố định cho ca chính

### 2.1. Tập hàng khách muốn mua

Một khách hạng Vàng đang chốt giỏ `G-117`. Toàn bộ bốn đơn vị hàng bên dưới được chọn để mua trong lần này. Giỏ không có hàng lưu mua sau, không có quà và không sử dụng điểm hay số dư mua hàng. Tiền tính bằng đồng Việt Nam, làm tròn đến một đồng khi cần.

| Dòng giỏ | Đơn vị để đối chiếu | Số lượng | Giá trước giảm mỗi đơn vị | Tổng trước giảm | Yêu cầu thực hiện |
|---|---|---:|---:|---:|---|
| L-A | A-1, A-2 | 2 | 300.000đ | 600.000đ | Bình tiêu chuẩn, cùng quy cách |
| L-B | B-1 | 1 | 400.000đ | 400.000đ | Túi cách nhiệt, cần đúng vùng phục vụ |
| L-C | C-1 | 1 | 200.000đ | 200.000đ | Cốc tiêu chuẩn |
| **Tổng hàng** | **4 đơn vị** | **4** | — | **1.200.000đ** | Không được tự giảm lượng khi đổi nơi nhận |

`A-1` và `A-2` là ký hiệu đơn vị phục vụ phân bổ, nhận hàng và trả hàng. Không bắt buộc giao diện bán lẻ phải hiện các ký hiệu này; bằng chứng nghiệm thu phải nối được một đơn vị được trả về phần tiền của chính nó.

### 2.2. Hai nơi nhận và một vùng không phục vụ đủ giỏ

Dữ liệu địa chỉ dùng nhãn giả lập, không dùng địa chỉ hay số điện thoại người thật.

| Bản nơi nhận | Người nhận/liên hệ | Vùng đã xác định | Tình trạng phục vụ | Cách dùng trong bài |
|---|---|---|---|---|
| D1, phiên bản 7 | Người nhận R1, liên hệ hợp lệ | Z1 | Đủ A, B, C; nguồn W1 | Nơi nhận đang có trước thay đổi |
| D2, phiên bản 8 | Người nhận R2, liên hệ hợp lệ | Z2 | Đủ A, B, C; nguồn W2 | Nơi nhận khách chủ động chọn ở ca chính |
| D3, phiên bản 9 | Người nhận R3, liên hệ hợp lệ | Z3 | Không có phương án phục vụ B | Nhánh độc lập để thử chặn nhận đơn |

Địa chỉ được coi là đủ dữ liệu khi phần nhận diện vùng, chi tiết cần giao, người nhận và phương thức liên hệ đều đã hợp lệ theo quy tắc của ca. Một nhãn “Địa chỉ mới” trong sổ địa chỉ không thay thế bản nội dung cụ thể cần dùng cho giao dịch.

Khách có thông tin chủ thể chứng từ riêng `HD1`. Chuyển từ R1 sang R2 **không tự sửa HD1**, không tự đổi người mua hoặc hạng Vàng. Nếu khách muốn đổi cả thông tin chứng từ thì đó là đầu vào khác, cần ghi nhận và xử lý theo phạm vi riêng.

### 2.3. Giá, mã và phí theo từng vùng

Chỉ một mã được chọn cho một báo giá. Không cộng mã cũ và mã mới.

| Điều kiện | Nơi nhận Z1 | Nơi nhận Z2 |
|---|---|---|
| Mã được dùng trong ca | M120 | M80 |
| Giảm hàng | 120.000đ | 80.000đ |
| Nền xét ngưỡng | Tổng hàng trước mã, gồm A/B/C | Tổng A/B trước mã, không gồm C |
| Ngưỡng | Từ 1.000.000đ | Từ 900.000đ |
| Tập nhận giảm | A/B/C | A/B |
| Phí giao tiêu chuẩn | 30.000đ | 70.000đ |
| Phụ phí vùng | 0đ | 20.000đ |
| Hỗ trợ giao của hạng Vàng | Tối đa 30.000đ phí tiêu chuẩn khi hàng ròng từ 1.000.000đ | Tối đa 40.000đ phí tiêu chuẩn khi hàng ròng từ 1.100.000đ |
| Khoản không được hỗ trợ | Không có ở ca này | Phụ phí vùng 20.000đ |

M120 không được dùng cho Z2, dù bản cũ đã từng hiển thị mã hợp lệ. M80 không phải tự động thay thế: hệ thống có thể đề xuất, nhưng bản mới phải chỉ rõ mã và phần tiền để khách lựa chọn. Ca chính giả định khách chọn M80 sau khi thấy thay đổi.

Tại thời điểm chấp nhận ca chính, mỗi mã và quyền hỗ trợ giao còn một lượt hợp lệ dành cho khách. Cơ chế nhận đơn phải kiểm soát lượt đó cùng nguồn hàng; nút được bấm không có nghĩa lượt đã được dành thành công.

### 2.4. Các mốc và giới hạn của ca

Toàn bộ mốc trong bài theo UTC+7, cùng ngày học tập. Khoảng hiệu lực dùng quy ước **gồm mốc bắt đầu, không gồm mốc kết thúc**.

- Lúc 10:00, Q1 được lập cho D1 v7; Q1 hết hiệu lực lúc 10:04.
- Lúc 10:01, khách chọn D2 v8; trong lúc chờ tính lại, chưa được gửi xác nhận mua theo Q1/D1.
- Lúc 10:01:20, Q2 được lập cho D2 v8 và có hạn đến 10:04.
- M80 nhận cam kết mới đến trước 10:03; chấp nhận lúc đúng 10:03 không còn đủ điều kiện nếu không có căn cứ bảo lưu khác.
- Lúc 10:02, ca chính chấp nhận Q2, tạo O-117 và giữ đủ hàng để chờ thu đến 10:10.
- Lúc 10:05, ca chính xác nhận thu đủ, trong hạn chờ thu của O-117.

Giả định của ca là giá và quyền đã được chấp nhận trong O-117 được bảo lưu trong cửa sổ chờ thu hợp lệ. Vì vậy M80 kết thúc nhận mới lúc 10:03 và báo giá nguồn hết hiệu lực lúc 10:04 **không tự hủy O-117 đã chấp nhận lúc 10:02**. Khi thu đủ hợp lệ, phần giữ chuyển sang nghĩa vụ thực hiện đơn; tác vụ hết chờ thu cũ không được giải phóng lượng đó lúc 10:10.

Những nhánh khác phải nêu mốc riêng và bắt đầu từ điểm rẽ rõ ràng. Không cộng khoản thu muộn của nhánh không thực hiện vào tiền thu/giao/trả của ca chính.

## 3. Chuẩn bị nghiệm thu và xác định đúng điều cần quan sát

### 3.1. Phân biệt bốn loại phiên bản

Một checkout có thể cùng lúc liên quan phiên bản giỏ, nơi nhận, báo giá và nội dung được đồng ý. Không gộp tất cả thành “bản mới nhất” rồi mất liên kết.

- **Giỏ G-117 v17:** thể hiện tập L-A × 2, L-B × 1, L-C × 1 được chọn.
- **D1 v7 hoặc D2 v8:** thể hiện nội dung nơi nhận dùng để đánh giá vùng và khả năng phục vụ.
- **Q1 hoặc Q2:** thể hiện kết quả tính và căn cứ điều kiện, gồm phân bổ theo đơn vị, phí và hỗ trợ.
- **Bản chấp thuận C2:** liên kết khách, G-117 v17, D2 v8 và đúng Q2. Đây chưa phải bằng chứng cửa hàng đã nhận đơn.

Khi đơn được chấp nhận, O-117 cần lưu bản thông tin đã chốt. Nếu khách sửa D2 trong sổ địa chỉ thành một nơi khác ở ngày hôm sau, đơn không được tự đổi theo liên kết sống đến sổ địa chỉ.

### 3.2. Bằng chứng cần lấy ở mỗi bước

Bộ kiểm thử cần quan sát được, qua đầu ra nghiệp vụ hoặc màn hình hỗ trợ phù hợp:

1. Tập hàng được chọn và số lượng trước/sau thay đổi.
2. Nội dung nơi nhận và vùng được xác định cho chính bản ấy.
3. Căn cứ mã, nền xét ngưỡng, tập nhận giảm và các cấu phần phí.
4. Bản khách đã nhìn thấy và đồng ý, không chỉ thời điểm bấm nút.
5. Kết quả chấp nhận: một đơn nào, lượng giữ nào, quyền nào đã được dùng/giữ.
6. Thu thực sự thành công, khoản hoàn đang chờ và khoản hoàn đã xong.

Một ảnh chụp tổng tiền mới không chứng minh được nguồn giữ hoặc bản đồng ý. Một bản ghi đơn có D2 cũng chưa chứng minh khách không bị thu theo D1. Phải nối các đầu ra bằng cùng ý định giao dịch và cùng đơn.

### 3.3. Dữ liệu ban đầu phải sạch nhưng không che ngoại lệ

Ca chính bắt đầu khi chưa có lần xác nhận mua nào được nhận và chưa có khoản thu nào. Tồn W2 đủ A:2/B:1/C:1, trong đó B chỉ còn đúng một đơn vị có thể cam kết. Không có giữ cũ của giỏ này ở W1. Nhờ vậy, kết quả giữ W2 sau đổi nơi nhận có thể kiểm được trực tiếp, không bị trộn với một giao dịch thử trước.

Ở các nhánh gửi lại, giữ cũ hoặc thu muộn, phải tạo lại dữ kiện đầu vào theo mô tả nhánh. Không tự “dọn” một giao dịch chưa rõ kết quả để làm cho ca dễ chạy. Trạng thái chưa rõ chính là điều cần nghiệm thu.

### 3.4. Sơ đồ quyết định khi nơi nhận thay đổi

Sơ đồ dưới đây mô tả các kết quả nghiệp vụ cần quan sát, không ấn định công nghệ hoặc coi một thao tác trên màn hình là cam kết giữ hàng thành công. Mỗi lần đánh giá phải gắn với chính lần chọn còn hiện hành.

```mermaid
flowchart TD
    A["Khách chọn D2 thay D1"] --> B["Ngừng xác nhận D2 bằng Q1; giữ tập mua"]
    B --> C{"Kết quả đánh giá thuộc lần chọn hiện hành?"}
    C -->|Không| D["Bỏ qua phản hồi cũ; không đổi nơi nhận hiện hành"]
    C -->|Có| E{"Đủ phương án phục vụ toàn bộ tập mua?"}
    E -->|Không| F["Chặn nhận toàn giỏ; giải thích món không phục vụ"]
    E -->|Có| G["Trình Q2 với địa chỉ, mã, phân bổ và phí mới"]
    G --> H{"Khách đồng ý đúng Q2 và D2?"}
    H -->|Chưa| I["Chưa gửi xác nhận; không tạo nghĩa vụ mua"]
    H -->|Có| J["Xin chấp nhận cùng bản; kiểm hạn, quyền và nguồn"]
    J --> K{"Kết quả chấp nhận?"}
    K -->|Đã nhận đủ| L["Một O-117; giữ đúng lượng; chốt Q2 và D2"]
    K -->|Xác nhận chưa nhận| M["Không báo thành công; xử lý phần giữ tạm theo bằng chứng"]
    K -->|Chưa rõ| N["Đọc lại chính I-117; chưa tạo ý định khác"]
    N --> O{"Kết quả đối chiếu đã chắc chắn?"}
    O -->|Đã nhận đủ| L
    O -->|Chưa nhận| M
    O -->|Vẫn chưa rõ| N
    L --> P["Thu trong hạn; giao theo bản chốt; hoàn theo đơn vị lịch sử"]
```

Nhánh không phục vụ F không tự xóa B. Muốn mua A/C cần một tập chọn và bản đồng ý mới như mục 6.1. Nhánh chưa rõ N không phải thất bại: mục tiêu của đối chiếu là tìm kết quả của chính I-117, không gửi một cam kết mới để thử vận may. Nếu đã nhận mà khách muốn đổi địa chỉ tiếp, chuyển sang phạm vi sửa đơn ở mục 7.3.

## 4. Tự tính Q1 và Q2 trước khi chạy màn hình

### 4.1. Sổ Q1 tại Z1

Nền trước M120 là 1.200.000đ, đủ ngưỡng. M120 được chia tỷ lệ theo giá trước mã của các đơn vị A/B/C.

| Đơn vị | Trước mã | Phần M120 | Tiền hàng ròng |
|---|---:|---:|---:|
| A-1 | 300.000đ | 30.000đ | 270.000đ |
| A-2 | 300.000đ | 30.000đ | 270.000đ |
| B-1 | 400.000đ | 40.000đ | 360.000đ |
| C-1 | 200.000đ | 20.000đ | 180.000đ |
| **Tổng** | **1.200.000đ** | **120.000đ** | **1.080.000đ** |

Hàng ròng 1.080.000đ đủ ngưỡng hỗ trợ giao Z1. Phí tiêu chuẩn 30.000đ được hỗ trợ đủ 30.000đ, không có phụ phí. Tổng khách cần trả theo Q1 là **1.080.000đ**.

### 4.2. Sổ Q2 tại Z2

M120 không còn đúng phạm vi. Khách chọn M80, nền xét và nhận giảm chỉ gồm A/B: 600.000 + 400.000 = 1.000.000đ, đủ ngưỡng 900.000đ.

M80 chia cho A tổng 48.000đ và B 32.000đ; mỗi A nhận 24.000đ. C không được chia giảm chỉ vì cùng đơn.

| Đơn vị | Trước mã | Phần M80 | Tiền hàng ròng |
|---|---:|---:|---:|
| A-1 | 300.000đ | 24.000đ | 276.000đ |
| A-2 | 300.000đ | 24.000đ | 276.000đ |
| B-1 | 400.000đ | 32.000đ | 368.000đ |
| C-1 | 200.000đ | 0đ | 200.000đ |
| **Tổng** | **1.200.000đ** | **80.000đ** | **1.120.000đ** |

Hàng ròng Q2 là 1.120.000đ, đủ ngưỡng hỗ trợ Z2 1.100.000đ. Phần phí khách trả:

```text
Phí tiêu chuẩn Z2                         70.000đ
Phụ phí vùng                             20.000đ
Hỗ trợ phí tiêu chuẩn                    -40.000đ
Phí giao khách trả                        50.000đ
Hàng ròng                             1.120.000đ
Tổng nghĩa vụ                         1.170.000đ
```

Số cần chuyển qua ngân hàng trong ca này bằng tổng nghĩa vụ 1.170.000đ vì không có điểm đổi, số dư hoặc khoản đã trả khác. Nếu đổi giả định nguồn trả, cần tách nghĩa vụ mua với số còn cần chuyển, không gộp hai khái niệm.

### 4.3. Giải thích chênh lệch thay vì chỉ hiện tổng mới

Q2 tăng 90.000đ so với Q1:

- Hàng ròng tăng 40.000đ do M120 120.000đ được thay bằng M80 80.000đ.
- Phí giao khách trả tăng 50.000đ, từ 0đ lên 50.000đ.
- Giá trước giảm và số lượng không đổi; không có thêm hàng hoặc quà.

Cụm “phí giao tăng 90.000đ” là sai vì trộn thay đổi giảm hàng với phí. Cụm “mã của bạn đã thay đổi” mà không hiện M80, phạm vi và số tiền cũng chưa đủ để khách quyết định.

Phải kiểm thêm các bất biến: tổng giảm đơn vị bằng 80.000đ; tổng hàng ròng bằng 1.120.000đ; phí ròng 50.000đ; nghĩa vụ 1.170.000đ. Không được vừa trừ hỗ trợ trên từng dòng hàng vừa trừ lại ở cấp đơn.

## 5. Chạy ca chính từ thay địa chỉ đến đơn đã chấp nhận

### 5.1. Bước 1 — mở checkout với D1

Khách thấy Q1 cho G-117 v17, D1 v7 và tổng 1.080.000đ. Nút xác nhận, nếu được bật, chỉ có thể gửi chính bản này. Ca chưa phát sinh giữ hoặc thu.

Kết quả cần quan sát: địa chỉ cũ, tập mua và giá đang nhất quán. Không được hiện D2 từ sổ địa chỉ ở một vị trí trong khi phần phí vẫn ngầm thuộc D1.

### 5.2. Bước 2 — chọn D2 vào 10:01

Ngay khi lựa chọn D2 được ghi nhận, bản Q1 không còn là căn cứ để xác nhận **mua giao D2**. Trong thời gian chờ:

- Giữ nguyên tập ý định A:2/B:1/C:1.
- Nêu đang kiểm tra điều kiện cho nơi nhận mới hoặc trạng thái chờ tương đương.
- Không cho thao tác xác nhận dùng phối hợp D2 với Q1.
- Không tự giữ hàng W1 rồi ghi D2 để “chuyển kho sau”.

Một chính sách cho phép người dùng hủy thay đổi và quay về D1 có thể hợp lệ. Khi đó cần xác định lại bản D1/Q1 còn hiệu lực hay đã cần tính lại. Không lặng lẽ coi việc đóng hộp chọn địa chỉ là đã đồng ý tổng mới.

### 5.3. Bước 3 — nhận Q2 và chọn M80

Kết quả đánh giá cho D2 v8 xác nhận W2 có thể phục vụ đủ. M120 được giải thích không dùng cho vùng này. Khách chọn M80 trong các lựa chọn hợp lệ, sau đó nhìn bản Q2 hoàn chỉnh với hàng ròng, phí và tổng như mục 4.

Ca chính giả định lựa chọn mã đã được tính vào Q2 lúc 10:01:20. Nếu giao diện tách bước chọn mã sau đó, phải có phiên bản kết quả tương ứng và mốc mới; không gọi hai bản khác nhau cùng một Q2 để tiện đối chiếu.

### 5.4. Bước 4 — đồng ý Q2 và xác nhận mua

Khách đồng ý nội dung Q2/D2 v8. Lúc 10:02, yêu cầu `I-117` được chấp nhận khi bản, giá, vùng, mã, lượt hỗ trợ và nguồn hàng vẫn phù hợp.

Đầu ra thành công:

- Một O-117 giao D2 v8, không phải D1.
- Bản tiền đơn A-1/A-2/B-1/C-1 là 276.000/276.000/368.000/200.000đ.
- Phí tiêu chuẩn 70.000đ, phụ phí 20.000đ, hỗ trợ 40.000đ; khách chịu 50.000đ.
- Nghĩa vụ 1.170.000đ, thu thành công hiện tại 0đ.
- W2 giữ đúng A:2/B:1/C:1 cho O-117 đến 10:10 trong trạng thái chờ thu.
- M80 và lượt hỗ trợ được liên kết đúng một lần với giao dịch; không cấp thêm lượt vì khách đổi địa chỉ rồi bấm lại.

Nếu một bước nguồn lực không hoàn tất, không được trả thành công đầy đủ chỉ vì đã tạo được mã đơn. Đầu ra cần phân biệt chưa nhận, đã nhận đủ hoặc chưa rõ kết quả, và cho biết có phần giữ tạm nào đang chờ giải quyết.

### 5.5. Bước 5 — thu và thực hiện đơn

Lúc 10:05, ngân hàng xác nhận thực thu 1.170.000đ cho O-117. Báo giá nguồn đã quá 10:04 nhưng đơn đã được chấp nhận lúc 10:02 theo chính sách bảo lưu. Không tính lại theo giá hiện tại hoặc mất mã M80 nhận mới đã kết thúc.

Giữ chuyển sang phục vụ đơn. Khi xuất và giao đủ, lượng đã xuất không được đồng thời còn ghi là giữ chờ. Phiếu giao phải dùng D2 và đúng R2; chi tiết chứng từ vẫn theo HD1 nếu khách không yêu cầu thay đổi riêng.

### 5.6. Sổ đối chiếu ca chính

| Mốc | Bản và cam kết | Lượng tại W2 | Sổ tiền |
|---|---|---|---|
| 10:00 Q1 | D1 v7, chưa chấp nhận | Chưa giữ | Dự kiến 1.080.000đ, thu 0đ |
| 10:01 chọn D2 | Q1 không dùng cho nơi mới; chờ Q2 | Chưa giữ | Chưa có nghĩa vụ mua mới |
| 10:01:20 Q2 | D2 v8, M80, khách cần đồng ý | Chưa giữ theo chính sách ca | Dự kiến 1.170.000đ, thu 0đ |
| 10:02 chấp nhận | O-117/I-117, Q2/D2 v8 được chốt | Giữ A:2/B:1/C:1 | Nghĩa vụ 1.170.000đ, thu 0đ |
| 10:05 thu đủ | Đơn được phục vụ theo cam kết | Chuyển giữ sang thực hiện, không nhân lượng | Thu 1.170.000đ |
| Xuất và giao | D2/R2, HD1 không tự đổi | Xuất A:2/B:1/C:1; lượng xuất không còn giữ chờ | Thu ròng 1.170.000đ |
| Nhận trả B theo mục 10 | Dùng phân bổ B-1 trong O-117 | B về khu kiểm tra, chưa tăng hứa bán | Quyền hoàn 368.000đ |
| Hoàn thành công | Một R-B117, một nghĩa vụ tiền | Không đổi lượng A/C đã giao | Hoàn 368.000đ; thu ròng 802.000đ |

## 6. Những nhánh thay đổi địa chỉ cần chạy độc lập

### 6.1. Nơi mới không phục vụ một mặt hàng

Bắt đầu lại từ Q1, chọn D3/Z3 thay vì D2. Không có phương án giao B đến Z3. Hệ thống phải giữ được ý định B trong phần giải thích nhưng chặn xác nhận toàn bộ giỏ, không tự giảm B về 0 rồi thu một tổng khác.

Giả sử khách chủ động chọn mua A:2/C:1, để B ngoài lần mua này. Nhánh này quy định không có mã phù hợp cho phần chọn 800.000đ; phí tiêu chuẩn 80.000đ, phụ phí 20.000đ, hỗ trợ 0đ. Tổng mới là **900.000đ**. Đây là bản lựa chọn mới cần đồng ý; không phải tổng của ca D2 bị “bớt 400.000đ”.

Không được ghi B là đã giữ hoặc đã hủy đơn, vì chưa có cam kết đơn cho B ở nhánh này. Nếu khách không chọn phương án thay thế, kết quả đúng có thể là không nhận đơn và thu 0đ.

### 6.2. Đổi địa chỉ nhưng vẫn cùng vùng

Từ Q2 chưa chấp nhận, khách đổi chi tiết nơi nhận nhưng vùng vẫn Z2. Giả định cả dịch vụ và nguồn W2 vẫn đáp ứng, phí và mã không đổi. Tổng có thể vẫn 1.170.000đ.

Dù số tiền giữ nguyên, bản nơi nhận khác phải được phản ánh vào xác nhận. Cần ghi được kết quả kiểm lại không đổi vùng, không đổi nguồn, không đổi tiền. Không cho một sự đồng ý với địa chỉ nhà được dùng âm thầm để giao đến địa chỉ cơ quan chỉ vì cùng vùng.

Nếu chỉ sửa ghi chú chỉ đường không tác động điều kiện đã chốt, sản phẩm có thể chọn luồng xác nhận nhẹ hơn. Điều cần đặc tả là **phạm vi sửa và căn cứ không ảnh hưởng**, không phải một yêu cầu xin xác nhận lại mọi ký tự như nhau.

### 6.3. Khách chọn D2 rồi quay về D1

Yêu cầu đánh giá D2 và yêu cầu trở lại D1 có thể trả kết quả sai thứ tự. Kết quả D2 đến sau không được làm màn hình tự quay về D2, bật nút xác nhận cho Q2 hoặc ghi đè bản D1 hiện hành.

Hệ thống cần nhận ra lần chọn nào còn hiện hành. Nếu D1 được chọn lại sau khi Q1 không còn hiệu lực, không tái dùng Q1 chỉ vì địa chỉ giống cũ. Nếu Q1 vẫn đủ căn cứ dùng, việc dùng lại phải có căn cứ và đúng bản được trình bày. Cùng địa chỉ không tự bảo lưu một mã đã hết lượt hoặc hàng đã được giữ cho người khác.

### 6.4. Sửa sổ địa chỉ khi checkout đang mở

Sổ địa chỉ D2 được sửa ở thiết bị khác. Checkout đang hiển thị bản D2 v8. Sản phẩm phải chọn rõ chính sách: tiếp tục bản đã chọn nếu còn được phép, hoặc báo có thay đổi và yêu cầu đánh giá bản mới. Không tự trỏ đơn sang nội dung vừa được lưu mà không đối chiếu bản đồng ý.

Bằng chứng phải lưu được “đã chọn D2 v8” cùng nội dung cần giao. Một khóa sổ địa chỉ không đủ nếu bản ghi gốc có thể đổi hoặc bị xóa.

## 7. Địa chỉ thay đổi trong lúc xác nhận: phân xử ở ranh giới nhận đơn

### 7.1. Chưa có kết quả chấp nhận

Khách bấm I-117 theo Q2/D2 rồi ngay sau đó chọn D1 trên màn hình khác. Không được đoán rằng thao tác địa chỉ mới hơn luôn thắng một đơn đã có thể được nhận.

Có hai kết quả nghiệp vụ có thể được thiết kế, nhưng mỗi lần chạy phải cho một kết quả rõ:

- Sửa được chấp nhận trước: bản cũ không còn được nhận mới; I-117 phải bị từ chối theo bản cũ hoặc trả kết quả tương ứng chưa nhận. Khách xem và đồng ý bản mới trước khi tạo ý định khác.
- I-117 đã chấp nhận trước: O-117 vẫn có D2/Q2. Muốn đổi nơi giao là yêu cầu sửa đơn sau chấp nhận, không phải tiếp tục ghi vào checkout rồi giả vờ bản đơn luôn là D1.

Nếu I-117 chưa rõ kết quả do mất kết nối, không được tự tạo ý định thứ hai để né trạng thái đó. Phải đối chiếu chính I-117; nếu đã nhận thì trả đơn hiện có, nếu xác nhận chưa nhận thì mới cho người dùng tiếp tục theo chính sách bản mới.

### 7.2. Cùng yêu cầu, khác nội dung

Gửi lại I-117 với đúng Q2/D2 có thể trả cùng O-117 hoặc trạng thái hiện tại. Gửi I-117 nhưng đổi sang D1, đổi mã hoặc thay lượng là xung đột nội dung. Không nhận nó thành “đơn đã sửa” và không trả kết quả cũ theo cách khiến khách hiểu đơn giao D1.

Một ý định mới phải được nhận diện là mới, có bản đủ căn cứ riêng, đồng thời không tạo cam kết trùng với ý định cũ còn chưa rõ.

### 7.3. Không đánh đồng sửa checkout và sửa đơn

Sau khi đã nhận O-117, thay địa chỉ có thể đổi nguồn, phí, phương thức hoặc khả năng thực hiện. Quy trình sửa đơn cần xét trạng thái hàng, chính sách và sự đồng ý cần thiết. Không dùng lại luồng sửa giỏ để giải phóng hàng, tính lại giá các món hoặc thu thêm một cách ngầm định.

Trong ca chính, mọi yêu cầu sửa sau chấp nhận được đưa ra khỏi lần chạy chuẩn. Người nghiệm thu phải chỉ ra rằng bản checkout hiện tại và bản đơn có thể khác nhau mà không mâu thuẫn: một bản là ý định đang sửa, bản kia là cam kết đã được nhận.

## 8. Giữ tồn, giữ quyền và điều kiện hết hạn

### 8.1. Hai người cùng cần B cuối của W2

Giả sử khách khác cũng xin B cuối ở W2 giữa lúc Q2 được hiển thị và lúc I-117 xin chấp nhận. Cả hai có thể đã thấy “còn hàng”. Chỉ một giao dịch được cam kết B cuối.

Nếu giao dịch kia nhận B trước, I-117 không được thành công đủ giỏ. Không được mượn tồn W1 vốn không phục vụ D2 theo dữ kiện ca, tự bỏ B hoặc chuyển khách về D1 để giữ giá cũ. Phần A/C có thể được đề xuất riêng, nhưng cần một bản và lựa chọn mới.

Nếu I-117 nhận B trước, yêu cầu gửi lại không được giữ thêm B, A hoặc C. Kiểm thử phải đối chiếu tổng cam kết trên nguồn, không chỉ nhìn trạng thái riêng từng đơn.

### 8.2. Nơi cũ đã có giữ ở một nhánh khác

Đây là nhánh độc lập, không phải ca chính. Giả sử checkout có giữ W1 cho D1 theo chính sách riêng. Khi xin đổi sang D2/W2, cần xác định việc thay giữ:

- Giữ W1 không tự dùng để hứa giao D2.
- Không trừ thêm nhu cầu không có thật nếu hai phương án dùng chung một nguồn vật lý.
- Khi thay giữ thất bại, không được vừa mất chỗ cũ không có chủ ý vừa hiện bản mới như đã giữ thành công.
- Khi kết quả thay giữ chưa rõ, không được tiếp tục thay lần nữa hoặc tự tuyên bố cả hai giữ đều đã giải phóng.

Chính sách có thể giữ tạm phương án cũ trong lúc thử phương án mới, với giới hạn và mốc rõ. Bằng chứng cần cho thấy phần nào là giữ tạm, phần nào đã chuyển cho đơn và phần nào phải giải phóng; không suy từ số kho “dư” cuối cùng.

### 8.3. Ba hạn không thay thế nhau

Ở ca chính có hạn báo giá 10:04, hạn nhận M80 mới 10:03 và hạn chờ thu đơn 10:10. Chấp nhận lúc 10:02 hợp lệ. Chưa chấp nhận mà đến 10:03 thì M80 không còn nhận mới, dù Q2 chưa đến 10:04.

Nếu chỉ hiển thị “còn 2 phút” mà không biết đó là hạn nào, màn hình dễ tạo lời hứa sai. Nếu cần hiển thị một hạn chung để khách quyết định, nó phải phản ánh điều kiện hạn chế của chính hành động, đồng thời không thay bản ghi từng căn cứ phía sau.

Sau thu đủ 10:05, tác vụ hạn cũ 10:10 không được giải phóng A/B/C đã chuyển phục vụ O-117. Khi xuất, lượng đã xuất cũng không tiếp tục chiếm thêm một phần giữ chờ. Một đơn vị không được bị đếm hai lần ở hai nhãn trạng thái.

## 9. Thu tiền khi thông tin thay đổi hoặc kết quả đến muộn

### 9.1. Ca chính: thu đúng bản được chấp nhận

Một khoản ngân hàng 1.170.000đ được liên kết O-117 và Q2/D2 v8. Hai thông báo thành công của cùng khoản thu chỉ ghi nhận một lần. Không tính theo D1 vì khách bắt đầu checkout ở đó, cũng không tăng nghĩa vụ vì giá hoặc hạng hiện tại đổi sau chấp nhận.

Khi mới chọn phương thức ngân hàng, thực thu vẫn 0đ. Khi trình duyệt quay lại trang thành công nhưng phía đối soát chưa có căn cứ thành công, không được tự ghi đã thu chỉ dựa vào thông điệp hiển thị cho khách.

### 9.2. Khoản cũ thuộc bản D1

Nhánh này bắt đầu độc lập: trước khi chọn D2, một yêu cầu trả tiền cho bản D1/Q1 đã được khởi tạo. Cần phân biệt nó với khoản ca chính.

Nếu ý định I1 của D1 vẫn chưa rõ đã được chấp nhận hay chưa, khóa hành động tạo cam kết trùng và đối chiếu I1. Không lấy thao tác đổi D2 làm bằng chứng I1 chắc chắn thất bại.

Giả sử đã xác minh I1 không được chấp nhận và không có đơn cần thực hiện; sau đó ngân hàng báo thực nhận 1.080.000đ thuộc I1. Theo chính sách nhánh này, cửa hàng không tiếp tục I1 và mở một nghĩa vụ hoàn **1.080.000đ**. Không tự chuyển số tiền ấy sang I-117/D2, không coi nó là đã thu thiếu 90.000đ của một đơn mới nếu khách chưa đồng ý và hệ thống chưa có căn cứ chuyển khoản đó.

Khoản hoàn cũ đang chờ không có nghĩa tiền đã về khách; nó phải được theo dõi và không được gửi lặp thành một nghĩa vụ mới. Hai thông báo thu cùng khoản cũ không tạo hai lần hoàn 1.080.000đ.

### 9.3. Tiền của O-117 đến sau hết giữ

Bắt đầu lại từ O-117 được nhận 10:02 nhưng không thu kịp 10:10. Đến 10:10, hệ thống đã xác nhận hết chờ, giải phóng hợp lệ và B được cam kết cho giao dịch khác. Ca này chọn chính sách không tiếp tục O-117 khi thiếu B, không tự thay nơi nhận hoặc tập mua.

Lúc 10:12, thực nhận 1.170.000đ. Kết quả phải là ghi nhận một khoản thu và một nghĩa vụ hoàn toàn bộ khoản thật đã nhận. Không khôi phục B của khách kia, không tính lại theo giá mới rồi giao một phần chưa được đồng ý.

Đây không phải ca trả B sau giao. Không cộng khoản hoàn 368.000đ của mục 10 vào 1.170.000đ này. Hồ sơ cần cho thấy O-117 nhánh muộn chưa giao hàng và hoàn theo khoản thu, còn ca chính đã thực hiện đơn rồi mới nhận trả một đơn vị.

### 9.4. COD không tạo khoản hoàn từ không khí

Một nhánh COD chưa thu gì có thể cần cập nhật số dự kiến phải thu khi nơi nhận đổi **trước chấp nhận**, hoặc báo COD không được hỗ trợ tại nơi mới. Nó không phát sinh hoàn tiền chỉ vì tổng mới thấp hơn tổng trước đó.

Nếu đã thu một phần qua nguồn khác, cần đối chiếu phần thực thu và nghĩa vụ còn lại của chính đơn. Không dùng công thức chênh lệch hai báo giá để quyết định hoàn mà bỏ qua trạng thái thu tiền.

## 10. Theo tiếp đến trả một phần để chứng minh bản chốt dùng được

### 10.1. Ca trả B của O-117 thành công

Ca chính đã thu và giao đủ O-117/D2. B-1 lỗi, được chấp nhận trả. Giả định trả do lỗi bên bán, bảo lưu giá và ưu đãi các món khách giữ; dịch vụ giao đã thực hiện và phí khách trả 50.000đ không hoàn trong ca này. Không có phí xử lý, không có quà cần thu hồi.

Quyền hoàn tiền B-1 là **368.000đ** theo Q2 đã chốt, không phải 400.000đ giá trước mã, 360.000đ của Q1/Z1 hoặc chênh lệch khi xóa B khỏi giỏ hiện tại.

```text
Thực thu O-117                         1.170.000đ
Hoàn B-1 thành công                     -368.000đ
Tiền cửa hàng còn giữ                    802.000đ

Đối chiếu phần còn lại:
A-1 + A-2                      276.000 + 276.000đ
C-1                                      200.000đ
Phí giao khách trả                        50.000đ
Tổng                                     802.000đ
```

Không xét lại ngưỡng M80 hoặc hỗ trợ giao theo giỏ A/C còn giữ trong ca này vì chính sách đã nêu bảo lưu. Một chính sách thu hồi khác cần được mô tả thành nhánh riêng với căn cứ, sự đồng ý và sổ nghĩa vụ khác; không thay nó vào giữa phép tính 802.000đ.

### 10.2. Khoản đang chờ cũng chiếm quyền đã cấp

Khi R-B117 đã được chấp nhận và lệnh hoàn 368.000đ đang chờ, một lần gửi lại phải trả cùng hồ sơ/trạng thái. Một hồ sơ khác nhắm chính B-1 cũng không được cấp thêm quyền hoàn cho cùng đơn vị.

Hai thông báo hoàn thành công cùng giao dịch chỉ đưa tổng hoàn thành công lên 368.000đ một lần. Hệ thống phải phân biệt: quyền đã duyệt, nghĩa vụ đang xử lý, phần đã xong và phần thất bại chắc chắn có thể xử lý lại. Không lấy “chưa thấy tiền về” làm bằng chứng có thể gửi một khoản hoàn đầy đủ mới.

### 10.3. Nhận B về không tự tăng tồn có thể bán

B-1 nhận về đi vào khu kiểm tra. Tiền đã hoàn không nói rằng B đủ chất lượng bán lại; báo cáo nhận kiện cũng chưa chứng minh đã kiểm nhận đúng món. Chỉ kết quả kiểm tra và quyết định tồn tương ứng mới làm thay đổi lượng được phép hứa bán.

Mặt khác, hoàn tiền không tự thêm B vào giỏ khách hoặc khôi phục quyền M80 nhận mới. Hồ sơ trả là phần thực hiện ngược của O-117, không phải một lần khách đổi địa chỉ để mở lại checkout.

### 10.4. Nếu trả tiếp A-1

Tiếp nối ca chính, sau B-1, khách có A-1 đủ điều kiện trả theo cùng chính sách bảo lưu. Quyền tăng thêm là 276.000đ. Sau cả hai khoản hoàn thành công, hoàn lũy kế 644.000đ và thu ròng 526.000đ, khớp A-2 276.000đ + C-1 200.000đ + phí 50.000đ.

Nếu khoản B còn chờ khi A được nhận trả, không mở thêm 644.000đ. Hai nghĩa vụ riêng có tổng 644.000đ; phần B đã và đang xử lý phải được tính đến khi xác định phần còn có thể thực hiện.

## 11. Ma trận nghiệm thu cho bộ dữ kiện

Mỗi dòng dưới đây là một kết quả cần có bằng chứng. Các dòng về thiếu hàng, thu muộn, COD và D3 là nhánh độc lập khi đã nêu; không gom thành một lịch sử của O-117 ca chính.

| Mã | Điều kiện và thao tác | Kết quả cần nghiệm thu |
|---|---|---|
| DC01 | Mở G-117 v17/D1 v7 | Q1 hàng ròng 1.080.000đ, phí ròng 0đ, tổng 1.080.000đ; chưa giữ hoặc thu |
| DC02 | Chọn D2 lúc 10:01, kết quả chưa tới | Giữ đúng ý định bốn đơn vị; không xác nhận D2 bằng Q1; thấy trạng thái chờ phù hợp |
| DC03 | Hoàn tất đánh giá D2 và khách chọn M80 | Q2 dùng Z2/W2; M120 không áp dụng; không cộng hai mã |
| DC04 | Đối chiếu phân bổ Q2 | A mỗi đơn vị 276.000đ, B 368.000đ, C 200.000đ; giảm tổng 80.000đ |
| DC05 | Đối chiếu cấu phần phí Q2 | 70.000 + 20.000 − 40.000 = 50.000đ; phụ phí không được hỗ trợ; tổng 1.170.000đ |
| DC06 | Khách nhìn chênh lệch Q1→Q2 | Giải thích tăng 40.000đ tiền hàng và 50.000đ phí; không gọi cả 90.000đ là phí giao |
| DC07 | Gửi xác nhận trước khi đồng ý Q2 | Không tự nhận theo bản mới; trả yêu cầu quyết định rõ ràng, không tự thu 1.170.000đ |
| DC08 | Đồng ý Q2 và chấp nhận I-117 lúc 10:02 | Một O-117 giao D2/R2, lưu Q2; giữ W2 A:2/B:1/C:1 và liên kết quyền một lần |
| DC09 | Gửi lại I-117 cùng nội dung sau mất phản hồi | Cùng O-117/trạng thái; không tạo đơn, giữ hoặc lượt mới |
| DC10 | Gửi I-117 nhưng thay D2 bằng D1 | Xung đột nội dung được nhận diện; không báo như thể O-117 đã đổi nơi giao |
| DC11 | Phản hồi D2 tới sau lần khách chọn lại D1 | Không ghi đè lựa chọn mới; chỉ bản hiện hành đủ hiệu lực mới được xác nhận |
| DC12 | Địa chỉ D2 trong sổ bị sửa sau đồng ý | Không âm thầm đổi nội dung giao của bản được chấp nhận; có đối chiếu phiên bản và phạm vi |
| DC13 | Chọn D3 không phục vụ B | Không nhận toàn giỏ, không tự xóa B; mua A/C chỉ theo lựa chọn mới với tổng nhánh 900.000đ |
| DC14 | Sửa nơi nhận trong cùng Z2, tiền không đổi | Bản xác nhận vẫn phản ánh nơi nhận đúng; lưu được kết quả kiểm vùng/nguồn/phí không đổi |
| DC15 | Xin chấp nhận mới đúng 10:03, không có bảo lưu M80 | Không nhận M80 chỉ vì Q2 còn đến 10:04; trả bản/lựa chọn cần xét lại |
| DC16 | O-117 đã nhận 10:02, thu đủ 10:05 | Bảo toàn cam kết Q2; không mất mã vì hết nhận mới hoặc báo giá nguồn hết hạn |
| DC17 | Hết hạn chờ thu cũ tới sau khi đã thu đủ | Không giải phóng hàng đã chuyển phục vụ O-117; không đếm giữ và nghĩa vụ hai lần |
| DC18 | Khách khác nhận B cuối W2 trước I-117 | I-117 không thành công đủ giỏ; không mượn W1, đổi địa chỉ hay bỏ B ngầm |
| DC19 | I-117 chưa rõ kết quả, khách muốn đổi nơi nhận lần nữa | Đối chiếu cùng ý định, không tạo cam kết trùng; phân biệt chưa nhận/đã nhận/chưa rõ |
| DC20 | Nhánh I1/D1 xác nhận không nhận nhưng thực thu 1.080.000đ tới lặp | Một thực thu, một nghĩa vụ hoàn 1.080.000đ; không tự gán sang đơn D2 |
| DC21 | Nhánh O-117 đã hết/giải phóng giữ, thiếu B, thực thu muộn 1.170.000đ | Không tiếp tục thiếu hàng chưa được đồng ý; hoàn đúng khoản thực nhận một lần, không cộng hoàn B ca chính |
| DC22 | R-B117 được chấp nhận sau giao ca chính, lệnh hoàn còn chờ | Quyền 368.000đ, khoản chờ chiếm quyền; nhận B về chưa tăng lượng hứa bán |
| DC23 | Hai kết quả hoàn B thành công và yêu cầu trả bị lặp | Hoàn lũy kế 368.000đ, thu ròng 802.000đ; không cấp lại quyền hoặc đổi giá A/C |
| DC24 | Nhận trả tiếp A-1 khi B đang chờ rồi hai khoản hoàn thành công | Chỉ cấp thêm 276.000đ; tổng hoàn 644.000đ, thu ròng 526.000đ; đúng D2/Q2 lịch sử |

Để đánh giá một ca, người học cần ghi thêm đầu vào, thứ tự sự kiện thực tế, đầu ra quan sát và kết luận đạt/chưa đạt. Không điền “đạt” chỉ vì màn hình không hiện lỗi. Nếu không quan sát được nguồn giữ hoặc bản xác nhận, kết luận phải nêu thiếu bằng chứng thay vì suy đoán nó đúng.

## Ví dụ hoàn chỉnh: hồ sơ bàn giao nghiệm thu G-117

### Dữ kiện và phạm vi hồ sơ

Hồ sơ mẫu này gom dữ kiện ở mục 2–10 thành một sản phẩm có thể bàn giao cho người thực thi kiểm thử. Đây là **kết quả mong đợi của tình huống học tập**, không phải biên bản đã chạy trên một hệ thống thực tế. Tập mua G-117 v17 là A:2/B:1/C:1, tổng trước mã 1.200.000đ; W2 đủ hàng nhưng B chỉ có một. Ca chính đổi D1 v7/Z1 sang D2 v8/Z2, khách chọn M80, đồng ý Q2, xin nhận lúc 10:02 và thực thu lúc 10:05. Các nhánh cạnh tranh hàng cuối, thu muộn và đổi nội dung cùng khóa được chạy từ điểm đầu độc lập, không ghép vào lịch sử thành công.

### Sản phẩm mẫu: quy tắc chốt bản và sổ đầu ra

| Quyết định | Kết luận của ca chính | Bằng chứng cần đối chiếu |
|---|---|---|
| Bản được mua | G-117 v17, D2 v8, Q2 và bản đồng ý C2 cùng ý định I-117 | Nội dung nơi nhận cụ thể, tập đơn vị và bản được khách chấp thuận |
| Giá từng đơn vị | A-1 276.000đ, A-2 276.000đ, B-1 368.000đ, C-1 200.000đ | Tổng phân bổ giảm 80.000đ chỉ trên A/B; tổng hàng ròng 1.120.000đ |
| Nghĩa vụ khách | 1.120.000 + 70.000 + 20.000 − 40.000 = 1.170.000đ | Phí giao ròng 50.000đ; không hỗ trợ phụ phí vùng |
| Cam kết nguồn và quyền | O-117 giữ W2 A:2/B:1/C:1 trong cửa sổ chờ thu; M80 và hỗ trợ liên kết một lần | Tổng cam kết các giao dịch không vượt nguồn; gửi lại không tăng giữ hoặc lượt |
| Thu và thực hiện | Thu 1.170.000đ lúc 10:05, chuyển giữ sang thực hiện theo bản D2/Q2 | Một khoản thực thu; tác vụ hết chờ thu 10:10 không giải phóng hàng đã chuyển |
| Trả B sau giao | R-B117 có quyền 368.000đ; hoàn xong còn thu ròng 802.000đ | Cùng B-1 của O-117; khoản chờ không cấp lại; B về khu kiểm tra, chưa hứa bán |

### Bộ tiêu chí Given–When–Then để bàn giao

1. **GWT01 — Chặn tổ hợp bản sai.** Given Q1/D1 đang hiển thị và chưa có đơn; When khách chọn D2 nhưng Q2 chưa về; Then giữ ý định A:2/B:1/C:1, hiện đang đánh giá và không nhận xác nhận phối hợp D2 với Q1. Bằng chứng là bản hiện hành và kết quả từ chối hành động, không chỉ trạng thái nút.
2. **GWT02 — Đồng ý đúng phần tăng.** Given Q2/D2 đã hiển thị với tổng 1.170.000đ nhưng khách chưa đồng ý; When xác nhận cũ của Q1 được gửi; Then không nhận theo Q2 và không tự thu thêm 90.000đ. Khách phải được thấy tăng 40.000đ hàng ròng và 50.000đ phí, rồi chọn đúng nội dung mới.
3. **GWT03 — Nhận đủ một lần.** Given C2 đúng Q2/D2, M80 còn nhận mới và W2 đủ hàng; When I-117 được nhận lúc 10:02 rồi gửi lại cùng nội dung; Then chỉ có một O-117, một lần giữ A:2/B:1/C:1 và một lần liên kết quyền. Nếu phản hồi đầu mất, lần gửi lại trả cùng đơn hoặc trạng thái của I-117 chứ không tạo giao dịch thứ hai.
4. **GWT04 — Xung đột không phải sửa đơn.** Given I-117 đã gắn Q2/D2; When cùng I-117 được gửi với D1; Then trả xung đột nội dung và không sửa nơi giao O-117. Cần đối chiếu kết quả cũ đúng phạm vi, không chỉ trả một mã đơn khiến khách tưởng địa chỉ mới được nhận.
5. **GWT05 — B cuối thuộc một cam kết.** Given nhánh độc lập có hai giao dịch cần B cuối W2; When giao dịch kia nhận B trước I-117; Then I-117 không thành công đủ giỏ, không lấy W1 để hứa giao D2, không xóa B hoặc tự đổi nơi nhận. Phần giữ tạm nếu có phải có kết quả xử lý quan sát được; tổng B đã cam kết chỉ là một.
6. **GWT06 — Bảo lưu sau chấp nhận hợp lệ.** Given O-117 đã nhận 10:02 và đang chờ thu đến 10:10; When thu đủ 10:05, sau hạn M80 nhận mới 10:03 và hạn Q2 10:04; Then giữ giá 1.170.000đ, không tính lại, chuyển đúng lượng phục vụ đơn và không giải phóng do tác vụ hạn cũ. Ranh giới đối chứng: chưa nhận mà xin M80 đúng 10:03 thì không đủ điều kiện nhận mới theo giả định ca.
7. **GWT07 — Khoản thu muộn là nhánh khác.** Given nhánh độc lập đã hết chờ thu 10:10, giải phóng hợp lệ và B thuộc đơn khác; When thực thu 1.170.000đ lúc 10:12 với thông báo lặp; Then một khoản thu và một nghĩa vụ hoàn 1.170.000đ, không giao thiếu hoặc cộng thêm hoàn B 368.000đ của ca đã giao.
8. **GWT08 — Quyền hoàn có cả phần đang chờ.** Given ca chính đã giao và R-B117 duyệt 368.000đ đang chờ; When có hồ sơ khác cùng B-1 rồi thông báo hoàn thành công tới hai lần; Then không cấp thêm quyền, hoàn thành công lũy kế 368.000đ và thu ròng 802.000đ. B về khu kiểm tra vẫn chưa tăng tồn được phép bán; nếu sau đó nhận trả A-1 chỉ phát sinh thêm quyền 276.000đ.

### Vì sao chọn cách thiết kế hồ sơ này?

1. **Liên kết bốn bản thay vì chỉ so tổng:** chặn được trường hợp tổng đúng nhưng nơi giao hoặc phân bổ sai. Điều này vẫn cần khi hai báo giá tình cờ cùng một tổng.
2. **Phân bổ đến đơn vị mua:** hai bình A có thể chỉ trả một bình, nên lưu mỗi A 276.000đ giúp xác định đúng quyền hoàn mà không tính lại giỏ còn lại.
3. **Tách ba mốc hiệu lực:** một đơn hợp lệ không bị hủy chỉ vì báo giá nguồn đã hết, trong khi yêu cầu nhận mới không được mượn hạn chờ thu của đơn khác.
4. **Đặt gửi lại và chưa rõ vào cùng sổ cam kết:** mất phản hồi không chứng minh thất bại; đối chiếu I-117 trước khi phát sinh ý định khác tránh giữ, thu hoặc dùng lượt hai lần.
5. **Tách trả hàng, quyền hoàn và tồn có thể bán:** B được hoàn không đồng nghĩa B đã kiểm định đạt chất lượng; quyền đang chờ vẫn phải ngăn cấp trùng.

Người thực thi thêm cột kết quả quan sát, tham chiếu bằng chứng và kết luận cho từng GWT khi chạy thật. Nếu chỉ có ảnh màn hình tổng tiền mà thiếu liên kết bản hoặc nguồn giữ, kết luận đúng là **chưa đủ bằng chứng**, không phải mặc nhiên đạt.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả ở tình huống này | Cách sửa yêu cầu hoặc bằng chứng |
|---|---|---|
| Chỉ thay chữ địa chỉ, giữ nguyên tổng Q1 | Khách giao Z2 nhưng trả theo Z1, thiếu kiểm mã/phí/nguồn | Liên kết nơi nhận với một lần đánh giá và bản kết quả cụ thể |
| Tổng Q2 đúng nhưng xác nhận vẫn gửi D1 | Có thể thu 1.170.000đ mà giao sai người/nơi | Đối chiếu cùng bản nơi nhận, báo giá, đồng ý và đơn |
| Tự chọn mã thay cho khách | Sự đồng ý không đúng nội dung mua | Đề xuất rõ mã/phạm vi/số tiền và nhận lựa chọn phù hợp |
| Gọi cả chênh lệch 90.000đ là phí giao | Khách không hiểu mất giảm hàng 40.000đ | Tách 40.000đ hàng với 50.000đ phí khách trả |
| Xóa B khi D3 không phục vụ | Hệ thống thay tập mua mà khách chưa quyết định | Giữ ý định và lý do chặn; xin phần chọn/phương án mới |
| Cùng tổng thì bỏ qua phiên bản | Có thể giao nơi khác hoặc đổi tiền hoàn từng món | So nội dung và căn cứ, không chỉ một con số tổng |
| Coi xem bản mới là đã đồng ý | Thu theo điều kiện khách chưa chấp thuận | Phân biệt hiển thị, lựa chọn, đồng ý và chấp nhận đơn |
| Phản hồi cũ được ghi đè vì tới sau | Màn hình quay lại D2 dù khách đã chọn D1 | Nhận diện phiên bản hiện hành và phản hồi lỗi thời |
| Gửi lại cùng ý định với địa chỉ khác như lệnh sửa | Tạo đơn hoặc giữ trùng, che xung đột | So nội dung yêu cầu; trả xung đột và đọc kết quả cũ đúng phạm vi |
| Còn hạn báo giá là chắc có hàng | Hai khách cùng được hứa B cuối | Kiểm và cam kết nguồn/lượt tại mốc nhận, không dựa nhãn hiển thị |
| Hết hạn Q2 thì hủy O-117 đã thu | Giải phóng hàng thuộc cam kết đã nhận | Tách hạn báo giá, quyền nhận mới, chờ thu và nghĩa vụ thực hiện |
| Tự chuyển khoản cũ D1 sang bản D2 | Đối soát và quyền đồng ý sai, dễ thu/hoàn hai lần | Gắn thu đúng ý định; chuyển xử lý chỉ theo căn cứ rõ, nhánh này hoàn cũ |
| Hoàn B theo Q1 là 360.000đ | Thiếu 8.000đ so với B đã trả trong O-117 | Dùng phân bổ lịch sử Q2 368.000đ, không dùng giỏ hiện tại |
| Khoản hoàn chưa xong thì cấp lại cả tiền | Hai hồ sơ có thể hoàn vượt quyền B | Tính phần đã và đang thực hiện; một đơn vị chỉ có đúng quyền còn lại |

Không sửa các lỗi trên bằng cách tắt hết sửa địa chỉ hoặc bắt khách bắt đầu lại mọi lần. Một sản phẩm tốt cho phép tiếp tục có kiểm soát: giữ ý định, giải thích chênh lệch và chỉ làm mất hiệu lực đúng bản cần thay.

## Bài thực hành

### Bài 1. Đổi vùng làm thay cả mã và cấu phần phí

Ca độc lập. Giỏ có X × 2 giá 250.000đ và Y × 1 giá 500.000đ. Không có quà, điểm hay số dư. Ở vùng cũ, mã O100 giảm 100.000đ cho mọi hàng; phí 30.000đ được hỗ trợ đủ. Ở vùng mới, O100 không áp dụng; khách chọn N50 giảm 50.000đ chỉ cho X, đủ ngưỡng X trước mã 400.000đ. Phí tiêu chuẩn vùng mới 60.000đ, phụ phí 15.000đ, hỗ trợ tối đa 25.000đ chỉ trên phí tiêu chuẩn khi hàng ròng từ 900.000đ.

Chính sách trả sau giao: bảo lưu giá món giữ và phí giao ròng không hoàn. Ca thành công thu và giao đủ theo nơi mới.

Yêu cầu:

1. Tính tổng cũ và tổng mới, chỉ ra từng nguyên nhân thay đổi.
2. Phân bổ tiền hàng mới cho X-1/X-2/Y-1; tính tiền hoàn X-1 và thu ròng sau hoàn.
3. Nêu hai bằng chứng cần có để chứng minh đơn dùng nơi nhận mới chứ không chỉ có tổng mới.
4. Nếu khách chỉ nhìn thấy tổng mới nhưng chưa đồng ý, xác nhận cũ có thể dùng để nhận đơn mới không? Giải thích.

<details>
<summary>Đối chiếu bài 1</summary>

1. Hàng trước mã 1.000.000đ. Tổng cũ 900.000đ vì O100 giảm 100.000đ và phí ròng 0đ. Nền X mới 500.000đ đủ ngưỡng; N50 còn hàng ròng 950.000đ. Phí ròng 60.000 + 15.000 − 25.000 = 50.000đ; tổng mới 1.000.000đ. Tăng 50.000đ do giảm hàng ít hơn và 50.000đ phí, không phải phí tăng 100.000đ.
2. Mỗi X giảm 25.000đ, ròng 225.000đ; Y ròng 500.000đ. Hoàn một X là 225.000đ. Thu ròng còn 775.000đ, khớp X còn lại 225.000đ + Y 500.000đ + phí 50.000đ.
3. Ví dụ: bản đồng ý gắn đúng phiên bản nơi nhận cùng N50/cấu phần phí; đơn lưu nội dung nơi nhận đó và nguồn/phương án phục vụ tương ứng. Ảnh tổng 1.000.000đ không thay hai liên kết này.
4. Không. Đã xem không phải đã đồng ý; đồng ý bản cũ không cho phép tự đổi nơi giao, mã và nghĩa vụ. Phải xử lý theo bản mới phù hợp trước nhận đơn.

</details>

### Bài 2. Hai địa chỉ, phản hồi tới sau và một hàng cuối

Ca này độc lập. G có M × 1 giá 600.000đ, N × 1 giá 400.000đ; không mã. Khách đang ở D-A với phí 20.000đ. Lúc 15:00:10 khách chọn D-B, sinh yêu cầu đánh giá E-B; lúc 15:00:12 khách chọn lại D-A, sinh E-A2. E-A2 trả lúc 15:00:13, xác nhận phí 20.000đ. E-B trả lúc 15:00:15 với phí 60.000đ. N chỉ còn một đơn vị tại nguồn phục vụ D-A. I-A2 sau đó xin chấp nhận đúng bản D-A/E-A2 nhưng bị mất phản hồi.

Chính sách không nhận thiếu một món. Nếu I-A2 không được nhận thì không thu tiền. Nếu nhận thành công thì giữ đủ và tổng nghĩa vụ 1.020.000đ.

Yêu cầu:

1. Lúc 15:00:15 giao diện được phép tự chuyển sang phí 60.000đ không? Cần đối chiếu dữ liệu nào?
2. Nêu hai kết quả hợp lệ khi đọc lại I-A2: đã nhận và xác nhận chưa nhận vì khách khác giữ N trước.
3. Vì sao không được gửi ý định mới I-B để “thử lại cho chắc” trong lúc I-A2 chưa rõ?
4. Nếu I-A2 đã nhận, sửa D-B tiếp theo thuộc sửa checkout hay sửa đơn? Cần tránh điều gì?

<details>
<summary>Đối chiếu bài 2</summary>

1. Không. E-B thuộc lần chọn không còn hiện hành. Phải đối chiếu cùng giỏ/phần chọn, lần chọn nơi nhận và bản đánh giá; D-A/E-A2 hiện hành không bị phản hồi D-B tới sau ghi đè.
2. Đã nhận: trả cùng một đơn giao D-A, tổng 1.020.000đ, giữ M:1/N:1 đúng một lần, không tạo giữ thêm. Xác nhận chưa nhận vì N hết: không có cam kết đầy đủ, không thu, giải thích thiếu N và cho lựa chọn phù hợp; không tự nhận M hoặc giao D-B. Nếu chưa đủ căn cứ phân biệt thì tiếp tục ghi chưa rõ/đối chiếu, không tự chọn một trong hai.
3. Vì I-A2 có thể đã nhận N cuối. Ý định mới dễ tạo đơn hoặc thu trùng, và D-B có điều kiện khác. Đổi khóa không làm mất cam kết có thể đã tồn tại của I-A2.
4. Là yêu cầu đổi nơi giao của đơn đã chấp nhận. Cần xét trạng thái thực hiện, phí/nguồn mới, chính sách và chấp thuận; không sửa sổ địa chỉ rồi âm thầm đổi bản D-A của đơn hoặc tự giải phóng N.

</details>

### Bài 3. Địa chỉ đổi, tiền đến muộn và hai khoản hoàn khác trạng thái

Ca độc lập. Đơn O-Z đã được nhận với nơi mới D-Z, gồm P × 2 giá 350.000đ và Q × 1 giá 300.000đ. M100 giảm 100.000đ trên mọi hàng theo tỷ lệ giá trước mã. Phí tiêu chuẩn 50.000đ, phụ phí 10.000đ, hỗ trợ 20.000đ; không có điểm, số dư hoặc quà. Khách đã đồng ý đúng bản. Báo giá nguồn hết lúc 16:05; đơn nhận 16:03, chờ thu đến 16:13, và chính sách bảo lưu cam kết đơn trong cửa sổ chờ.

Nhánh thành công: thu đủ lúc 16:08 rồi giao đủ. Q-1 lỗi được nhận trả, khoản hoàn Q đang chờ. Sau đó P-1 cũng đủ điều kiện nhận trả. Chính sách bảo lưu giá món giữ, phí ròng không hoàn.

Nhánh muộn độc lập: không thu đến 16:13, giữ đã giải phóng hợp lệ, Q thuộc đơn khác; cửa hàng không tiếp tục đơn. Thực thu đủ tới lúc 16:15 và thông báo lặp.

Yêu cầu:

1. Tính phân bổ giảm từng đơn vị, nghĩa vụ O-Z và phí khách trả.
2. Nhánh thành công có phải tính lại vì thu sau 16:05 không? Giải thích bằng ba mốc có liên quan.
3. Tính quyền hoàn Q-1, quyền tăng thêm P-1, tổng hoàn và thu ròng sau cả hai khoản xong. Khi Q đang chờ, có được mở thêm toàn bộ tổng hoàn không?
4. Nhánh muộn phải ghi nhận thu/hoàn thế nào? Vì sao không cộng thêm khoản hoàn Q của nhánh thành công?
5. Đề xuất ít nhất ba ca nghiệm thu cho bản nơi nhận, gửi lại và quyền hoàn của tình huống này.

<details>
<summary>Đối chiếu bài 3</summary>

1. Hàng trước mã 1.000.000đ. P tổng nhận 70.000đ giảm, mỗi P giảm 35.000đ và ròng 315.000đ. Q giảm 30.000đ, ròng 270.000đ. Hàng ròng 900.000đ; phí ròng 50.000 + 10.000 − 20.000 = 40.000đ; nghĩa vụ 940.000đ.
2. Không tính lại chỉ vì báo giá nguồn hết. Đơn đã nhận 16:03 trước hạn 16:05 và thu 16:08 trong hạn chờ 16:13 theo chính sách bảo lưu. Hết báo giá nguồn không tự hủy cam kết đã nhận. Nếu chưa từng nhận đến 16:05 thì đó là tình huống khác.
3. Q-1 được hoàn 270.000đ. P-1 tăng thêm 315.000đ. Tổng hai nghĩa vụ 585.000đ; sau thành công thu ròng 355.000đ, khớp P-2 315.000đ + phí 40.000đ. Khi Q đang chờ, quyền Q đã được cấp/chiếm; chỉ mở phần P-1 chưa xử lý, không mở thêm 585.000đ ngoài 270.000đ cũ.
4. Một thực thu 940.000đ và một nghĩa vụ hoàn 940.000đ, không khôi phục Q đã thuộc khách khác và không tự đổi nơi giao. Thông báo lặp không nhân khoản thu hay nghĩa vụ. Nhánh này chưa giao hàng, không có hồ sơ nhận trả Q; cộng thêm 270.000đ sẽ hoàn vượt khoản thật đã nhận.
5. Ví dụ: (a) bản đồng ý và đơn đều lưu D-Z cùng bản tiền 940.000đ; sửa sổ địa chỉ sau đó không đổi đơn; (b) gửi lại cùng ý định trả cùng đơn, đổi địa chỉ trong cùng khóa trả xung đột thay vì sửa ngầm; (c) Q đang chờ mà hồ sơ khác nhắm Q không được cấp thêm 270.000đ; (d) hai kết quả hoàn Q/P tới lặp vẫn tổng 585.000đ; (e) thu sau hết giữ theo nhánh muộn chỉ hoàn 940.000đ một lần.

</details>

### Bài 4. Cùng tổng tiền nhưng khác nơi nhận và tiền hoàn từng đơn vị

Ca nâng cao độc lập. Giỏ G-R gồm R × 2 giá 450.000đ, S × 1 giá 300.000đ và T × 1 giá 200.000đ; không có quà, điểm, số dư hay khoản đã trả. Vùng cũ dùng O140 giảm 140.000đ theo tỷ lệ giá trước mã trên mọi hàng khi tổng trước mã từ 1.300.000đ; phí khách trả 40.000đ. Vùng mới dùng N140 giảm 140.000đ theo tỷ lệ giá trước mã chỉ cho R/S khi nền R/S trước mã từ 1.100.000đ. Ở vùng mới, phí tiêu chuẩn 60.000đ, phụ phí 20.000đ, hỗ trợ cố định 40.000đ chỉ trên phí tiêu chuẩn; quyền hỗ trợ trong ca hợp lệ và không có ngưỡng khác.

Khách chọn nơi nhận mới D-N v4, Q-N có từ 18:00:30 đến trước 18:05. N140 nhận cam kết mới đến trước 18:04, không có bảo lưu trước khi nhận đơn. Nguồn phục vụ mới còn R:2/S:1/T:1; S là đơn vị cuối và một khách khác có thể cùng xin. Khách đã đồng ý đúng Q-N/D-N. I-R được nhận đủ lúc 18:03 nhưng trình duyệt mất phản hồi. Sau khi đối chiếu xác nhận một O-R đã nhận, cửa hàng xác nhận thực thu đủ lúc 18:09 trong cửa sổ chờ đến trước 18:12; chính sách bảo lưu cam kết đã nhận. Cả đơn được giao đủ. Đến lúc trả, S-1 lỗi được duyệt hoàn và đang chờ; R-1 cũng đủ điều kiện và hoàn thành công trước khi S hoàn xong. Chính sách bảo lưu giá món giữ, phí ròng không hoàn.

Yêu cầu bàn giao một hồ sơ tích hợp:

1. Lập hai sổ phân bổ cũ/mới theo đơn vị và giải thích vì sao cùng tổng cần trả vẫn phải xác nhận đúng địa chỉ và mã.
2. Viết ít nhất năm kết quả nghiệm thu cho bản địa chỉ, S cuối, phản hồi mất, gửi lại cùng nội dung và đổi địa chỉ dưới cùng I-R. Phân biệt ca chính I-R thắng S với nhánh độc lập khách kia thắng.
3. Giải thích vì sao thu 18:09 không tính lại O-R. Nếu chưa có đơn mà xin nhận N140 đúng 18:04 thì kết quả khác gì?
4. Tính tiền hoàn S-1, R-1, phần thành công, phần đang chờ, tiền thực còn giữ hiện tại và dự kiến sau cả hai xong. Nêu cách xử lý yêu cầu trả S-1 bị gửi trùng khi S còn chờ.
5. Một biên bản chỉ ghi “tổng trước/sau 1.300.000đ, đạt” có đủ không? Chỉ ra ít nhất ba bằng chứng còn thiếu và một dấu hiệu khiến phải kết luận chưa đạt.

<details>
<summary>Đối chiếu bài 4</summary>

1. Tổng hàng trước mã 1.400.000đ. O140 giảm 10% mỗi đơn vị: R-1/R-2 cùng giảm 45.000đ và ròng 405.000đ, S giảm 30.000đ còn 270.000đ, T giảm 20.000đ còn 180.000đ. Nền R/S mới 1.200.000đ đủ ngưỡng; mỗi R được giảm 52.500đ còn 397.500đ, S giảm 35.000đ còn 265.000đ, T không giảm còn 200.000đ. Hai bản cùng hàng ròng 1.260.000đ, phí ròng mới 60.000 + 20.000 − 40.000 = 40.000đ bằng phí cũ, nên cùng tổng 1.300.000đ. Nơi giao, mã và quyền hoàn từng món khác; tổng bằng nhau không tạo sự đồng ý thay cho khách.
2. Năm kết quả tối thiểu: (a) chưa có Q-N/D-N hiện hành và đồng ý tương ứng thì không dùng bản cũ để nhận nơi mới; (b) I-R thắng S chỉ một lần giữ R:2/S:1/T:1, còn khách kia không được hứa S đó; nếu khách kia thắng trong nhánh độc lập thì I-R không thành công đủ giỏ và không tự bỏ S; (c) mất phản hồi phải đọc chính I-R, chưa tự sinh ý định mới; (d) gửi lại I-R đúng nội dung trả cùng O-R/trạng thái và không tăng giữ hoặc lượt; (e) cùng I-R đổi D-N thành nơi khác trả xung đột, không âm thầm sửa O-R. Tồn và quyền cần đối chiếu trên tất cả cam kết liên quan, không chỉ trạng thái một màn hình.
3. O-R nhận 18:03 trước hạn N140 18:04 và Q-N 18:05; thu 18:09 trước 18:12 theo bảo lưu, nên giữ cam kết 1.300.000đ. Chưa nhận mà xin N140 đúng 18:04 không hợp lệ cho cam kết mới vì mốc kết thúc bị loại trừ, dù Q-N còn hạn. Không lấy hạn chờ thu của một đơn chưa tồn tại để kéo dài mã.
4. S có quyền 265.000đ đang chờ; R-1 có quyền 397.500đ đã hoàn thành công. Tổng quyền hai hồ sơ là 662.500đ, nhưng hoàn thành công hiện tại chỉ 397.500đ, chờ 265.000đ. Tiền thực cửa hàng đang giữ là 1.300.000 − 397.500 = 902.500đ; nếu S hoàn xong còn 637.500đ, khớp R-2 397.500đ + T 200.000đ + phí 40.000đ. Yêu cầu S lặp trả hồ sơ/trạng thái hiện có, không cấp thêm 265.000đ. Không ghi phần đang chờ là tiền đã hoàn xong.
5. Chưa đủ. Cần ít nhất: nội dung D-N v4 và bản đồng ý Q-N; phân bổ N140 theo từng đơn vị; một O-R cùng lượng giữ nguồn mới và kết quả đối chiếu I-R; mốc thực thu; sổ hai hồ sơ hoàn với phần chờ/thành công. Nếu đơn vẫn lưu nơi cũ hoặc hoàn S theo bản cũ 270.000đ thì chưa đạt dù tổng checkout bằng nhau. Nếu chưa lấy được bằng chứng, kết luận chưa đủ bằng chứng thay vì tự khẳng định đúng hoặc sai.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao khóa D2 trong sổ địa chỉ không đủ để làm bằng chứng nơi nhận của một đơn đã chấp nhận?
2. “Cùng tổng tiền” có chứng minh hai bản chốt đơn tương đương về quyền khách hàng không?
3. Phản hồi tính phí tới sau lần chọn địa chỉ mới hơn được phép thay đổi những dữ liệu nào của bản hiện hành?
4. Báo giá còn hạn có thay thế được việc kiểm khả năng cam kết hàng và quyền ưu đãi ở lúc nhận đơn không?
5. Vì sao phải phân biệt chưa nhận với chưa rõ kết quả, dù giao diện cả hai đều có thể chưa hiện mã đơn?
6. Một khoản hoàn đang chờ và một món hàng trả đang chờ kiểm định giới hạn hai quyền nào khác nhau?

<details>
<summary>Đáp án và giải thích câu hỏi tự kiểm tra</summary>

1. Khóa chỉ trỏ tới bản ghi có thể sửa hoặc xóa. Đơn cần giữ nội dung và phiên bản được chốt, nối với bản đồng ý, để việc sửa sổ ngày sau không đổi nơi giao lịch sử.
2. Không. Nơi giao, tập nhận giảm, phân bổ tiền từng đơn vị, nguồn phục vụ hoặc điều kiện quyền có thể khác dù tổng bằng nhau. Sự đồng ý phải gắn nội dung mua, không chỉ số tiền.
3. Không được ghi đè nơi nhận, phí hoặc trạng thái có thể xác nhận của lần chọn hiện hành. Có thể ghi nhận phản hồi thuộc lần cũ để giải thích kết quả xử lý, nhưng việc hiển thị và nhận đơn phải theo đúng lần chọn còn hiện hành.
4. Không. Hàng cuối hoặc lượt ưu đãi có thể đã thuộc giao dịch khác; hạn báo giá chỉ là một căn cứ. Mốc nhận đơn phải bảo đảm các điều kiện theo chính sách công bố, không suy từ nhãn còn hàng hoặc đồng hồ báo giá.
5. Chưa nhận là kết quả đã xác minh không có cam kết cần phục vụ; chưa rõ vẫn có thể đã có đơn. Với chưa rõ phải đối chiếu cùng ý định trước, tránh tạo đơn, giữ hoặc thu trùng chỉ để lấy phản hồi dễ nhìn hơn.
6. Khoản hoàn chờ đã chiếm phần quyền tiền được duyệt nên không được cấp lại cho cùng đơn vị. Hàng trả chờ kiểm định chưa được hứa bán; việc tiền đã hoàn không cấp quyền bán lại một món chưa đạt chất lượng. Hai sổ có liên kết nhưng không thay thế nhau.

</details>

## Checklist nghiệm thu

- [ ] Ghi đúng tập A:2/B:1/C:1 trước và sau đổi địa chỉ, không xóa B ngầm.
- [ ] Nối được G-117 v17, D2 v8, Q2, C2, I-117 và O-117 bằng nội dung bản thực tế.
- [ ] Chặn tổ hợp D2/Q1 trong lúc đánh giá và phản hồi lỗi thời không ghi đè lần chọn mới.
- [ ] Chứng minh khách chủ động chọn M80 và đồng ý đúng bản tăng 40.000đ hàng, 50.000đ phí.
- [ ] Đối chiếu A mỗi đơn vị 276.000đ, B 368.000đ, C 200.000đ và giảm tổng 80.000đ.
- [ ] Kiểm phí 70.000 + 20.000 − 40.000 = 50.000đ, tổng 1.170.000đ; phụ phí không bị hỗ trợ nhầm.
- [ ] Chạy nhánh B cuối với hai giao dịch; không có tổng cam kết B vượt một hoặc giữ trùng khi gửi lại.
- [ ] Phân biệt cùng I-117 đúng nội dung, cùng I-117 khác địa chỉ và I-117 chưa rõ kết quả.
- [ ] Kiểm riêng mốc 10:03, 10:04, 10:10; bảo toàn đơn nhận 10:02 và thu 10:05 đúng chính sách.
- [ ] Chạy thu cũ/thu muộn ở nhánh riêng; một khoản thực nhận chỉ tạo một nghĩa vụ hoàn tương ứng.
- [ ] Đối chiếu B hoàn 368.000đ, thêm A-1 276.000đ; phần chờ không được cấp lại và thu ròng cuối 526.000đ.
- [ ] Ghi rõ B nhận về chưa tăng lượng hứa bán; mỗi ca có đầu vào, thứ tự, bằng chứng và kết luận hoặc phần thiếu.

## Kết luận

Kết thúc bài thực hành, một hồ sơ đạt cần kể lại được cùng một câu chuyện từ phần khách chọn, nơi khách đồng ý, điều kiện cửa hàng nhận, lượng hàng dành, số thực thu đến quyền hoàn của mỗi đơn vị. Thay địa chỉ vào phút cuối không được biến dữ liệu cũ thành lời hứa mới, cũng không được viết lại cam kết đã tồn tại. Đúng màn hình chỉ là một phần; đúng hàng, đúng tiền và đúng quyền của chính giao dịch mới là kết quả cần nghiệm thu.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng để đối chiếu khái niệm và ranh giới nghiệp vụ, không biến các số tiền, vùng giả lập, chính sách giữ hàng hoặc bảo lưu trong bài thành mặc định của Shopify. Khi áp dụng cho sản phẩm thực tế, cần công bố lại chính sách tương ứng trước khi nghiệm thu.

1. [Shopify Help Center — Setting up shipping zones and rates](https://help.shopify.com/en/manual/fulfillment/setup/shipping-rates/setting-up-shipping-rates). Dùng để đối chiếu mối quan hệ giữa nơi nhận, vùng phục vụ và phí có thể chọn tại checkout, đặc biệt nhánh không có biểu phí cho vùng nhận.
2. [Shopify Help Center — Editing orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/editing-orders). Dùng để phân biệt sửa thông tin trước chấp nhận với sửa đơn đã đặt, khi thay đổi có thể ảnh hưởng phí, thanh toán hoặc việc thực hiện đơn.
3. [Shopify Help Center — Refunding orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/refunding-orders). Dùng để đối chiếu hoàn một phần, hoàn phí giao và lựa chọn nhập lại hàng như các quyết định cần xác định riêng; chính sách bảo lưu giá và số hoàn cụ thể vẫn theo dữ kiện bài.
