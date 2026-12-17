# Đo kích thước và xác định kiện vượt giới hạn khai thác

> Kích thước dùng để xét nhận gửi phải thuộc đúng kiện đã đóng gói, đúng phiên bản bao bì và đúng dịch vụ hoặc chặng đang xét. Một kiện tính được khối lượng quy đổi chưa chắc đã đi được qua tuyến; trả phụ phí cũng không tự làm kiện vượt giới hạn trở thành kiện được phép nhận.

## Mục tiêu học tập

- Phân biệt số đo nguồn, số đo chuẩn hóa và kết luận đạt giới hạn của đúng phiên bản bao bì.
- Tính cạnh xét ngưỡng, chỉ số dài–vòng, thể tích và khối lượng quy đổi mà không nhầm với tải thực.
- Đối chiếu đồng thời các giới hạn của phương án dịch vụ và từng công đoạn, kể cả biên bằng ngưỡng.
- Lập kết quả nhận hoặc chờ xử lý theo từng kiện, giữ riêng bằng chứng nhận giữ, POD và COD.
- Thiết kế tiêu chí nghiệm thu cho đóng lại, bản tin trùng, số đo đến muộn và cấu hình thiết bị hết hiệu lực.

Bài học tập trung vào cách phân tích nghiệp vụ đo và xét kích thước trong mạng kho, chia chọn và giao nhận. Các giới hạn, mã tuyến, mốc thời gian và số tiền trong ví dụ đều là **quy tắc giả định để học**, không phải điều kiện hiện hành của một hãng vận chuyển. Khi áp dụng thực tế, phải lấy chính sách đã được phê duyệt của đúng dịch vụ, địa bàn, đối tác và thời điểm.

## 1. Bốn câu hỏi phải tách trước khi thiết kế quy trình

Người vận hành có thể cùng nhìn một bộ số dài–rộng–cao nhưng đang cần bốn kết luận khác nhau:

| Câu hỏi | Kết luận cần có | Điều không được suy ra |
|---|---|---|
| Kiện thực tế chiếm bao nhiêu không gian? | Số đo của bao ngoài sau đóng gói, có phạm vi và bằng chứng | Kích thước sản phẩm trong catalogue chính là kích thước kiện |
| Dịch vụ có chấp nhận kiện này không? | Đạt, cần xác minh, cần dịch vụ khác hoặc không nhận | Có mã vận đơn là đã đạt điều kiện |
| Tuyến và công đoạn có xử lý được không? | Có phương án thực hiện được xác nhận cho các chặng liên quan | Kho nguồn chứa được thì kho đích, băng chuyền và xe đều xử lý được |
| Cước được tính trên cơ sở nào? | Kết quả tính theo chính sách thương mại đã chốt | Trọng lượng tính cước cũng là tải trọng thực của kiện |

Hai câu cuối liên quan nhưng không thay thế nhau. Một kiện nhẹ nhưng dài có thể vượt giới hạn thiết bị. Một kiện gọn nhưng nặng lại có vấn đề khác. Một kiện nằm trong ngưỡng dịch vụ vẫn cần phương án thực hiện phù hợp với hình dạng, khả năng xếp chồng và điều kiện giao. Bài này phân tích kích thước; không coi việc đo là một phép kiểm đầy đủ về an toàn, đóng gói hay tính hợp lệ của hàng.

Quy trình cần tạo được một kết luận có thể giải thích: **đã đo cái gì, theo cách nào, đối chiếu với quy tắc nào và ai được quyết định tiếp**.

## 2. Định danh đúng đơn vị được đo

### 2.1. Đơn hàng, kiện, vận đơn và lần giao

- **Đơn hàng** thể hiện nhu cầu thương mại hoặc yêu cầu dịch vụ. Một đơn có thể có nhiều kiện với kích thước khác nhau.
- **Kiện hàng** là đơn vị vật lý được nhận, lưu giữ, vận chuyển hoặc giao theo phạm vi đã xác định. Số đo phải gắn với từng kiện.
- **Vận đơn** liên kết phạm vi vận chuyển và các kiện thuộc phạm vi đó. Không lấy tổng ba cạnh của cả vận đơn để thay bộ số đo của từng kiện.
- **Lần giao** là một lượt thực hiện công việc. Giao lại cùng kiện không tự tạo một kiện mới hay một bộ kích thước mới.

Một bản quét mã giúp tìm hồ sơ, không chứng minh số đo vừa được lấy đúng. Cần nối mã trên nhãn với vật đang đo, hồ sơ đóng gói và người xác nhận. Có thể tham khảo cách GS1 phân biệt, định danh đơn vị logistics khi thiết kế liên kết này; không bắt buộc mọi hệ thống nội bộ đều sử dụng cùng một loại mã. [GS1: đơn vị logistics và định danh](https://support.gs1.org/support/solutions/articles/43000734289-what-is-a-logistics-unit-and-how-is-it-identified-).

### 2.2. Kích thước nào thuộc phiên bản nào?

Cùng một kiện có thể có:

1. Kích thước **khai báo** khi tạo yêu cầu.
2. Kích thước **đo tại nhận gửi** sau đóng gói.
3. Kích thước **đo kiểm lại** tại kho.
4. Kích thước sau **đóng lại** được chấp thuận.

Không gộp các giá trị này thành một ô rồi ghi đè. Số đo mới có thể phản ánh một phép đo tốt hơn, bao bì đã đổi hoặc dữ liệu bị gắn nhầm. Cần xác minh nguyên nhân trước khi chọn căn cứ có hiệu lực.

Nếu chỉ thay nhãn cho cùng bao bì, danh tính vật lý không tự đổi. Nếu mở kiện để tách hàng thành hai kiện mới, mỗi đầu ra cần định danh, lượng hàng, kích thước và phân bổ nghĩa vụ tương ứng. Không tái sử dụng số đo của kiện nguồn như số đo thật của cả hai kiện con.

## 3. Chuẩn hóa cách đo mà không làm mất dữ liệu gốc

### 3.1. Đo bao ngoài ở trạng thái sẵn sàng bàn giao

Trong đặc tả nghiệp vụ, cần nêu rõ phép đo thuộc:

- Kiện đã hoàn tất đóng gói, gồm phần nhô ra có liên quan theo phương pháp được áp dụng.
- Cấu hình đặt kiện và hướng đo đã được quy định.
- Phạm vi bao ngoài của cả kiện, không chỉ phần thân hộp.
- Phiên bản bao bì đang có hiệu lực.
- Thiết bị và người thao tác có thể truy được tại thời điểm đo.

Không ước lượng theo hình chụp không có thước chuẩn rồi coi là số đo đã xác nhận. Không ép mềm, tháo chân đế hoặc bỏ phần bảo vệ chỉ để giảm số trên biểu mẫu khi hàng sẽ được vận chuyển với các phần đó.

Với hình dạng không đều, một cách được nhà vận chuyển hướng dẫn là xét hộp chữ nhật tưởng tượng bao các điểm ngoài cùng. Khi thiết kế cho doanh nghiệp, phải dẫn đúng phương pháp của dịch vụ đang áp dụng, không tự suy một quy tắc cho mọi loại kiện. [UPS Việt Nam: đo kích thước và giới hạn kiện](https://www.ups.com/vn/en/support/shipping-support/shipping-dimensions-weight).

### 3.2. Dài, rộng, cao và hướng đặt kiện

Có hai lớp dữ liệu cần phân biệt:

| Lớp dữ liệu | Ví dụ | Mục đích |
|---|---|---|
| Các cạnh ngoài đã quan sát | 119,6 × 59,1 × 19,4 cm | Giữ số đo nguồn |
| Các cạnh được đặt tên theo quy tắc | L = 119,6; W = 59,1; H = 19,4 | Tính chỉ số xét nhận |
| Hướng đặt và ràng buộc thao tác | Mặt có nhãn “đặt đứng” phải hướng lên theo cấu hình giả định | Xét khả năng đặt lên xe, qua cửa và lưu kho |
| Giá trị đã chuẩn hóa/làm tròn | 120 × 60 × 20 cm | Áp chính sách đã phê duyệt |

Trong ví dụ của bài, quy tắc đặt tên là cạnh dài nhất làm L, hai cạnh còn lại sắp W ≥ H. Đây là cấu hình minh họa. Việc sắp cạnh thuận tiện cho so sánh **không cho phép xoay thực tế một kiện không được phép xoay**. Giới hạn cửa xe có thể phụ thuộc hướng đặt; nếu chưa có phương án được xác nhận thì không kết luận “xoay là vừa”.

Nên giữ cả số đo nguồn và giá trị dùng tính. Người tra soát cần biết kết quả 120 cm đến từ số đo 119,6 cm làm tròn lên, không phải một lần đo mới ra đúng 120 cm.

### 3.3. Đơn vị và quy tắc làm tròn

Một lỗi nhập “1200” có thể là 1200 mm hoặc 1200 cm. Bởi vậy, mỗi bộ số phải đi kèm đơn vị, không dựa vào trí nhớ người nhập.

- 10 mm = 1 cm.
- 100 cm = 1 m.
- 1 m³ = 1.000.000 cm³.
- 100 × 50 × 40 cm = 200.000 cm³ = 0,2 m³.

Cần quy định rõ nhận số thập phân bằng dấu nào, đơn vị được nhập, đơn vị lưu chuẩn, quy tắc làm tròn và thứ tự tính. Không làm tròn sớm nhiều lần rồi áp lại cùng quy tắc.

**Cấu hình giả định trong bài:** đo và giữ một chữ số thập phân bằng cm; khi xét giới hạn, làm tròn từng cạnh lên cm nguyên; sau đó mới tính các chỉ số dẫn xuất. Cấu hình này không được sao chép thành quy tắc chung của ngành. Các nhà cung cấp có thể hướng dẫn làm tròn khác nhau theo mục đích và sản phẩm; cần lưu nguồn quy tắc và phiên bản. [DHL Express: câu hỏi về kích thước, trọng lượng và đóng gói](https://uk.express.dhl.com/faqs/size-weight-and-packaging/).

### 3.4. Độ tin cậy và phép đo sát ngưỡng

Khi kết quả nằm gần ngưỡng, không sửa số cho “vừa đẹp”. Đặc tả cần trả lời:

- Khi nào bắt buộc đo kiểm lại?
- Dụng cụ có phù hợp với kích thước và hình dạng đang đo không?
- Điểm ngoài cùng nào phải được ghi nhận?
- Hai kết quả khác nhau được giải quyết bởi ai?
- Khi chưa giải quyết, kiện đang ở đâu và được phép đi đến công đoạn nào?

Có thể dùng trạng thái “chờ xác minh số đo” với người xử lý, thời hạn và biện pháp giữ công việc theo phạm vi. Không tự đặt một dung sai ±1 cm cho mọi thiết bị. Chỉ áp sai số hoặc vùng quyết định đã được quy trình đo phê duyệt; số gần ngưỡng không mặc nhiên được ưu tiên kết quả nhỏ hơn.

## 4. Tính chỉ số đúng nhưng không nhầm mục đích

### 4.1. Cạnh lớn nhất, chu vi quy ước và tổng dài–vòng

Với cấu hình L là cạnh dài nhất, bài dùng:

```text
G = L + 2 × W + 2 × H
V = L × W × H
```

G là chỉ số “dài cộng vòng” theo công thức đã nêu; không gọi G là tổng ba cạnh. V là thể tích hộp bao theo cách đo được chọn; nó không chứng minh thể tích vật liệu hoặc khoảng chứa thực bên trong.

Một dịch vụ có thể kiểm đồng thời L, W, H, G và khối lượng thực. **Đạt từng cạnh chưa chắc đạt G; đạt G chưa chắc đạt cạnh dài nhất.** Cũng không được chọn công thức có kết quả thấp hơn giữa các nhà cung cấp để cho một kiện qua cổng của nhà cung cấp khác.

### 4.2. Khối lượng quy đổi khác giới hạn khai thác

Nếu một chính sách thương mại giả định dùng hệ số 5.000 cm³/kg:

```text
Khối lượng quy đổi = V / 5.000
```

Chỉ dùng hệ số khi đã có căn cứ trong cấu hình dịch vụ. Một giá trị tính cước có đơn vị kg không làm kiện vật lý nặng thêm. Ngược lại, khối lượng thực lớn không biến mất vì khối lượng quy đổi nhỏ.

Ví dụ 80 × 40 × 30 cm có V = 96.000 cm³, khối lượng quy đổi 19,2 kg. Kiện có thể chỉ nặng thực 8 kg. Giới hạn tải của công đoạn phải xét khối lượng thực và các điều kiện liên quan; cách tính cước theo giá trị nào thuộc chính sách thương mại riêng. Bài không quy định mức cước.

### 4.3. Không cộng sai giữa nhiều kiện

Vận đơn có hai kiện không có nghĩa cạnh dài dùng xét nhận là L1 + L2. Phải:

1. Xét điều kiện ở cấp từng kiện.
2. Xét điều kiện tổng hoặc phương tiện nếu dịch vụ có quy định riêng.
3. Tổng hợp kết quả từng kiện về vận đơn mà không che phần không đạt.
4. Nếu ghép thành một pallet để bàn giao, đo và xét chính đơn vị ghép đó khi quy trình yêu cầu, đồng thời giữ quan hệ thành phần.

Tổng thể tích các hộp không chứng minh chúng xếp được vào một khoang. Cần cách bố trí, hướng đặt và phương án khai thác được xác nhận; không biến phép tính tổng dung tích thành phê duyệt chất xếp.

## 5. Mô hình giới hạn theo dịch vụ, tuyến và công đoạn

Một bảng ngưỡng dùng được cần có phạm vi:

| Trường cấu hình | Câu hỏi |
|---|---|
| Dịch vụ/sản phẩm | Đang xét dịch vụ kiện tiêu chuẩn hay một phương án hàng cồng kềnh riêng? |
| Tuyến và chiều đi | Nguồn–đích nào, có trung chuyển và đối tác nào? |
| Công đoạn | Nhận, chia chọn, lên chuyến, kho đích, giao cuối? |
| Đối tượng kiểm | Từng kiện, đơn vị gom hay tổng chuyến? |
| Đại lượng/đơn vị | Cạnh, G, thể tích, khối lượng thực? |
| Toán tử biên | ≤ hay <; số đúng ngưỡng được xử lý ra sao? |
| Hiệu lực | Từ khi nào, áp theo mốc quyết định nào? |
| Nguồn và thẩm quyền | Ai ban hành, ai xác nhận ngoại lệ? |

Phải kiểm cả những hạn chế mang tính công đoạn. “Kho nhận được” không đồng nghĩa mạng chia chọn tự động nhận được; “xe chặng trục chở được” không bảo đảm xe giao cuối tiếp cận được nơi giao. Cần một phương án đầu-cuối trước khi chấp thuận dịch vụ, hoặc nói rõ cổng nào còn chờ.

Không dùng quy tắc “lấy ngưỡng nhỏ nhất trên toàn mạng” nếu các tuyến có những nhánh thay thế hợp lệ và việc gộp ngưỡng làm sai phạm vi. Thay vào đó, xác định **phương án tuyến cụ thể** và kiểm đủ các hạn chế của phương án đó. Nếu một chặng chưa có thông tin, kết quả là chưa đủ căn cứ, không phải đạt.

Các trạng thái quyết định nên tách biệt:

| Kết quả | Ý nghĩa | Việc tiếp theo |
|---|---|---|
| Đạt điều kiện kích thước | Đúng căn cứ và nằm trong các ngưỡng liên quan | Tiếp tục các kiểm khác; chưa tự nhận giữ |
| Chờ xác minh | Thiếu hoặc mâu thuẫn số đo/cấu hình | Đo lại, kiểm phiên bản, giao chủ xử lý |
| Không đạt dịch vụ đang chọn | Có số đo hợp lệ nhưng vượt ngưỡng của dịch vụ đó | Xét phương án khác nếu có và được phép |
| Phương án đặc biệt chờ duyệt | Có khả năng thay dịch vụ/tuyến nhưng chưa đủ chấp thuận | Không tự xếp hàng vào tuyến cũ |
| Không nhận theo các phương án đã xét | Không có phương án đủ điều kiện trong phạm vi được giao | Trả kết quả và chỉ dẫn xử lý có căn cứ |

“Kiện lớn có phụ phí” chỉ là một điều kiện thương mại nếu chính sách nói như vậy. Không dùng phụ phí để bỏ qua giới hạn kỹ thuật hoặc quyền chấp thuận của đối tác.

## 6. Hồ sơ đo và luồng quyết định

Một bản ghi đo cần đủ để độc lập tái dựng kết luận:

- Mã kiện và mã nhãn đã đọc; phiên bản đóng gói.
- Địa điểm, người, thiết bị và phương pháp đo.
- Thời điểm phép đo xảy ra, thời điểm dữ liệu được nhận và thời điểm được chấp nhận làm căn cứ.
- Số đo gốc, đơn vị, trạng thái quan sát và bằng chứng kèm theo.
- Giá trị chuẩn hóa, quy tắc làm tròn và chỉ số dẫn xuất.
- Dịch vụ, phương án tuyến, bộ giới hạn và phiên bản được xét.
- Kết luận theo từng điều kiện, lý do không đạt và việc còn mở.
- Quyết định duyệt, phạm vi được phép làm tiếp và các hồ sơ đã nhận kết quả.

Ảnh có thước và định danh kiện là bằng chứng hỗ trợ theo quy trình; không mặc định một ảnh chứng minh cả ba cạnh hoặc đúng số đo. Dữ liệu thiết bị cũng phải gắn đúng vật đang đo.

```mermaid
flowchart TD
    A["Xác định kiện và phiên bản đóng gói"] --> B["Lấy số đo ngoài cùng và đơn vị"]
    B --> C["Kiểm chất lượng và căn cứ số đo"]
    C --> D{"Đủ căn cứ dùng để xét?"}
    D -->|Chưa| E["Giữ công việc và giao người xác minh"]
    E --> B
    D -->|Đủ| F["Chuẩn hóa theo quy tắc có hiệu lực"]
    F --> G["Tính chỉ số và kiểm phương án tuyến"]
    G --> H{"Đạt các giới hạn liên quan?"}
    H -->|Có| I["Ghi đạt kích thước, tiếp tục cổng nhận"]
    H -->|Không| J["Xét phương án dịch vụ khác được phép"]
    J --> K{"Đủ điều kiện và chấp thuận?"}
    K -->|Có| L["Lưu phương án mới, kiểm nhận từng kiện"]
    K -->|Chưa| M["Chờ duyệt hoặc không nhận theo phạm vi"]
    I --> N["Theo dõi bàn giao và thay đổi sau nhận"]
    L --> N
```

### 6.1. Đo trước và sau nhận giữ

Trước khi nhận, một kết luận không đạt có thể khiến dịch vụ chưa được chấp thuận; hàng vẫn do người gửi giữ nếu chưa có bàn giao thực tế. Sau khi đã nhận, phát hiện vượt ngưỡng không xóa việc đang giữ hàng. Cần giữ an toàn theo quy trình, ngừng công việc chưa được phép, mở ngoại lệ và thống nhất phương án với chủ thể có quyền.

Không tự sửa “đã nhận” thành “chưa nhận” để làm hồ sơ giống như chưa từng tiếp nhận. Bằng chứng bàn giao cũ vẫn tồn tại; trạng thái hiện tại phải chỉ ra người giữ và người xử lý.

### 6.2. Đóng lại và thay đổi sau lần đo

Khi bao bì thay đổi, phải kiểm những gì bị ảnh hưởng: kích thước mới, khối lượng thực, định danh hoặc quan hệ nguồn–đích, cước, dịch vụ, tuyến và nghĩa vụ với khách. Đóng lại không tự thay cam kết đã chốt nếu chưa có chấp thuận tương ứng.

Trong khi chưa hoàn tất xác nhận, giữ cả số đo cũ và mới cùng lý do. Chỉ đánh dấu số đo nào được dùng cho quyết định nào. Không để một phép đo đến muộn của phiên bản bao bì cũ kéo ngược căn cứ mới đã được xác minh.

### 6.3. Trùng, sai thứ tự và mất mạng

- Cùng mã sự kiện đo được gửi lại với cùng nội dung: lưu dấu lần truyền nếu cần nhưng không tạo thêm lần đo nghiệp vụ hoặc quyết định nhận.
- Cùng mã sự kiện nhưng nội dung khác: hồ sơ xung đột; không chọn bản nhỏ hơn hoặc bản tới sau theo mặc định.
- Phép đo xảy ra trước đóng lại nhưng tải lên sau: giữ vào lịch sử đúng phiên bản, không áp lên bao bì mới.
- Thiết bị không có bộ giới hạn mới: phân biệt số đo hợp lệ với quyết định dùng cấu hình cũ; không tự công nhận chữ “đạt” trên thiết bị.
- Mất mạng sau xác nhận bàn giao: gửi lại không tạo lần nhận thứ hai hoặc nghĩa vụ COD mới.

## 7. Ví dụ hoàn chỉnh: ba kiện, hai phương án dịch vụ và một kiện không nhận

### 7.1. Cấu hình cùng dữ kiện đã chốt

Doanh nghiệp học tập có hai sản phẩm:

| Điều kiện giả định | STD-v4 | BULK-v2 |
|---|---:|---:|
| Cạnh L tối đa | 120 cm | 160 cm |
| Cạnh W tối đa | 60 cm | 80 cm |
| Cạnh H tối đa | 60 cm | 80 cm |
| G tối đa | 240 cm | 340 cm |
| Khối lượng thực tối đa | 25 kg | 40 kg |
| Chấp thuận thêm | Tuyến tiêu chuẩn đủ điều kiện | Phương án xe/điểm giao và người duyệt xác nhận trước nhận |

Mọi dấu “tối đa” trong bảng là ≤. Dữ liệu nguồn giữ một chữ số thập phân theo cm; khi xét ngưỡng, mỗi cạnh được làm tròn lên cm nguyên. Trong bài, giá trị quy đổi tham khảo tính từ ba cạnh sau làm tròn với hệ số 5.000; nó không phải cổng thay thế các giới hạn.

Đơn DH-560 gồm ba phần hàng dự kiến trong vận đơn nháp VD-560:

| Kiện | Khai báo cm | Đo ngoài sau đóng gói cm | Khối lượng thực | COD phân bổ |
|---|---|---|---:|---:|
| K-A | 79 × 39 × 29 | 79,4 × 39,2 × 29,6 | 8 kg | 300.000 đồng |
| K-B | 118 × 58 × 18 | 119,6 × 59,1 × 19,4 | 12 kg | 400.000 đồng |
| K-C | 160 × 20 × 20 | 160,2 × 20,0 × 20,0 | 10 kg | 200.000 đồng |

Chủ hàng cho phép nhận và giao độc lập theo kiện. COD chỉ được thu cho phần hàng thực sự giao chấp nhận; phí vận chuyển tách riêng. BULK-v2 có phương án tuyến B-02 được xác nhận xử lý kích thước của K-B, gồm xe giao cuối và điểm nhận; không tự dùng tuyến tiêu chuẩn. Dịch vụ không cho bóp hoặc tháo bao bì để lấy số đo nhỏ hơn. Không phát sinh hàng nguy hiểm trong tình huống.

### 7.2. Tính toán và kết luận ban đầu

| Kiện | Cạnh xét ngưỡng cm | G cm | Thể tích cm³ | Quy đổi tham khảo kg | Kết luận kích thước |
|---|---|---:|---:|---:|---|
| K-A | 80 × 40 × 30 | 220 | 96.000 | 19,2 | Đạt STD-v4 |
| K-B | 120 × 60 × 20 | 280 | 144.000 | 28,8 | Không đạt G của STD-v4; có thể xét BULK-v2 |
| K-C | 161 × 20 × 20 | 241 | 64.400 | 12,88 | Vượt L của cả hai sản phẩm đã xét; không nhận theo hai phương án này |

K-B có cạnh dài đúng 120 cm và khối lượng thực 12 kg, nhưng vẫn vượt G = 240 cm của STD-v4. Không được kết luận đạt chỉ vì “không cạnh nào vượt”. Khối lượng quy đổi 28,8 kg không phải khối lượng thực vượt 25 kg; lỗi STD trong bảng là G. Việc xét cước riêng không đổi kết luận này.

K-C có G = 241 cm nhỏ hơn giới hạn BULK-v2 nhưng L = 161 cm vượt 160 cm. Không thể chỉ xét G rồi nhận. Chưa có phương án khác được thẩm định, nên trả kết quả không nhận theo phạm vi đã xét; không tự hứa doanh nghiệp khác sẽ nhận.

### 7.3. Nhật ký vận hành và bằng chứng

| Mốc | Sự việc | Kết luận hoặc việc còn mở |
|---|---|---|
| 08:00 | Nhận yêu cầu và ba số đo khai báo | Chưa có hàng thực nhận; số đo là dữ kiện đầu vào |
| 08:20 | Đo ba kiện đã đóng, lập DM-A1/DM-B1/DM-C1 | Có bộ số đo nguồn gắn từng kiện và ảnh theo quy trình |
| 08:30 | Áp STD-v4, phát hiện B vượt G, C vượt L/G | A qua cổng kích thước; B chờ phương án; C chưa được nhận |
| 08:40 | Đo kiểm lại B, xác nhận 119,6 × 59,1 × 19,4 | Giữ cả hai hồ sơ; dùng kết quả được xác nhận, không hạ số |
| 09:00 | Người có quyền duyệt B theo BULK-v2 và tuyến B-02; chủ hàng chấp thuận điều kiện | Có căn cứ đổi phương án cho riêng B |
| 09:15 | Bên nhận xác nhận nhận giữ A và B theo bảng kê BG-560; C vẫn tại người gửi | Phạm vi thực nhận hai kiện, không phải ba |
| 10:00 | Thiết bị gửi lại DM-B1 cùng nội dung | Không tạo thêm kiện, lần đo hay nghĩa vụ thu |
| 11:00 | Số đo khai báo cũ của B mới đồng bộ từ kênh nguồn | Lưu đúng nguồn khai báo, không thay căn cứ đã xác nhận |
| Ngày 2 | K-A giao lần LG-A1, có POD-A1 và thực thu 300.000 | A đã giao; B còn theo luồng riêng |
| Ngày 2 | K-B giao lần LG-B1, người nhận vắng; chưa giao, chưa thu | Giữ B, lưu kết quả thất bại và lập phương án giao lại được phép |
| Ngày 3 | K-B giao lần LG-B2, có POD-B2 và thực thu 400.000 | Hai kiện thực nhận đã giao; vẫn không có giao cho C |
| Theo kỳ nộp | Bảng kê xác nhận người thu nộp 690.000 trên thực thu 700.000 | Mở chênh lệch 10.000; không sửa số thu hoặc xóa POD |

Bản POD-B2 gửi lại do mất mạng không được tạo thêm khoản thu 400.000. Một bản quét “đang phân tuyến” xảy ra trước LG-B2 nhưng tới sau không được làm B quay về chưa giao. Tính hợp lệ phải dựa vào phạm vi, thời điểm sự việc và quan hệ bằng chứng đã xác minh.

### 7.4. Sản phẩm đầu ra sau tình huống

| Phạm vi | Kết quả hàng | Kết quả kích thước/dịch vụ | COD |
|---|---|---|---|
| K-A | Nhận giữ rồi giao thành công | STD-v4; DM-A1 là căn cứ | Thu 300.000 |
| K-B | Nhận giữ sau duyệt, giao thành công ở LG-B2 | BULK-v2/B-02; giữ lịch sử không đạt STD | Thu 400.000 |
| K-C | Không được nhận; còn ở chủ hàng | Không đạt các phương án đã xét | Chưa thu 200.000; không phải thiếu nộp |
| Vận đơn thực hiện | Phạm vi A/B đã giao; C được loại khỏi phạm vi nhận theo quyết định có dấu vết | Hai cấu hình theo phạm vi từng kiện, không gộp thành “toàn đơn đạt STD” | Thực thu 700.000; nộp 690.000; chênh 10.000 |
| Đơn DH-560 | Phần A/B đã thực hiện; phần C còn phải xử lý thương mại riêng | Không sửa lịch sử dự kiến ba kiện | Không coi toàn bộ 900.000 đã được thu |

Quy tắc nghiệm thu rút ra:

1. Khi B có số đo xác nhận 120 × 60 × 20 sau chuẩn hóa, hệ thống phải nêu đúng lý do không đạt STD là G = 280 > 240, không ghi “nặng quá 25 kg”.
2. Chưa có phê duyệt tuyến B-02 và chấp thuận điều kiện thì B chưa được tự nhận theo BULK-v2.
3. Bảng kê thực nhận A/B không được xác nhận C chỉ vì cùng vận đơn nháp.
4. Gửi lại DM-B1 không làm tăng số kiện, số lần đo nghiệp vụ hoặc tổng COD.
5. Giá trị khai báo muộn không được ghi đè số đo đã được xác minh.
6. C vượt L của BULK-v2 dù G nằm trong ngưỡng; hệ thống phải báo từng điều kiện.
7. Một kiện có POD chỉ đóng kết quả giao của đúng phạm vi đó.
8. Đối soát 700.000 thực thu với 690.000 thực nộp tạo chênh 10.000; không cộng 200.000 chưa thu của C.

### 7.5. Vì sao chọn cách thiết kế này?

- **Giữ riêng khai báo và đo:** tránh một bản sửa ở kênh tạo đơn che mất bằng chứng tại nhận gửi.
- **Xét từng điều kiện đồng thời:** không bỏ lọt kiện có cạnh hoặc G không đạt; giải thích được lý do cụ thể.
- **Đổi phương án theo từng kiện:** phần A không phải chờ phê duyệt của B nếu hợp đồng cho tách, nhưng cũng không được lấy kết quả của A làm kết quả của B.
- **Tách quyết định kích thước với nhận giữ và tiền:** một lần đo không phải chứng từ bàn giao; phê duyệt dịch vụ không phải POD; COD dự kiến không phải thực thu.
- **Lưu phiên bản và dấu vết:** tái dựng được vì sao B đi tuyến khác, vì sao C chưa vào mạng và người nào phải xử lý chênh lệch.

Nhánh biên độc lập: nếu B được đóng lại trước nhận thành kích thước mới, phải tạo căn cứ đo mới gắn phiên bản bao bì mới rồi xét lại. Không kết luận dùng STD chỉ từ lời báo “đã làm gọn”. Nếu đóng lại sau khi đã nhận, bằng chứng nhận giữ cũ vẫn được giữ; thay đổi cước hoặc dịch vụ chỉ áp khi có căn cứ và chấp thuận phù hợp. Nhánh này không được cộng thêm kiện hay COD vào tổng của diễn biến chính.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Dùng kích thước sản phẩm chưa đóng gói | Khai thác nhận một vật lớn hơn dự kiến | Gắn phép đo với bao ngoài và phiên bản sẵn sàng bàn giao |
| Không lưu đơn vị | 1200 mm bị xét như 1200 cm hoặc ngược lại | Bắt buộc đơn vị nguồn, chuẩn hóa có dấu vết |
| Chỉ kiểm cạnh dài hoặc chỉ kiểm G | Bỏ lọt điều kiện giới hạn còn lại | Lưu kết quả từng điều kiện và quyết định hợp nhất |
| Lấy kg quy đổi làm tải thực | Chọn sai phương tiện hoặc sai lý do từ chối | Tách khối lượng thực, quy đổi và tính cước |
| Chọn số đo nhỏ nhất trong các lần đo | Cho kiện không phù hợp đi tiếp, khó giải quyết tranh chấp | Xác minh phương pháp, phiên bản bao bì và căn cứ có hiệu lực |
| Cứ trả phụ phí là được nhận | Kiện bị kẹt ở công đoạn sau | Cần dịch vụ/tuyến có khả năng và phê duyệt, không chỉ có giá |
| Bản quét/đo mới nhất tới máy chủ được quyền ghi đè | Dữ liệu cũ đến muộn làm sai quyết định đang áp dụng | Giữ thời điểm xảy ra, tiếp nhận, phiên bản và quyết định xác minh |
| Một kiện đạt thì cả vận đơn đạt | Nhận cả phần chưa thẩm định hoặc vượt ngưỡng | Xét và nghiệm thu từng kiện, tổng hợp đúng phạm vi |

## Bài thực hành

Bốn bài dưới đây độc lập với ví dụ DH-560 và với nhau. Dùng cấu hình STD-v4 và BULK-v2 của bài, cùng quy tắc làm tròn cạnh lên cm nguyên. Không tự bổ sung dung sai. Dữ kiện thiếu phải được ghi là thiếu, không biến thành đạt.

### Bài 1 — Kiểm cả cạnh và G

Kiện K-71 đo 119,1 × 39,1 × 19,1 cm, khối lượng thực 10 kg. Dịch vụ chọn STD-v4. Yêu cầu:

- Lập bộ cạnh dùng xét, G và V.
- Kết luận từng điều kiện kích thước của STD-v4.
- Chỉ rõ kết quả này đã đủ để xác nhận nhận giữ hay chưa.

### Bài 2 — Hai số đo không cùng căn cứ

K-82 có khai báo 110 × 40 × 20 cm. Nhân viên đo tại nguồn lúc 09:00 được 121,2 × 40,0 × 20,0 cm; sau khi chốt hồ sơ, bản khai báo được tải lại lúc 10:00. Khách nói “số cũ vẫn đi được” nhưng không có đóng lại. Yêu cầu:

- Chọn dữ kiện nào là khai báo, dữ kiện nào là số đo cần xác minh.
- Tính kết quả nếu số đo nguồn được xác nhận đúng.
- Lập đầu việc tiếp theo và hai tiêu chí nghiệm thu chống ghi đè.

### Bài 3 — Đổi cấu trúc, giao một phần và đối chiếu COD

Một đơn có K-X, K-Y, mỗi kiện COD 250.000 đồng. X đạt và đã được nhận. Y vượt phương án hiện có nên còn ở người gửi; sau đó người gửi đề nghị tách Y thành Y1/Y2, dự kiến mỗi kiện con COD 125.000 nhưng chưa có hồ sơ đo và chấp thuận. X giao có POD, nhân viên gửi lại cùng kết quả hai lần; thực thu X 250.000, bảng kê nộp 240.000.

Hãy lập bảng đầu ra cho trạng thái hàng, kích thước, quan hệ định danh và tiền; ghi ba việc phải làm trước khi nhận Y1/Y2.

### Bài 4 — Đóng lại sau nhận và số đo cũ đến muộn

K-Z chứa hàng gia dụng thông thường, COD dự kiến 300.000 đồng, khối lượng thực sau mỗi lần đóng đều là 11 kg. Không đổi nội dung và không tách/gộp kiện. Các mốc trong cùng ngày:

| Mốc | Dữ kiện đã được xác minh |
|---|---|
| 08:40 | Phiên bản bao bì V1 đo 119,6 × 39,5 × 19,5 cm, hồ sơ DM-Z1; đã đủ điều kiện STD-v4 và các cổng nhận khác |
| 09:00 | Kho N xác nhận nhận giữ K-Z, bằng chứng BG-Z1 |
| 10:00 | Bao ngoài cần thay theo quy trình; người có quyền cho đóng lại, giữ mã kiện K-Z và ghi phiên bản V2 |
| 10:15 | V2 đo 120,2 × 40,0 × 20,0 cm, hồ sơ DM-Z2 đã xác nhận; chưa có phương án tuyến BULK được duyệt |
| 11:00 | DM-Z1 của V1 được tải lên lại vì thiết bị mất mạng; nội dung không đổi |
| 12:00 | Quản lý khai thác phê duyệt BULK-v2, tuyến Z-02 đủ khả năng đầu-cuối; chủ hàng chấp thuận điều kiện mới cho K-Z |

Theo quy tắc giả định, kiện chưa được phép xuất ở phương án mới trước khi có đủ phê duyệt và chấp thuận; mọi mốc trên chưa có lần giao cuối, POD hoặc thu COD. Kho N vẫn giữ kiện, không phát sinh bàn giao khác.

Yêu cầu đầu ra:

- Tính cạnh, G, V của V1/V2 và chỉ rõ điều kiện STD-v4 nào đổi kết quả.
- Lập bảng tại 11:05 và 12:05 gồm căn cứ kích thước, phương án được phép, nhận giữ, công việc kế tiếp và COD.
- Nêu cách xử lý DM-Z1 gửi lại; viết ba tiêu chí nghiệm thu để không khôi phục nhầm kết luận V1, không tạo nhận giữ lần hai và không thu COD giả.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Đạt biên không đồng nghĩa đã nhận:** Cạnh xét là 120 × 40 × 20 cm, G = 120 + 2 × 40 + 2 × 20 = 240 cm, V = 96.000 cm³. L = 120 bằng giới hạn, W = 40 ≤ 60, H = 20 ≤ 60 và G = 240 bằng giới hạn STD; 10 kg thực cũng dưới ngưỡng 25 kg. Vì toán tử đã chốt là ≤, kiện đạt các điều kiện này, không cần tự đặt dung sai. Khối lượng quy đổi tham khảo là 19,2 kg, không phải tải thực. Đạt số đo chưa đủ để ghi nhận giữ vì chưa có bằng chứng bàn giao và chưa có kết quả các cổng còn lại.

2. **Bài 2 — Chọn đúng lớp dữ liệu:** 110 × 40 × 20 là khai báo; 121,2 × 40 × 20 là quan sát đo nguồn cần kiểm căn cứ. Khi phép đo nguồn được xác nhận, cạnh xét là 122 × 40 × 20, G = 242 cm, V = 97.600 cm³. Kiện không đạt L và G của STD, dù W/H nằm trong ngưỡng. Có thể chuyển hồ sơ xét BULK nhưng chưa kết luận nhận: đề không có khối lượng thực, năng lực tuyến và chấp thuận. Giao người kiểm phương pháp/phiên bản bao bì và duyệt phương án, giữ nguồn khai báo riêng. Hai tiêu chí: tải lại khai báo cũ không thay DM đã được chấp nhận; khi DM bị tranh chấp, hồ sơ có người xử lý và bước giữ công việc, không tự lấy giá trị nhỏ hơn. Không có đóng lại nên giờ tải dữ liệu không tạo ra phiên bản vật lý mới.

3. **Bài 3 — Bảo toàn phần hàng và tiền:** Bảng kết quả tối thiểu:

   | Phạm vi | Hàng/kích thước và định danh | COD |
   |---|---|---|
   | K-X | Đã nhận rồi giao theo POD; kết quả gửi lại không tạo thêm kiện/lần giao | Một khoản thu 250.000; nộp 240.000; chênh nộp 10.000 |
   | K-Y | Chưa được nhận, vẫn ở người gửi; giữ hồ sơ nguồn | 250.000 chưa thu, không phải thiếu nộp |
   | Y1/Y2 | Mới đề nghị tách; chưa có xác nhận hai đầu ra đủ điều kiện | 125.000/kiện chỉ là phân bổ đề nghị, chưa phát sinh thu |

   Ba việc trước nhận đầu ra: (a) xác nhận quan hệ Y → Y1/Y2 và lượng của từng dòng, không giữ đồng thời nghĩa vụ giao trùng ở nguồn; (b) kiểm bao bì, đo từng đầu ra thực đã đóng với căn cứ riêng; (c) xét dịch vụ/tuyến, các cổng nhận và chấp thuận phân bổ COD, sau đó mới bàn giao thực tế. Không xóa dấu vết Y hoặc cộng số tiền của Y với hai kiện con vì chúng đại diện cùng phần hàng.

4. **Bài 4 — Hiệu lực số đo khác giờ nhận bản tin:** Kết quả tính:

   | Bao bì | Cạnh xét cm | G cm | V cm³ | Kết luận kích thước |
   |---|---|---:|---:|---|
   | V1 | 120 × 40 × 20 | 240 | 96.000 | Đạt STD tại quyết định ban đầu |
   | V2 | 121 × 40 × 20 | 241 | 96.800 | Không đạt L/G của STD; nằm trong các ngưỡng kích thước BULK |

   W/H và khối lượng thực vẫn đạt; nguyên nhân đổi phương án là L/G, không phải COD hoặc việc hệ thống nhận DM muộn. Kết quả tại từng mốc:

   | Mốc chốt | Căn cứ và phương án | Nhận giữ/công việc tiếp | COD |
   |---|---|---|---|
   | 11:05 | DM-Z2/V2; chưa được xuất theo STD; BULK còn chờ duyệt | Kho N giữ theo BG-Z1; giữ công việc xuất chưa được phép, giao quản lý xử lý phương án | Dự kiến 300.000; thực thu 0; không có chênh nộp |
   | 12:05 | DM-Z2/V2 cùng phê duyệt BULK-v2/Z-02 và chấp thuận của chủ hàng | Kho N vẫn giữ; có thể tiếp tục bước xuất theo phương án mới sau kiểm các điều kiện áp dụng, nhưng chưa ghi đã bàn giao chuyến hoặc đã giao khách | Thực thu vẫn 0 vì chưa có thu tiền |

   DM-Z1 gửi lại gắn V1 và hồ sơ cũ, không phải phép đo mới cho V2. Ba tiêu chí nghiệm thu: gửi lại DM-Z1 không đổi căn cứ DM-Z2 hay làm V2 “đạt STD”; phê duyệt BULK không tạo BG lần hai hoặc xóa nhận giữ tại 09:00; đến 12:05 không tạo POD/khoản thu COD chỉ từ phê duyệt đổi dịch vụ. Các kiểm này giữ nguyên sự việc vật lý nhưng cập nhật đúng phạm vi quyết định được phép.

</details>

## 8. Câu hỏi cần chốt với bộ phận khai thác

Trước khi triển khai biểu mẫu và quy tắc tự động, người phân tích cần đưa về quyết định rõ các câu sau:

- Mục đích phép đo hiện tại là nhận gửi, kiểm thiết bị hay tính cước?
- “Chiều dài” được chọn theo cạnh lớn nhất hay hướng thực đặt; khi nào phải giữ hai lớp?
- Chỉ số G, thể tích hoặc tổ hợp giới hạn nào áp cho đúng phương án?
- Ngưỡng đã gồm bao bì, pallet, phần nhô và đơn vị gom theo cách nào?
- Quy tắc làm tròn và biên bằng ngưỡng là gì?
- Khi kết quả đo mâu thuẫn hoặc sát ngưỡng, ai xác minh và được phép giữ công việc nào?
- Có phương án thay thế được kiểm đầu-cuối hay chỉ có đề xuất chưa duyệt?
- Đổi bao bì, đổi tuyến hoặc đối tác sẽ làm mất hiệu lực quyết định nào?
- Bằng chứng đã nhận giữ và nghĩa vụ COD còn mở được bảo toàn ra sao?

Các câu trả lời phải đi vào cấu hình có phạm vi, hiệu lực và người chịu trách nhiệm, không nằm trong lời truyền miệng “thường vẫn nhận”. Nếu chưa chốt, ghi nhận đầu việc và giới hạn tự động hóa thay vì đặt một mặc định có thể làm hàng đi sai tuyến.

## Câu hỏi tự kiểm tra

1. Vì sao số đo sản phẩm trong catalogue không đủ làm căn cứ nhận kiện đã đóng gói?
2. Kiện đạt L, W và H nhưng không đạt G có được ghi “đạt kích thước” không? Vì sao?
3. Khối lượng quy đổi có đơn vị kg có thể thay khối lượng thực để xét tải công đoạn không?
4. Có ảnh số đo và mã vận đơn có đủ chứng minh hãng đã nhận giữ hàng không?
5. Phép đo V1 xảy ra trước đóng lại nhưng tới máy chủ sau V2 phải được xử lý thế nào?
6. Vì sao tổng thể tích hai kiện vừa khoang xe chưa đủ chứng minh có phương án xếp được?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Catalogue mô tả sản phẩm, còn mạng xử lý bao ngoài thực tế gồm vật bảo vệ và phần nhô theo phương pháp áp dụng. Phải đo đúng phiên bản đã sẵn sàng bàn giao để không xét một vật nhỏ hơn vật được nhận.
2. Không. Các giới hạn áp đồng thời; đạt ba cạnh không bỏ điều kiện G. Kết quả cần nêu rõ cạnh đạt nhưng G không đạt, rồi xét phương án khác hoặc chờ xử lý đúng thẩm quyền.
3. Không. Quy đổi phản ánh không gian theo công thức thương mại; tải vật lý dựa trên khối lượng thực và điều kiện công đoạn. Tách hai giá trị để không gán sai nguyên nhân vượt tải hoặc tự giảm tải thực.
4. Không. Chúng hỗ trợ nhận diện và phép đo, không thay xác nhận bàn giao có phạm vi và bên chấp nhận. Một kiện đạt điều kiện vẫn có thể đang ở người gửi.
5. Lưu vào lịch sử V1 với thời điểm sự việc và tiếp nhận; chống trùng theo định danh phù hợp. Không ghi đè V2 chỉ do nhận sau vì phép đo cũ không đại diện bao bì mới.
6. Thể tích là chỉ số tổng, không mô tả hướng đặt, hình dạng, cửa xe hoặc ràng buộc bảo quản. Cần phương án bố trí và kiểm khả năng công đoạn được xác nhận, không lấy phép cộng dung tích làm phê duyệt.

</details>

## Checklist nghiệm thu

- [ ] Mọi phép đo gắn mã kiện, phiên bản bao bì, địa điểm, người/thiết bị và thời điểm có thể truy lại.
- [ ] Lưu riêng số đo nguồn và giá trị chuẩn hóa, ghi rõ đơn vị cùng thứ tự làm tròn.
- [ ] Công thức G/V, hệ số quy đổi và cách đặt tên cạnh có nguồn, phạm vi, phiên bản; không tự thêm dung sai.
- [ ] Kết quả từng giới hạn L/W/H/G/khối lượng thực và toán tử biên được thể hiện, không chỉ có một nhãn đạt.
- [ ] Khả năng tuyến và công đoạn đã được kiểm; dữ kiện còn thiếu tạo công việc có người xử lý, không tự nhận đạt.
- [ ] Xét theo từng kiện và tổng hợp đúng tập thực nhận; một kiện đạt không kéo phần chưa nhận vào mạng.
- [ ] Đóng lại tạo căn cứ đo mới đúng bao bì và rà soát quyết định dịch vụ; không xóa bằng chứng nhận giữ đã có.
- [ ] Gửi lại/sai thứ tự/xung đột số đo không tạo kiện, lần nhận hoặc kết quả mới trái bằng chứng.
- [ ] Đổi dịch vụ có đủ thẩm quyền và chấp thuận; phê duyệt chưa được dùng thay kết quả xuất/giao thực tế.
- [ ] COD dự kiến, thực thu, thực nộp và chênh lệch được tách; POD trùng không tạo khoản thu thứ hai.

## 9. Ghi nhớ

Kích thước không chỉ là ba ô số. Đó là một chuỗi căn cứ từ đúng vật thể, phương pháp, đơn vị và phiên bản đóng gói đến bộ giới hạn của phương án thực hiện. Giữ được chuỗi này giúp từ chối đúng phần không đạt, thay dịch vụ có kiểm soát và giải thích được trách nhiệm khi hàng đã vào mạng.

Hãy tách ba kết luận: **số đo được xác nhận**, **được chấp thuận theo phương án nào**, và **đã bàn giao thực tế hay chưa**. Khi phát sinh dữ liệu muộn, trùng hoặc thay đổi bao bì, sửa đúng lớp có căn cứ; không dùng việc chỉnh kích thước để viết lại hành trình hoặc làm biến mất khoản tiền đã thu.

## Tài liệu tham khảo

- [UPS Việt Nam — Shipping Dimensions and Weight](https://www.ups.com/vn/en/support/shipping-support/shipping-dimensions-weight): đối chiếu cách đo bao ngoài, cạnh dài nhất và chỉ số dài cộng vòng trong một chính sách nhà vận chuyển cụ thể. Các ngưỡng STD/BULK trong bài không trích từ trang này.
- [DHL Express — Size, Weight and Packaging FAQs](https://uk.express.dhl.com/faqs/size-weight-and-packaging/): tham khảo sự phụ thuộc giới hạn vào sản phẩm và việc xác nhận kích thước; không chuyển điều kiện của một kênh dịch vụ thành quy tắc toàn ngành.
- [GS1 — What is a Logistics unit and how is it identified?](https://support.gs1.org/support/solutions/articles/43000734289-what-is-a-logistics-unit-and-how-is-it-identified-): tra cứu đơn vị logistics và định danh để nối dữ liệu đo với đúng đối tượng vật lý.
