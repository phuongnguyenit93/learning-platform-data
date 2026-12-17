# Xác định phạm vi giao dịch từ xem sản phẩm đến kết thúc hậu mãi

> Phạm vi một giao dịch thương mại điện tử không chỉ nằm ở thao tác “Đặt hàng”, cũng không tự kết thúc khi đơn vị vận chuyển báo giao thành công. Cần theo dõi từ thông tin làm cơ sở mua hàng đến lúc các cam kết về hàng, tiền và quyền lợi hậu mãi của từng dòng đơn đã được thực hiện hoặc được giải quyết rõ ràng.

## Mục tiêu học tập

- Phân biệt phạm vi hành trình mua hàng, cam kết của đơn và nghĩa vụ hậu mãi để chọn đúng điểm bắt đầu, điểm kết thúc phân tích.
- Lập bản đồ sự kiện đầu-cuối gắn với dòng hàng, phần lượng, tiền và quyền lợi thay đổi ở từng chặng.
- Đặc tả tiêu chí nghiệm thu cho tranh mua đơn vị cuối, gửi lại yêu cầu đặt hàng và trả một phần mà không làm phát sinh cam kết hoặc khoản tiền lặp.
- Kiểm chứng số tiền hoàn theo dữ liệu dòng đơn đã chốt và xác định tác vụ cần giữ mở hoặc bàn giao trước khi đóng hồ sơ.

## 1. Phạm vi giao dịch là gì trong thương mại điện tử?

Một khách có thể xem sản phẩm nhiều lần, tạo giỏ hàng rồi bỏ đi, đặt một đơn, nhận hàng qua hai chuyến, trả một phần và được hoàn tiền sau đó. Nếu chỉ vẽ một đường từ “thêm vào giỏ” đến “thanh toán thành công”, phạm vi sẽ bỏ sót những thay đổi quan trọng: giá hết hiệu lực, ưu đãi không còn đủ điều kiện, tồn kho bị người khác mua trước, thanh toán chưa rõ kết quả hoặc quyền trả hàng chưa kết thúc.

Trong bài này, **phạm vi giao dịch** là tập hợp các đối tượng, sự kiện, cam kết, quyền lợi và nghĩa vụ phải được theo dõi để giải thích được kết quả mua bán. Nó bao gồm cả các kết quả không thành công và các nhánh sau khi giao hàng.

Phải phân biệt ba phạm vi có liên quan nhưng không trùng nhau:

| Phạm vi | Câu hỏi cần trả lời | Ví dụ |
| :--- | :--- | :--- |
| Hành trình mua hàng | Khách đã tương tác thế nào trước, trong và sau khi mua? | Xem sản phẩm, so sánh, lưu giỏ, đặt đơn, gửi yêu cầu trả hàng |
| Giao dịch của một đơn | Đơn này đã tạo ra cam kết gì về hàng và tiền? | Chốt giá, giữ hàng, thu tiền, giao các dòng hàng, hoàn tiền |
| Quan hệ hậu mãi | Sau giao dịch, khách còn quyền lợi hoặc yêu cầu nào cần giải quyết? | Một yêu cầu đổi hàng đang mở hoặc nghĩa vụ bảo hành vẫn còn hiệu lực |

Một phiên truy cập không nhất thiết sinh ra đơn. Một đơn có thể trải qua nhiều phiên truy cập, nhiều lần thử thanh toán và nhiều lần giao hàng. Một lần giao hàng thành công cũng không làm biến mất quyền gửi yêu cầu hậu mãi còn hợp lệ.

**Kết quả cần có khi xác định phạm vi:** với một giao dịch cụ thể, người phân tích phải chỉ ra được trạng thái hiện tại, sự kiện nào đã làm thay đổi trạng thái đó, dòng hàng nào bị ảnh hưởng, số tiền tương ứng và phần việc nào vẫn chưa được giải quyết.

## 2. Chọn điểm bắt đầu và điểm kết thúc có ý nghĩa

### 2.1. Bắt đầu phân tích từ thông tin ảnh hưởng đến quyết định mua

“Xem sản phẩm” chưa mặc nhiên là một cam kết bán hàng, nhưng thông tin được hiển thị tại đây có thể ảnh hưởng trực tiếp đến giao dịch về sau:

- Sản phẩm và biến thể mà khách thực sự chọn: kích thước, màu, dung lượng hoặc phiên bản.
- Giá hiển thị là giá của một sản phẩm, một biến thể hay một mức số lượng.
- Ưu đãi có điều kiện gì, áp dụng cho mặt hàng nào và hết hiệu lực khi nào theo chính sách của tình huống.
- Tình trạng “còn hàng” là thông tin tham khảo hay đã có lượng được giữ riêng cho khách.
- Chi phí giao hàng đang là ước tính hay đã được tính theo địa chỉ cụ thể.
- Điều kiện đổi trả nào đã được giới thiệu cho khách.

Không cần đưa mọi lần tải ảnh hoặc mọi thao tác điều hướng vào phạm vi nghiệp vụ của đơn. Cần đưa vào những thông tin mà việc thay đổi có thể làm khách phải trả số tiền khác, nhận hàng khác hoặc có quyền lợi khác.

Ví dụ: khách xem sản phẩm giá 300.000 đồng, nhưng đến bước xác nhận đã là 320.000 đồng. Phân tích phạm vi phải xác định bước nào thông báo và xin xác nhận mức giá mới. Không được coi giá ở trang sản phẩm và giá của đơn đã chốt là cùng một giá trị có thể cập nhật tùy ý.

### 2.2. Phân biệt kết thúc luồng tác nghiệp và kết thúc nghĩa vụ

Một hệ thống có thể dùng nhãn “Hoàn tất” để kết thúc quy trình giao hàng. Nhãn này chỉ có nghĩa chính xác khi biết **hoàn tất việc gì**:

- Hoàn tất giao hàng: mọi lượng hàng cần giao đã có kết quả xử lý.
- Hoàn tất thanh toán: phần tiền phải thu đã có kết quả rõ ràng.
- Hoàn tất một yêu cầu trả hàng: lượng hàng yêu cầu trả đã được chấp nhận hoặc từ chối có căn cứ.
- Hoàn tất hoàn tiền: khoản hoàn đã có bằng chứng kết quả, không chỉ mới gửi yêu cầu.
- Đóng hồ sơ giao dịch: không còn tác vụ đang treo trong phạm vi được định nghĩa; các nghĩa vụ kéo dài được ghi nhận và bàn giao nếu có.

Không nên dùng một điều kiện “đã giao = đóng giao dịch” cho tất cả những điều trên. Nếu phạm vi vận hành chỉ theo dõi đổi trả trong một khoảng nhất định, hồ sơ có thể được đóng theo quy tắc đó, nhưng không được tuyên bố mọi nghĩa vụ bảo hành hay tranh chấp khác đều hết hiệu lực. Các chính sách và yêu cầu áp dụng cần được xác minh riêng khi triển khai thực tế.

## 3. Bản đồ đầu-cuối: mỗi chặng thay đổi điều gì?

Bảng dưới đây là khung phân tích. Cách chốt giá, giữ hàng và xác nhận đơn có thể khác giữa các mô hình bán hàng; không được mặc định mọi doanh nghiệp dùng cùng một thời điểm.

| Chặng | Đối tượng cần theo dõi | Thay đổi cần làm rõ | Câu hỏi về ranh giới |
| :--- | :--- | :--- | :--- |
| Xem sản phẩm | Sản phẩm, biến thể, thông tin bán | Khách nhận thông tin để lựa chọn | Thông tin nào chỉ là ước tính? |
| Tạo giỏ | Giỏ, dòng giỏ, số lượng | Ghi nhận ý định mua và tính thử giá | Thêm vào giỏ có giữ hàng không? |
| Chuẩn bị đặt hàng | Bản tính tiền, địa chỉ, phương thức giao | Kiểm tra lại khả năng bán và điều kiện ưu đãi | Khi nào phải tính lại hoặc xin khách xác nhận lại? |
| Gửi yêu cầu đặt | Ý định đặt hàng, yêu cầu có định danh | Chuyển từ dự tính sang đề nghị tạo đơn | Gửi lại là cùng yêu cầu hay một giao dịch mới? |
| Chấp nhận đơn | Đơn, dòng đơn, cam kết giá và lượng | Chốt nội dung được chấp nhận | Chấp nhận toàn bộ hay chấp nhận từng phần? |
| Giữ hàng | Bản giữ chỗ theo dòng | Phân bổ lượng hàng cho giao dịch | Lượng giữ có hạn hiệu lực không? Giải phóng do sự kiện nào? |
| Thanh toán | Nghĩa vụ thu, lần thử, kết quả thu | Xác định tiền đã thu, chưa thu hoặc chưa rõ | Chưa nhận phản hồi có được coi là thất bại không? |
| Chuẩn bị và giao | Dòng hàng, kiện giao, bằng chứng giao | Chuyển lượng phải giao thành đã giao hoặc xử lý khác | Giao một kiện có hoàn tất toàn đơn không? |
| Hủy hoặc giao không thành | Phần lượng bị hủy, nghĩa vụ hoàn | Giảm phần phải thực hiện và xử lý tiền liên quan | Hàng đã xuất có còn xử lý như hủy trước giao không? |
| Đổi, trả, khiếu nại | Yêu cầu hậu mãi và lượng hàng liên quan | Xác định quyền được xử lý và quyết định cụ thể | Gửi yêu cầu có đồng nghĩa được chấp nhận không? |
| Hoàn tiền, thay thế | Khoản hoàn hoặc dòng hàng thay thế | Thực hiện quyền lợi đã được chấp nhận | Hoàn mới được yêu cầu hay đã có kết quả? |
| Đóng và lưu dấu vết | Hồ sơ giao dịch và hồ sơ hậu mãi | Không còn việc treo hoặc đã bàn giao có chủ sở hữu | Quyền lợi nào vẫn còn sau khi hồ sơ tác nghiệp đóng? |

### Sơ đồ các ranh giới cần theo dõi

```mermaid
flowchart TD
    A["Xem thông tin ảnh hưởng quyết định mua"] --> B["Giỏ hàng và bản tính tiền"]
    B --> C{"Đủ điều kiện chấp nhận?"}
    C -->|Không| D["Thông báo thay đổi hoặc từ chối"]
    D -->|Khách chọn lại| B
    C -->|Có| E["Chấp nhận cam kết theo dòng đơn"]
    E --> F["Thực hiện và đối soát hàng với tiền"]
    F --> G{"Còn kết quả chưa rõ hoặc việc treo?"}
    G -->|Có| H["Giữ tác vụ xác minh có chủ sở hữu"]
    H --> F
    G -->|Không| I{"Có yêu cầu hậu mãi đang mở?"}
    I -->|Có| J["Xét phần lượng và quyết định quyền lợi"]
    J --> K["Ghi kết quả và thực hiện quyền lợi được duyệt"]
    K --> F
    I -->|Không| L["Rà quyền lợi còn hiệu lực và điểm bàn giao"]
    L --> M["Đóng tác nghiệp hoặc bàn giao có truy vết"]
```

Đây là bản đồ **ranh giới phân tích**, không phải thứ tự xử lý bắt buộc cho mọi doanh nghiệp. Khối đối soát phải tiếp nhận cả kết quả giao thành công, hủy, giao không thành và thanh toán thất bại; mỗi kết quả cần quy tắc hàng và tiền tương ứng. Nhánh hậu mãi quay lại kiểm tra hàng và tiền vì “đã quyết định hoàn” vẫn chưa chứng minh “đã hoàn thành công”. Đóng tác nghiệp ở cuối sơ đồ không xóa quyền lợi còn hiệu lực được ghi nhận ở bước bàn giao.

Điểm quan trọng không phải tên màn hình mà là **sự kiện làm thay đổi quyền và nghĩa vụ**. Nút “Tiếp tục” có thể chỉ đổi màn hình; sự kiện “đơn được chấp nhận với giá đã chốt” mới tạo ra mốc nghiệp vụ cần kiểm soát.

## 4. Theo dõi đồng thời hàng, tiền và quyền lợi khách hàng

### 4.1. Không gom mọi thứ vào một trạng thái đơn

Một đơn “Đã thanh toán” vẫn có thể chưa được giao. Một đơn “Đã giao” vẫn có thể đang chờ hoàn một phần tiền. Một đơn “Đã hủy” vẫn có thể còn khoản tiền đã thu cần hoàn.

Phải giữ được ít nhất các góc nhìn sau:

| Góc nhìn | Thông tin không được mất |
| :--- | :--- |
| Cam kết đơn | Những dòng và số lượng đã được chấp nhận; phiên bản giá và điều kiện đã chốt |
| Hàng | Lượng giữ hiện tại, lượng đang giao, lượng đã giao, lượng hủy và lượng trả |
| Tiền | Số phải thu, số đã thu thành công, khoản hoàn được chấp nhận, khoản hoàn đã thành công |
| Hậu mãi | Phần lượng đủ điều kiện, yêu cầu đang xét, quyết định và việc thực hiện quyết định |
| Xử lý ngoại lệ | Việc chưa rõ kết quả, người hoặc hệ thống chịu trách nhiệm tiếp tục xử lý |

Các góc nhìn này có liên hệ, nhưng không thay thế nhau. Đặc biệt, tiền đã thu không được suy ra từ việc đơn tồn tại; hoàn tiền đã xong không được suy ra từ việc yêu cầu trả hàng được duyệt.

### 4.2. Dòng giỏ và dòng đơn có vai trò khác nhau

**Dòng giỏ** thể hiện lựa chọn hiện tại. Giá và điều kiện có thể được tính lại trước khi khách chốt. Nếu một ưu đãi hết hiệu lực, kết quả tính tiền cần phản ánh điều đó và cho khách biết trước khi tạo cam kết mới.

**Dòng đơn đã chốt** là căn cứ giải thích giao dịch đã được chấp nhận. Nó phải giữ được dữ liệu cần thiết để giải thích giá, lượng và quyền lợi tại thời điểm chốt, thay vì chỉ tra trạng thái hiện tại của danh mục hoặc chương trình khuyến mãi.

Ví dụ một dòng đơn có hai đơn vị cùng biến thể:

| Thuộc tính nghiệp vụ | Ví dụ |
| :--- | :--- |
| Mã dòng đơn | L1 |
| Sản phẩm/biến thể đã chốt | A, màu xanh, cỡ M |
| Số lượng đặt | 2 |
| Đơn giá trước giảm | 300.000 đồng |
| Tổng giảm phân bổ cho dòng | 60.000 đồng |
| Giá trị hàng sau giảm | 540.000 đồng |
| Chính sách hậu mãi áp dụng | Phiên bản được gắn với giao dịch |
| Lượng đã giao/đã trả | Được cập nhật theo sự kiện, không sửa số lượng đặt gốc để che lịch sử |

Chính dữ liệu ở cấp dòng cho phép trả lời “khách chỉ trả một trong hai chiếc thì được hoàn bao nhiêu?”. Nếu chỉ lưu tổng đơn, việc xử lý từng phần sẽ phụ thuộc vào suy đoán hoặc phải tính lại theo chính sách đã thay đổi.

### 4.3. Chuyển lượng hàng không phải cộng các con số độc lập

“Đã đặt 2”, “đã giao 2” và “đã trả 1” có thể cùng xuất hiện trong lịch sử. Không có nghĩa đã phát sinh tổng cộng năm đơn vị. Đó là các mốc trên cùng hai đơn vị ban đầu.

Trong mô hình đơn giản của bài học, cần phân biệt:

- **Lượng giữ hiện tại:** hàng đang được giữ cho phần chưa xuất; phải giảm khi phần đó được xuất hoặc giải phóng.
- **Lượng đã giao lũy kế:** kết quả giao thành công của các đơn vị thuộc đơn.
- **Lượng được chấp nhận trả:** phần đã giao có quyết định cho trả.
- **Lượng đã nhận trả:** kết quả tiếp nhận hàng; không mặc định mọi hàng nhận trả đều có thể bán lại ngay.
- **Lượng đã hoàn tiền:** phần quyền lợi tiền đã thực hiện; có thể khác thời điểm nhận lại hàng theo chính sách của tình huống.

Nếu có hàng thay thế, việc giao bổ sung hoặc đổi sản phẩm phải có dấu vết liên kết riêng. Không sửa âm thầm dòng gốc để lịch sử trông như chưa từng có sự cố.

## 5. Những mốc cần chốt rõ trước khi đặc tả giao dịch

### 5.1. Từ giá hiển thị đến giá cam kết

Phải xác định ba điều:

1. **Giá nào đang được dùng?** Giá sản phẩm, giá theo số lượng, ưu đãi dòng, ưu đãi giỏ và phí giao hàng có thể là các thành phần khác nhau.
2. **Giá có hiệu lực đến đâu?** Kết quả tính thử không tự động là một cam kết giữ nguyên giá vô thời hạn.
3. **Nếu thay đổi thì khách biết ở đâu?** Không được chỉ thay số tiền sau khi khách đã gửi xác nhận mà không có quy tắc xử lý được thống nhất.

Các khoản giảm ở cấp giỏ cần có căn cứ phân bổ xuống dòng để tính hủy và trả từng phần. Nếu ưu đãi yêu cầu mua cả bộ, phải chỉ rõ việc trả một phần có dẫn đến điều chỉnh ưu đãi hay không. Không tự suy luận “trả một món thì luôn hoàn đúng giá niêm yết” hoặc “luôn thu hồi toàn bộ ưu đãi”.

### 5.2. Từ khả dụng tham khảo đến lượng hàng được giữ

Hai khách có thể cùng nhìn thấy một sản phẩm còn một đơn vị. Kết quả xem trang không phải bằng chứng cả hai đã có quyền mua đơn vị cuối.

Phạm vi phải bao gồm mốc phân bổ lượng có thẩm quyền và cách trả kết quả cho bên không được phân bổ. Tại một thời điểm, tổng lượng giữ có hiệu lực không được vượt quá lượng cho phép phân bổ theo chính sách đã chọn. Nếu được bán chờ hàng hoặc bán đặt trước thì cần mô tả đó là một loại cam kết khác, không giả vờ hàng đã sẵn sàng.

Khi lượng giữ hết hiệu lực nhưng một kết quả thanh toán thành công đến muộn, phạm vi không được bỏ rơi khách ở giữa hai hệ thống. Cần có một nhánh được định nghĩa: xác nhận lại khả năng thực hiện, đề xuất phương án cần khách đồng ý hoặc hoàn tiền theo chính sách. Không hứa giao hàng không còn khả năng cung cấp.

### 5.3. Từ yêu cầu đến kết quả đã biết

Các cặp trạng thái sau không đồng nghĩa:

| Mới phát sinh yêu cầu | Đã có kết quả nghiệp vụ |
| :--- | :--- |
| Khách bấm đặt hàng | Đơn đã được chấp nhận hoặc bị từ chối rõ ràng |
| Gửi yêu cầu thu tiền | Có bằng chứng thu thành công, thất bại hoặc đang cần xác minh |
| Tạo vận đơn | Hàng đã giao thành công hoặc có kết quả giao khác |
| Duyệt trả hàng | Các việc tiếp nhận, xử lý và hoàn tiền tương ứng đã xong |
| Gửi yêu cầu hoàn | Có kết quả khoản hoàn và mã tham chiếu liên quan |

Mất kết nối chỉ chứng minh bên gọi chưa nhận được phản hồi. Nó không chứng minh chắc chắn giao dịch phía bên kia chưa được thực hiện. Phạm vi cần có trạng thái chưa rõ kết quả và hoạt động xác minh tiếp theo, thay vì tạo ngay một giao dịch mới có thể thu tiền lần nữa.

## 6. Ví dụ hoàn chỉnh: một đơn, hai dòng, một lần trả từng phần

### 6.1. Dữ kiện và chính sách giả định

Ví dụ dưới đây là dữ liệu học tập độc lập, không đại diện cho chính sách của một sàn hay quy định pháp lý cụ thể.

Khách mua tại cửa hàng bán lẻ trực tiếp, thanh toán trước và giao trong một kiện:

| Dòng | Mặt hàng | Số lượng | Đơn giá | Thành tiền trước giảm |
| :--- | :--- | ---: | ---: | ---: |
| L1 | Áo A, xanh, cỡ M | 2 | 300.000 | 600.000 |
| L2 | Túi B, đen | 1 | 200.000 | 200.000 |
| **Tổng hàng** | | **3** | | **800.000** |

Đơn vị tiền là đồng. Giả định rõ các chính sách sau để bài có một kết quả xác định:

- Phiếu giảm 80.000 đồng áp dụng cho toàn bộ phần hàng 800.000 đồng; không áp dụng cho phí giao.
- Khoản giảm được phân bổ theo giá trị trước giảm: L1 nhận 60.000 đồng, L2 nhận 20.000 đồng. Không có chênh lệch làm tròn trong ví dụ này.
- Hai chiếc áo của L1 có điều kiện giá giống nhau nên mỗi chiếc nhận giảm 30.000 đồng.
- Phí giao là 30.000 đồng; tổng tiền khách phải trả là 750.000 đồng.
- Thêm vào giỏ không giữ hàng. Giữ hàng được thực hiện ở bước xác nhận khả năng đáp ứng trước khi chấp nhận đơn; nếu thất bại thì không chấp nhận đơn và không khởi tạo thu tiền.
- Sau khi giao đủ, một chiếc áo được chấp nhận trả. Trong nhánh này cửa hàng hoàn tiền hàng sau giảm của chiếc đó, không điều chỉnh lại ưu đãi của phần còn giữ, không hoàn phí giao và không thu thêm phí trả hàng.
- Chỉ những kết quả có bằng chứng xử lý thành công mới được ghi nhận là thu tiền hoặc hoàn tiền thành công.

Đây là lựa chọn chính sách phục vụ phân tích, không phải một quy tắc phổ quát. Một chính sách khác về hoàn phí giao hoặc thu hồi ưu đãi cần một nhánh tính riêng.

### 6.2. Dòng thời gian và tác động của từng sự kiện

| Mốc | Sự kiện | Tác động về hàng | Tác động về tiền và quyền lợi |
| :--- | :--- | :--- | :--- |
| T1 | Khách xem và chọn sản phẩm | Chưa giữ riêng hàng | Giá hiển thị làm cơ sở lựa chọn, chưa có khoản thu |
| T2 | Giỏ có L1 × 2 và L2 × 1 | Vẫn chưa giữ hàng | Tính thử 800.000 − 80.000 + 30.000 = 750.000 |
| T3 | Khách xác nhận bản tính tiền còn hiệu lực | Kiểm tra và giữ đủ A × 2, B × 1 | Chốt các thành phần giá và phân bổ giảm cho đơn được chấp nhận |
| T4 | Đơn O-101 được chấp nhận | Phần lượng của đơn có căn cứ phân bổ | Nghĩa vụ thu là 750.000; chưa được ghi đã thu chỉ vì có đơn |
| T5 | Có kết quả thu thành công | Không tạo thêm lần giữ | Đã thu 750.000; lưu dấu vết kết quả thu |
| T6 | Xuất và giao đủ ba đơn vị | Lượng giữ được chuyển sang thực hiện giao; xác nhận đã giao A × 2, B × 1 | Việc giao xong không tự xóa quyền gửi yêu cầu hậu mãi |
| T7 | Khách gửi R-101 xin trả A × 1 | Chưa tự tăng tồn có thể bán | Đang xét yêu cầu; chưa ghi đã hoàn tiền |
| T8 | Chấp nhận yêu cầu, nhận lại một áo theo quy trình | L1 đã giao 2, đã nhận trả 1; kiểm tra hàng trả riêng | Quyền hoàn được xác định là 270.000 |
| T9 | Khoản hoàn có kết quả thành công | Không thay đổi lịch sử lượng đặt hoặc đã giao | Đã hoàn 270.000; số tiền thu ròng còn 480.000 |
| T10 | Đóng R-101 và kiểm tra điều kiện đóng hồ sơ | Không còn việc hàng hóa đang treo trong nhánh này | Không còn khoản hoàn đang chờ; quyền lợi còn hiệu lực được giữ hoặc bàn giao rõ |

Tính tiền trả một chiếc áo:

```text
Giá trị L1 sau giảm = 2 × 300.000 − 60.000 = 540.000
Giá trị một chiếc A sau giảm = 540.000 / 2 = 270.000
Tiền hoàn nhánh trả A × 1 = 270.000
Tiền thu ròng sau hoàn = 750.000 − 270.000 = 480.000
Giá trị hàng khách giữ = 270.000 + 180.000 = 450.000
Đối chiếu nhánh này: 480.000 = 450.000 + 30.000 phí giao không hoàn
```

Không gọi 480.000 đồng là doanh thu kế toán chỉ từ phép tính trên. Đây là số tiền thu ròng của tình huống sau hoàn; việc ghi nhận doanh thu cần một phạm vi và căn cứ kế toán riêng.

### 6.3. Bản ghi phạm vi có thể bàn giao

| Nội dung | Quyết định của ví dụ |
| :--- | :--- |
| Đơn được chấp nhận | O-101, L1 × 2 và L2 × 1; không cho chấp nhận một phần trong luồng ban đầu |
| Giá cam kết | Tổng 750.000, gồm hàng sau giảm 720.000 và giao 30.000 |
| Căn cứ trả từng phần | Dòng L1 đã chốt; một áo có giá trị sau giảm 270.000 |
| Định danh khi gửi lại | Cùng ý định đặt với cùng nội dung được liên kết tới kết quả O-101, không tạo thêm đơn |
| Mốc giữ và nhả hàng | Giữ trước chấp nhận; nhả phần chưa thực hiện nếu đơn không thể tiếp tục theo chính sách |
| Điều kiện trả | Yêu cầu được kiểm tra theo điều kiện đã áp dụng cho giao dịch; chỉ chấp nhận một áo trong R-101 |
| Hoàn tiền | Liên kết tới R-101 và khoản đã thu; kết quả thành công 270.000 |
| Không thuộc nhánh này | Đổi sang sản phẩm khác, tranh chấp thanh toán hoặc giao thiếu; nếu phát sinh phải mở nhánh riêng |
| Đóng hồ sơ | Hàng và tiền không còn tác vụ chưa rõ; hồ sơ quyết định và quyền lợi còn lại được bảo toàn |

Ba lý do thiết kế quan trọng:

1. **Chốt giảm ở cấp dòng** để hoàn một phần không phải tính lại theo một chương trình khuyến mãi hiện tại đã thay đổi.
2. **Tách yêu cầu khỏi kết quả** để R-101 được duyệt không bị hiểu nhầm là khách đã nhận được tiền.
3. **Giữ lịch sử lượng gốc** để thấy khách đã đặt và nhận hai áo, sau đó trả một áo, thay vì sửa đơn thành “mua một áo” rồi mất dấu vết.

### 6.4. Hai nhánh ngoại lệ không được cộng vào nhánh chính

**Nhánh A: người khác lấy được túi B cuối cùng trước bước giữ hàng.** Theo chính sách đã nêu, đơn chưa được chấp nhận nếu không giữ đủ cả ba đơn vị. Hệ thống trả kết quả không thể chốt bản mua hiện tại; khách có thể tạo lựa chọn mới và xác nhận lại giá, ưu đãi, phí giao. Không được âm thầm bỏ B rồi vẫn dùng phép tính của giỏ cũ. Nhánh này chưa thu tiền, nên không cộng thêm một khoản hoàn vào 270.000 của nhánh trả hàng chính.

**Nhánh B: phản hồi thu tiền bị mất nhưng kết quả phía thanh toán là thành công.** O-101 và lần thu hiện tại phải được xác minh, không tạo một đơn và một lần thu mới chỉ vì khách bấm lại. Trong lúc chưa rõ kết quả, thông tin cho khách phải thể hiện đang xác minh. Nếu về sau phát hiện kết quả thành công nhưng cam kết hàng đã không còn khả năng thực hiện, phải đi theo nhánh xử lý được định nghĩa, không coi cả tiền lẫn quyền được giải quyết của khách là biến mất.

## 7. Tiêu chí nghiệm thu tại các ranh giới dễ sai

Các tiêu chí dưới đây kiểm tra **phạm vi và kết quả nghiệp vụ**, không áp đặt một công nghệ triển khai cụ thể.

### 7.1. Nhiều người mua sản phẩm cuối

**Cho trước:** chỉ một túi B còn được phép phân bổ; hai khách đều đã thấy B còn hàng và đều gửi xác nhận mua. Cả hai giỏ đều chưa giữ hàng.

**Khi:** hai yêu cầu cùng đến mốc phân bổ hàng có thẩm quyền.

**Thì:** chỉ một giao dịch được giữ đơn vị B đó theo chính sách bán hàng giả định. Bên không giữ được hàng nhận kết quả không thể chấp nhận đơn theo nội dung hiện tại và không bị thu tiền trong nhánh ví dụ. Không được có hai xác nhận chắc chắn sẽ giao cùng một đơn vị cuối.

Nếu doanh nghiệp chấp nhận đặt trước, tiêu chí phải tách riêng kết quả “đặt trước” và “có hàng sẵn”; không dùng đặt trước như cách che lỗi bán vượt lượng đã cam kết.

### 7.2. Khách gửi lại yêu cầu đặt hàng

**Cho trước:** yêu cầu có định danh K-101, nội dung đã được chấp nhận thành O-101; khách chưa nhận được phản hồi.

**Khi:** khách gửi lại cùng K-101 với cùng nội dung trong phạm vi hiệu lực đã định nghĩa.

**Thì:** trả về hoặc liên kết tới kết quả cũ; không tạo đơn thứ hai, không giữ hàng thêm và không khởi tạo thu tiền lần nữa chỉ vì nhận lại yêu cầu đó.

Nếu cùng định danh nhưng đổi số lượng hoặc mặt hàng, không được lặng lẽ sửa O-101 hay coi đó là yêu cầu lặp hoàn toàn tương đương. Cần trả kết quả xung đột hoặc yêu cầu khách bắt đầu một ý định đặt mới theo quy tắc đã định nghĩa.

### 7.3. Thanh toán chưa rõ kết quả

**Cho trước:** O-101 đang có một lần thử thu 750.000 đồng; bên gọi bị ngắt trước khi nhận kết quả.

**Khi:** khách quay lại kiểm tra đơn.

**Thì:** hệ thống không tự đồng nhất “chưa có phản hồi” với “chắc chắn chưa thu”. Phải có việc xác minh tiếp theo và chủ sở hữu xử lý; nếu đã thu thành công thì không thu lặp từ cùng một ý định chỉ để đưa màn hình về trạng thái dễ hiển thị.

### 7.4. Trả một phần đơn

**Cho trước:** khách đã nhận và thanh toán đủ O-101; R-101 chỉ được chấp nhận cho một áo A theo chính sách ví dụ.

**Khi:** xác định tiền hoàn.

**Thì:** khoản hoàn của nhánh này là 270.000 đồng; không phải 300.000 đồng theo giá trước giảm và không phải 540.000 đồng của cả dòng. Lịch sử vẫn thể hiện đã đặt hai áo, đã giao hai áo và đã nhận trả một áo. L2 cùng phí giao được xử lý đúng chính sách đã nêu, không tự hoàn theo.

**Khi:** một thông báo kết quả hoàn đã xử lý được nhận lại lần nữa.

**Thì:** chỉ ghi nhận kết quả của cùng khoản hoàn, không tạo thêm một khoản 270.000 đồng mới. Nếu khách xin trả chiếc áo còn lại, đó là một phần lượng khác cần kiểm tra riêng, không phải hệ quả tự động của thông báo lặp.

## 8. Giao hàng và hậu mãi: ranh giới cần giữ lại

### 8.1. Chia kiện không được làm mất dòng hàng

Một đơn có thể chia kiện theo kho, thời điểm sẵn hàng hoặc đơn vị vận chuyển. Khi đó:

- Mỗi kiện cần liên kết tới dòng và lượng thực sự được giao.
- Một kiện thành công không đồng nghĩa tất cả dòng đã giao.
- Hàng giao thiếu, thất lạc hoặc giao không thành cần có kết quả xử lý tương ứng, không chỉ đổi một nhãn chung.
- Nếu mốc kiểm tra quyền trả hàng dựa trên việc nhận hàng, cần biết mốc nhận của phần hàng liên quan theo chính sách đã chọn.

Phân tích phạm vi không cần mô tả toàn bộ cách hãng vận chuyển tối ưu lộ trình. Nhưng phải bao gồm các kết quả của hãng vận chuyển làm thay đổi trạng thái giao và quyền lợi khách hàng.

### 8.2. Hủy, trả và đổi là các nhánh khác nhau

| Nhánh | Bản chất | Điểm cần làm rõ |
| :--- | :--- | :--- |
| Hủy trước khi thực hiện | Ngừng một phần hoặc toàn bộ cam kết chưa thực hiện | Có thể nhả lượng giữ nào, phải hoàn phần đã thu nào? |
| Khách từ chối nhận hoặc giao không thành | Việc thực hiện giao không đạt kết quả dự kiến | Hàng đang ở đâu, phí và tiền xử lý theo chính sách nào? |
| Trả sau khi nhận | Xét quyền trả đối với phần đã giao | Lượng đủ điều kiện, quyết định, nhận hàng trả và số tiền được hoàn |
| Đổi hàng | Xử lý hàng cũ và cam kết hàng thay thế | Giá trị chênh lệch, tồn hàng thay thế, quan hệ với yêu cầu cũ |

Không thể áp cùng một hành động “hủy đơn” để xóa mọi trường hợp. Ví dụ hàng đã giao rồi trả lại cần lịch sử tiếp nhận và quyết định hậu mãi, không chỉ nhả lượng giữ vốn đã hết ở bước xuất hàng.

### 8.3. Nhận hàng trả không tự động tạo hàng sẵn bán

Phần phạm vi liên quan đến khách cần ghi nhận việc hàng đã được nhận trả và quyền lợi tương ứng đã được xử lý đến đâu. Việc kiểm định, sửa chữa hoặc đưa hàng vào tồn bán lại có thể là một quy trình riêng, nhưng phải có giao diện bàn giao và kết quả cần thiết. Không tăng lượng có thể bán ngay chỉ vì khách đã tạo một yêu cầu trả hàng.

## 9. Điều kiện đóng hồ sơ và cách bàn giao việc còn mở

Trước khi kết luận “giao dịch đã được giải quyết”, cần trả lời được các câu hỏi cụ thể:

1. Mọi dòng và phần lượng của đơn đã có kết quả: giao, hủy, thay thế hoặc nhánh xử lý được chấp nhận?
2. Có còn lượng giữ hiệu lực cho phần không còn phải thực hiện không?
3. Các khoản phải thu, đã thu, được hoàn và đã hoàn có thể giải thích bằng sự kiện và quyết định tương ứng không?
4. Có lần thanh toán hoặc hoàn tiền nào vẫn chưa rõ kết quả không?
5. Có yêu cầu hậu mãi nào chưa quyết định, quyết định rồi nhưng chưa thực hiện, hoặc chưa thông báo kết quả cần thiết cho khách không?
6. Nếu đóng quy trình tác nghiệp nhưng còn quyền lợi kéo dài, ai tiếp nhận và khách dùng mã nào để tra cứu?

Không được đóng hồ sơ chỉ để hết việc hiển thị trên hàng đợi. Một ngoại lệ được bàn giao có thể nằm ngoài quy trình hiện tại, nhưng phải có chủ sở hữu, nội dung cần xử lý và liên kết tới giao dịch ban đầu. Ghi “xử lý thủ công” mà không ai nhận trách nhiệm không phải một kết quả đầu-cuối.

Các số tiền, dòng hàng và trạng thái đã chốt phải còn giải thích được khi chương trình ưu đãi kết thúc hoặc sản phẩm bị ngừng bán. Nếu phải mở lại một hồ sơ do kết quả đến muộn, việc mở lại cần có lý do và dấu vết, không âm thầm sửa mất kết quả trước đó.

## Lỗi thường gặp và cách sửa

| Cách làm thiếu | Hệ quả | Cách sửa trong phạm vi bài học |
| :--- | :--- | :--- |
| Chỉ mô tả từ nút đặt đến màn hình thành công | Bỏ sót giá thay đổi, mất phản hồi và yêu cầu lặp | Mở rộng tới thông tin ảnh hưởng giao dịch, định danh ý định đặt và kết quả chưa rõ |
| Dùng giá hiện tại để hoàn tiền cho đơn cũ | Hoàn sai vì mất giá đã chốt và phân bổ giảm | Dùng căn cứ của dòng đơn gốc cùng chính sách điều chỉnh đã được xác định |
| Coi hàng trong giỏ là đã giữ cho khách | Hai giỏ đều được hứa bán đơn vị cuối | Xác định rõ mốc giữ hàng có thẩm quyền và cách từ chối khi không đủ lượng |
| Coi đã giao là hết hậu mãi | Yêu cầu hợp lệ của khách bị rơi khỏi luồng | Tách trạng thái giao, trạng thái hậu mãi và điều kiện đóng hồ sơ |
| Đổi số lượng đặt gốc sau khi khách trả một món | Không còn giải thích được đã bán, giao và trả bao nhiêu | Giữ dữ liệu gốc, ghi riêng các sự kiện và phần lượng bị ảnh hưởng |
| Coi duyệt trả bằng đã hoàn | Khách chưa nhận tiền nhưng hệ thống báo xong | Theo dõi quyền hoàn và kết quả thực hiện khoản hoàn tách biệt |
| Đẩy mọi ngoại lệ sang “ngoài phạm vi” | Không có ai xử lý tiền đã thu hoặc hàng chưa giao | Chỉ rõ điểm bàn giao, chủ sở hữu và kết quả cần trả về cho giao dịch |

## Bài thực hành

### Bài 1 — Bản tính tiền thay đổi trước xác nhận

Khách có một sản phẩm giá 400.000 đồng trong giỏ. Kết quả tính thử cho phép giảm 40.000 đồng, phí giao 20.000 đồng. Trước khi khách xác nhận đặt, ưu đãi không còn hiệu lực theo chính sách của tình huống. Khách chưa được giữ hàng và chưa bị thu tiền.

Yêu cầu: viết chuỗi sự kiện từ kết quả tính thử đến kết quả đặt hàng; chỉ rõ số tiền nào cần khách xác nhận và điều gì không được tự ý thực hiện.

### Bài 2 — Hai kiện, một yêu cầu trả

Đơn có L1 × 2 và L2 × 1. Kiện thứ nhất đã giao L1 × 1, kiện thứ hai chứa phần còn lại đang được giao. Khách xin trả chiếc L1 đã nhận. Chính sách tình huống cho phép gửi yêu cầu đối với phần đã nhận mà không cần đợi giao đủ toàn đơn.

Yêu cầu: lập bảng theo từng dòng và phần lượng để thể hiện việc đã giao, đang giao và yêu cầu trả. Nêu vì sao một nhãn “đang giao” cho cả đơn chưa đủ để quyết định yêu cầu của khách.

### Bài 3 — Đóng hồ sơ có khoản hoàn đang xác minh

Một yêu cầu trả được duyệt hoàn 270.000 đồng. Hệ thống đã gửi yêu cầu hoàn, nhưng chưa nhận được kết quả cuối. Nhân viên đề nghị đóng đơn vì hàng trả đã được nhận đủ.

Yêu cầu: quyết định có thể tuyên bố đã giải quyết xong giao dịch hay không; liệt kê việc cần giữ mở hoặc bàn giao và bằng chứng cần có trước khi nói “đã hoàn tiền”.

### Bài 4 — Đơn vị cuối, yêu cầu lặp và nội dung xung đột

Cửa hàng còn đúng một túi B, giá 200.000 đồng, không giảm giá và miễn phí giao. Thêm vào giỏ không giữ hàng; chỉ chấp nhận đơn khi giữ đủ lượng. Khách A gửi K-A mua một túi, khách B gửi K-B mua một túi. K-A thắng ở mốc phân bổ có thẩm quyền và được chấp nhận thành O-A; K-B đến mốc này sau khi túi đã được giữ cho O-A. Sau đó nhận thêm hai thông điệp: K-A với nguyên nội dung mua một túi và K-A nhưng đổi thành mua hai túi. Mọi thông điệp nằm trong phạm vi hiệu lực định danh của tình huống. Chỉ khởi tạo thu tiền cho đơn được chấp nhận, và cùng định danh nhưng khác nội dung phải bị từ chối do xung đột.

Yêu cầu: lập bảng kết quả cho bốn lượt: K-A ban đầu, K-B, K-A lặp nguyên nội dung, K-A đổi số lượng. Ghi rõ đơn liên quan, lượng được giữ thêm, nghĩa vụ thu tiền và phản hồi khách cần nhận. Nêu hai điều kiện phải kiểm tra trước khi tuyên bố hồ sơ O-A đã được giải quyết sau giao hàng.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1:** kết quả cũ là 380.000 đồng, gồm 400.000 − 40.000 + 20.000. Chuỗi sự kiện cần nêu: tính thử 380.000 → phát hiện ưu đãi hết hiệu lực → tính lại và thông báo 420.000 → chờ khách xác nhận → kiểm tra các điều kiện chấp nhận đơn còn lại rồi trả kết quả đặt. Nếu được chấp nhận thì lưu giá và điều kiện mới cho đơn; đề không cho dữ kiện để kết luận chắc chắn về lượng tồn. Không tự thu 420.000 đồng chỉ dựa vào việc khách đã nhìn thấy bản tính thử 380.000 đồng. Nếu khách không chấp nhận thì nhánh này dừng mà không phát sinh khoản thu.

**Bài 2:** bảng tại thời điểm khách gửi yêu cầu:

| Dòng/phần lượng | Đã giao | Đang giao | Đang yêu cầu trả | Đã nhận trả theo dữ kiện |
| :--- | ---: | ---: | ---: | ---: |
| L1, chiếc trong kiện thứ nhất | 1 | 0 | 1 | 0 |
| L1, chiếc trong kiện thứ hai | 0 | 1 | 0 | 0 |
| L2, chiếc trong kiện thứ hai | 0 | 1 | 0 | 0 |

Lượng đặt gốc của L1 vẫn là 2, L2 vẫn là 1. Có thể tiếp nhận yêu cầu cho phần L1 đã nhận theo chính sách đề bài, nhưng chưa được kết luận yêu cầu đã được duyệt hoặc tiền đã hoàn. Trạng thái tổng đơn chỉ giúp tóm tắt, không xác định được phần lượng mà quyền trả đang áp dụng.

**Bài 3:** chưa đủ căn cứ để báo giao dịch đã được giải quyết toàn bộ hoặc đã hoàn tiền. Phần nhận hàng trả có thể xong, nhưng khoản hoàn còn chưa rõ kết quả. Cần giữ mở tác vụ xác minh, hoặc bàn giao rõ cho đầu mối xử lý thanh toán được chỉ định, với mã khoản hoàn, yêu cầu trả liên quan, khoản thu gốc và số tiền 270.000 đồng. Trước khi nói “đã hoàn tiền” cần kết quả thành công đáng tin cậy gắn đúng khoản hoàn và số tiền; nếu kết quả là thất bại thì tiếp tục xử lý quyền hoàn còn chưa thực hiện. Không tạo thêm khoản hoàn chỉ để thay thế phản hồi đang thiếu mà chưa kiểm tra khoản trước, vì khoản cũ có thể đã được thực hiện.

**Bài 4:** kết quả cần giữ nhất quán theo ý định đặt và phần lượng đã phân bổ:

| Lượt nhận | Đơn và lượng giữ thêm của lượt | Nghĩa vụ thu và kết quả trả cho khách |
| :--- | :--- | :--- |
| K-A ban đầu, mua một túi | Tạo O-A; giữ thêm B × 1 | Phát sinh nghĩa vụ thu 200.000 đồng của O-A; trả xác nhận đơn theo cam kết này |
| K-B, mua một túi | Không chấp nhận đơn; không giữ thêm | Không phát sinh nghĩa vụ thu theo chính sách tình huống; báo không còn lượng để chấp nhận lựa chọn hiện tại |
| K-A lặp nguyên nội dung | Liên kết lại O-A; không giữ thêm | Không phát sinh nghĩa vụ hay lần thu mới chỉ do nhận lại thông điệp; trả kết quả hiện có của O-A |
| K-A đổi thành hai túi | Không sửa O-A, không tạo đơn mới; không giữ thêm | Từ chối do xung đột nội dung; không phát sinh khoản thu mới. Muốn mua lựa chọn khác phải bắt đầu ý định mới theo quy tắc đã định |

Tổng lượng giữ có hiệu lực vẫn chỉ là một túi, tổng nghĩa vụ thu của các kết quả được chấp nhận là 200.000 đồng. Đây chưa phải bằng chứng đã thu 200.000 đồng. Sau giao hàng cần kiểm tra ít nhất: (1) kết quả hàng và tiền của O-A đã rõ, không còn tác vụ thu hoặc hoàn treo; (2) yêu cầu hậu mãi đã mở được giải quyết hoặc bàn giao có người nhận, còn quyền lợi hiệu lực vẫn tra cứu được. Hai điều kiện này tránh biến việc giao xong thành tuyên bố mọi nghĩa vụ đã chấm dứt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao thông tin ở trang sản phẩm có thể thuộc phạm vi phân tích giao dịch dù một lần xem chưa tạo ra đơn?
2. Vì sao “đóng hồ sơ tác nghiệp” cần được phân biệt với “kết thúc mọi nghĩa vụ hậu mãi”?
3. Một trạng thái tổng “Đã giao” có đủ để quyết định quyền trả của từng dòng trong đơn chia kiện không? Cần thêm dữ liệu gì?
4. Vì sao nhận được hàng trả không tự động làm tăng lượng hàng sẵn bán?
5. Một nhánh được chuyển sang quy trình khác phải giữ những thông tin nào để không trở thành việc bị bỏ rơi ngoài phạm vi?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. Vì thông tin giá, biến thể, khả dụng hoặc điều kiện đổi trả có thể ảnh hưởng lựa chọn và sự xác nhận của khách. Cần xác định phần nào là tham khảo và phần nào được chốt lại, thay vì giả định mọi giá trị hiển thị đều là cam kết cuối cùng.
2. Vì đóng tác nghiệp chỉ xác nhận một tập công việc đã xong hoặc đã được bàn giao. Quyền lợi còn hiệu lực có thể tiếp tục sau mốc đó; giữ chính sách áp dụng, đầu mối và liên kết tra cứu giúp khách vẫn được xử lý đúng.
3. Không đủ, vì các phần lượng có thể được nhận vào các mốc khác nhau. Cần liên kết kiện với dòng và lượng đã nhận, mốc nhận liên quan, điều kiện hậu mãi đã áp dụng cùng các yêu cầu hoặc quyết định đã có để kiểm tra đúng phần lượng và tránh xử lý lặp.
4. Vì đã nhận trả chỉ là một sự kiện tiếp nhận, chưa chứng minh chất lượng hoặc quyết định cho phép bán lại. Phải có kết quả kiểm tra và bàn giao tới quy trình tồn phù hợp; nếu bỏ qua thì có thể hứa bán hàng hỏng hoặc hàng chưa được xác minh.
5. Cần giữ mã giao dịch và dòng hoặc khoản tiền liên quan, nội dung và kết quả còn thiếu, người nhận trách nhiệm, mã hồ sơ ở quy trình nhận bàn giao và cách cập nhật kết quả trở lại. Nhờ đó việc chuyển phạm vi vẫn giải thích được quyền lợi của khách, không chỉ ghi một nhãn “thủ công”.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt rõ thông tin tham khảo khi xem sản phẩm, kết quả tính thử và giá được khách xác nhận cho đơn.
- [ ] Mỗi mốc chấp nhận đơn chỉ ra được dòng, phần lượng, giá và điều kiện đã chốt.
- [ ] Chỉ rõ mốc giữ và giải phóng hàng; ca hai người mua đơn vị cuối không tạo hai cam kết hàng sẵn có.
- [ ] Cùng định danh đặt và cùng nội dung không tạo thêm đơn, lượng giữ hoặc khoản thu; khác nội dung có kết quả xung đột rõ ràng.
- [ ] Theo dõi kết quả thu và hoàn tách khỏi thao tác gửi yêu cầu; ca mất phản hồi còn tác vụ xác minh có người chịu trách nhiệm.
- [ ] Mỗi kiện giao ánh xạ được tới dòng và lượng, không dùng kết quả một kiện để kết luận toàn bộ đơn đã giao.
- [ ] Hủy trước giao, trả sau giao và đổi hàng có nhánh riêng; không xóa hoặc sửa mất lượng đặt gốc.
- [ ] Hoàn từng phần giải thích được bằng giá chốt, phân bổ giảm, lượng được chấp nhận và quy tắc phí của nhánh; đã kiểm tra số tiền đối chiếu.
- [ ] Không biến tạo yêu cầu trả thành đã nhận hàng trả, hoặc biến nhận hàng trả thành tồn sẵn bán khi chưa có kết quả kiểm tra cần thiết.
- [ ] Trước khi đóng, kiểm tra việc hàng và tiền còn treo, hồ sơ hậu mãi đang mở và bàn giao quyền lợi còn hiệu lực với mã tra cứu, chủ sở hữu.

## 10. Ghi nhớ

Phạm vi giao dịch tốt nối được **thông tin mua hàng → cam kết đơn → thực hiện hàng và tiền → giải quyết hậu mãi**. Ở mỗi mốc, cần biết ai có quyền xác nhận kết quả, dòng hàng nào thay đổi và căn cứ nào giải thích số tiền hoặc quyền lợi của khách.

Đừng dùng màn hình thành công, trạng thái đơn tổng hoặc phản hồi của một hệ thống ngoài làm điểm kết thúc cho toàn bộ câu chuyện. Hãy kết thúc bằng kết quả đã được xác minh, hoặc bằng một bàn giao rõ ràng cho nghĩa vụ còn tiếp tục.

## Tài liệu tham khảo

Các tài liệu dưới đây minh họa cách một nền tảng cụ thể tách các phần của giao dịch. Dùng để đối chiếu phạm vi và thuật ngữ, không lấy chính sách của nhà cung cấp làm quy tắc mặc định cho mọi cửa hàng.

1. [Shopify Help Center — How order statuses work](https://help.shopify.com/en/manual/fulfillment/managing-orders/order-status): tra cứu các góc trạng thái đơn, thanh toán, thực hiện đơn và trả hàng để kiểm tra giới hạn của một nhãn tổng.
2. [Shopify Help Center — Returns and exchanges](https://help.shopify.com/en/manual/fulfillment/managing-orders/returns): đối chiếu các việc liên quan đến trả, đổi và hoàn tiền khi xác định phạm vi hậu mãi.
3. [Shopify Help Center — Refunding orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/refunding-orders): tham khảo việc hoàn toàn bộ hoặc từng phần, tách quyết định hoàn tiền khỏi các phần xử lý đơn khác.
4. [Stripe Support — Understanding refund statuses](https://support.stripe.com/questions/understanding-refund-statuses?locale=en-GB): đối chiếu trường hợp khoản hoàn còn ở trạng thái chờ để phân biệt yêu cầu đã gửi với kết quả thực hiện cuối cùng.
