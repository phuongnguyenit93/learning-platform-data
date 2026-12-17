# Xác nhận đúng mã hàng, lô, số sê ri và số lượng khi lấy

> **Trọng tâm bài học:** Thiết kế điểm xác nhận lấy hàng để đối chiếu đúng mã hàng, lô, số sê ri và lượng thực lấy trong cùng ngữ cảnh chủ hàng, công việc và vật chứa đích. **Nguyên tắc cốt lõi:** Chỉ tăng lượng được chấp nhận khi đủ điều kiện nghiệp vụ và bằng chứng; số lượt quét hoặc trạng thái lấy đủ không thay thế được bằng chứng bàn giao, giao hàng hay thu hộ.

## Mục tiêu học tập

- Phân biệt mã sản phẩm, lô, sê ri, cấp bao gói và các đối tượng đơn hàng, công việc lấy, khay, kiện, vận đơn, lần giao trong chuỗi truy vết.
- Tính lượng chấp nhận ròng theo đơn vị tính, quy đổi bao gói và phần nhu cầu còn mở mà không cộng lượt quét trùng.
- Thiết kế bảng quyết định nhận hoặc từ chối khi sai định danh, thiếu hàng, sai vật chứa hoặc vượt quyền lấy.
- Xác định bằng chứng và trách nhiệm xử lý khi mất kết nối, gửi lại sự kiện, cập nhật sai thứ tự hoặc điều chỉnh xác nhận đã bàn giao.
- Viết tiêu chí nghiệm thu kiểm được lượng, trạng thái và nhật ký, đồng thời giữ riêng kết luận lấy đủ, giao đủ và đối soát COD đủ.

Trong kho, thao tác lấy hàng chỉ hoàn tất về mặt nghiệp vụ khi có đủ căn cứ rằng hàng thực tế đã rời đúng vị trí nguồn, thuộc đúng chủ hàng, đáp ứng yêu cầu của dòng lấy hàng và đã được đưa vào đúng nơi tập kết. Tiếng báo của máy quét chỉ xác nhận thiết bị đọc được một mã. Nó chưa chứng minh người lấy đã chọn đúng biến thể, đúng lô, đủ số lượng hoặc đặt hàng vào đúng khay của đơn.

Bài học tập trung vào cách phân tích các điểm xác nhận trong nghiệp vụ lấy hàng theo đơn. Đầu ra cần làm rõ là những gì được phép chấp nhận, những gì phải dừng, bằng chứng phải lưu và trách nhiệm xử lý chênh lệch. Các mã đơn, chính sách và số liệu trong ví dụ dưới đây là dữ liệu giả định cho việc học; không phải quy tắc bắt buộc của mọi doanh nghiệp logistics.

## 1. Xác định đúng đối tượng đang được xác nhận

### 1.1. Đơn hàng, công việc lấy và hàng vật lý

Một đơn hàng có thể phát sinh nhiều công việc lấy, thực hiện tại nhiều vị trí và vào nhiều thời điểm. Một công việc lấy lại có thể có nhiều dòng phân bổ theo mã hàng, lô hoặc số sê ri. Vì vậy, xác nhận một dòng lấy đủ không tự động đồng nghĩa toàn bộ đơn đã sẵn sàng xuất kho.

| Đối tượng | Câu hỏi nghiệp vụ mà đối tượng trả lời | Không được suy ra chỉ từ đối tượng này |
|---|---|---|
| Đơn hàng | Khách đặt loại hàng nào, bao nhiêu, điều kiện đáp ứng là gì? | Hàng đã thực sự được lấy hoặc giao |
| Công việc lấy hàng | Ai được phép lấy phần nào, từ đâu, theo phân bổ nào? | Phần hàng đó đã nằm trong tay người lấy |
| Dòng xác nhận lấy | Hàng nào, lô nào, sê ri nào và lượng nào đã được chấp nhận cho công việc? | Hàng đã đóng kiện hoặc đã bàn giao cho vận chuyển |
| Khay, xe hoặc thùng tập kết | Hàng đã lấy được đặt ở vật chứa nào, do ai đang giữ? | Đây chính là kiện sẽ giao cho khách |
| Kiện hàng | Một đơn vị hàng đã đóng gói để bàn giao, có danh sách hàng bên trong | Mỗi kiện luôn ứng với đúng một đơn hàng hoặc một vận đơn |
| Vận đơn | Đối tượng quản lý dịch vụ vận chuyển theo mô hình của đơn vị cung cấp | Mỗi vận đơn chỉ có một kiện hoặc một lần giao |
| Lần giao | Một lần thực hiện giao nhận cụ thể, có kết quả và bằng chứng riêng | Giao thất bại làm mất lịch sử lần giao trước |

Quan hệ cụ thể giữa đơn hàng, kiện và vận đơn phải được doanh nghiệp xác nhận. Trong phạm vi bài này, chỉ cần luôn giữ liên kết từ dòng đặt hàng đến lượng đã lấy, hàng trong vật chứa, kiện sau đóng gói và bằng chứng bàn giao. Không dùng một trạng thái chung như “xong” cho tất cả các đối tượng.

### 1.2. Bốn lớp đối chiếu và các điều kiện đi kèm

Tên bài nêu mã hàng, lô, số sê ri và số lượng. Bốn lớp này không thay thế nhau:

- **Mã hàng:** phân biệt loại hàng và biến thể có ý nghĩa với việc thực hiện đơn, chẳng hạn sổ A5 màu xanh với sổ A5 màu đen.
- **Lô:** xác định nhóm hàng theo cách quản lý lô của chủ hàng, thường liên quan đến truy xuất, hạn dùng hoặc điều kiện xuất.
- **Số sê ri:** nhận diện một đơn vị hàng cụ thể trong phạm vi định danh đã thống nhất.
- **Số lượng:** lượng thực tế được xác nhận theo đơn vị tính rõ ràng và quy tắc quy đổi đã được duyệt.

Còn phải đối chiếu chủ sở hữu hàng, vị trí nguồn, tình trạng tồn, công việc đang có hiệu lực và vật chứa đích. Đúng cả bốn lớp nhưng lấy từ hàng của chủ khác vẫn là sai nghiệp vụ. Đúng mã hàng và đủ lượng nhưng đưa vào khay của đơn khác cũng chưa đạt yêu cầu.

Không ép mọi sản phẩm có đủ cả lô lẫn sê ri. Hồ sơ quản lý từng nhóm hàng phải chỉ rõ thuộc tính nào bắt buộc, thuộc tính nào không áp dụng và thuộc tính nào chỉ phải ghi nhận tại một công đoạn khác.

## 2. Hiểu đúng ý nghĩa của mã quét

### 2.1. Mã hàng nội bộ, GTIN và cấp bao gói

Mã SKU nội bộ của kho hoặc chủ hàng không mặc nhiên đồng nhất với mã in trên nhãn. Một nhãn có thể chứa mã sản phẩm của nhà cung cấp, GTIN, mã đơn vị logistics, mã lô hoặc mã riêng của vật chứa. BA cần yêu cầu bảng ánh xạ có phạm vi áp dụng, thay vì mặc định mọi chuỗi quét đều là mã hàng.

GS1 dùng Application Identifier, gọi tắt là AI, để thể hiện ý nghĩa của trường dữ liệu: AI `01` cho GTIN, AI `10` cho số lô và AI `21` cho số sê ri. Việc biết loại trường giúp tránh đọc số lô như mã sản phẩm. Tra cứu chính thức tại [GS1 Application Identifiers](https://ref.gs1.org/ai/).

Ví dụ trong nghiệp vụ kho, nhãn của một thùng có thể đại diện cho một cấp bao gói khác nhãn của một chiếc bên trong. Muốn quy đổi “một thùng” thành “sáu chiếc”, phải có quan hệ bao gói được duyệt cho đúng mã hàng, chủ hàng và thời điểm áp dụng. Không lấy con số sáu từ kinh nghiệm của người vận hành rồi dùng cho mọi biến thể.

Các quy tắc định danh cần làm rõ:

1. Giữ mã như một chuỗi, bảo toàn số `0` ở đầu. Sê ri `0007` không được tự đổi thành `7` nếu hồ sơ sản phẩm chưa cho phép.
2. Phân biệt dữ liệu quét nguyên gốc với giá trị đã được diễn giải. Khi có tranh chấp phải biết nhãn thực tế chứa gì và hệ thống đã hiểu thành gì.
3. Không tự bỏ ký tự, thay chữ hoa thành chữ thường hoặc gộp khoảng trắng nếu chưa có quy tắc chuẩn hóa theo loại mã.
4. Một mã lô ngắn như `L01` không đủ để xác định hàng nếu thiếu mã sản phẩm và chủ hàng trong mô hình kho nhiều chủ.
5. Với hàng dùng GTIN và sê ri, định danh một đơn vị thường cần tổ hợp GTIN và sê ri. Với hệ thống nội bộ, phải chỉ rõ phạm vi duy nhất tương ứng; không giả định chuỗi sê ri đứng riêng là duy nhất trên toàn kho.
6. Quét mã vị trí, mã khay hay mã vận đơn phải được xử lý theo đúng ngữ cảnh màn hình, không được cộng vào lượng hàng lấy.

### 2.2. Đọc được mã khác với xác nhận hợp lệ

Một bước xác nhận có ít nhất ba kết quả khác nhau:

| Kết quả | Ý nghĩa | Tác động hợp lý |
|---|---|---|
| Đọc thành công | Thiết bị giải mã được nhãn | Chưa tăng lượng lấy |
| Nhận diện thành công | Xác định được sản phẩm, lô, sê ri hoặc vật chứa tương ứng | Tiếp tục kiểm tra với công việc và tồn |
| Chấp nhận nghiệp vụ | Tất cả điều kiện bắt buộc đã đạt, lượng được nhận vào công việc | Cập nhật lượng lấy và trách nhiệm giữ hàng theo quy trình |

Nếu thiết bị chỉ báo một tiếng bíp giống nhau cho cả ba kết quả, người vận hành có thể hiểu nhầm rằng hàng sai đã được nhận. Yêu cầu nghiệp vụ nên mô tả phản hồi dễ phân biệt: đọc được nhưng sai lô, đọc được nhưng vượt lượng, đã nhận trước đó hoặc đã nhận mới. Đây là yêu cầu về giảm nhầm lẫn trong kho, không phải yêu cầu lựa chọn công nghệ máy quét.

## 3. Bốn loại số lượng phải theo dõi riêng

### 3.1. Dự kiến, quan sát, chấp nhận và phần còn mở

Một dòng công việc cần phân biệt:

- **Lượng cần lấy:** phần nhu cầu đang giao cho công việc, sau các thay đổi phân bổ đã được duyệt.
- **Lượng quan sát:** phần người lấy đếm hoặc quét thấy tại hiện trường. Có thể chứa hàng sai, sê ri trùng hoặc hàng chưa đủ điều kiện.
- **Lượng chấp nhận:** phần hợp lệ đã được xác nhận cho dòng công việc, sau khi loại các trường hợp không đạt.
- **Lượng còn phải xử lý:** phần nhu cầu chưa được đáp ứng, có thể chờ lấy bổ sung, chờ quyết định giao thiếu hoặc bị hủy có thẩm quyền.

Ví dụ cần hai đèn có sê ri `S001`, `S002`. Nhật ký có bốn lần quét: `S001`, `S001`, `S003`, `S002`. Nếu `S003` không thuộc phân bổ được phép thì lượng quan sát có bốn lượt đọc nhưng lượng chấp nhận chỉ là hai chiếc có định danh khác nhau. Không dùng tổng lượt quét làm lượng hoàn thành.

Trong mô hình không cho phép lấy vượt, có thể diễn đạt ràng buộc như sau:

```text
Lượng chấp nhận ròng của dòng công việc
  = lượng xác nhận hợp lệ - lượng đảo xác nhận được phê duyệt.

0 <= lượng chấp nhận ròng <= lượng được phép của phiên bản công việc hiện hành.

Lượng nhu cầu còn mở của dòng đơn
  = nhu cầu được duyệt - lượng đã đáp ứng ròng - lượng đã hủy hợp lệ.
```

Các đại lượng phải cùng đơn vị tính và cùng phạm vi dòng hàng. Không trừ lượng “đã giao khách” thêm một lần nữa khỏi phần đã lấy nếu nó đã nằm trong lượng đáp ứng; tránh tính một phần hàng hai lần trong các công đoạn khác nhau. Doanh nghiệp cần chọn rõ “đáp ứng” trong báo cáo là đã lấy, đã xuất hay đã giao và đặt tên tương ứng.

### 3.2. Quy đổi đơn vị và hàng có sê ri

| Tình huống | Điều kiện chấp nhận | Điều phải ngăn |
|---|---|---|
| Lấy từng chiếc không quản lý sê ri | Đếm hoặc quét theo chính sách, có lượng và đơn vị rõ ràng | Cho rằng quét một mã sản phẩm luôn bằng một chiếc |
| Lấy nguyên thùng | Xác định cấp bao gói, tỷ lệ quy đổi và quy tắc kiểm tra thùng | Cộng cả thùng rồi cộng lại các chiếc cùng thùng |
| Lấy lẻ từ thùng đã mở | Có căn cứ về lượng lẻ thực lấy và cách cập nhật phần còn lại | Tiếp tục dùng nhãn nguyên thùng để khẳng định đủ lượng bên trong |
| Lấy hàng theo sê ri | Tập sê ri hợp lệ, không trùng, lượng tương ứng số đơn vị theo chính sách sản phẩm | Nhập lượng hai nhưng chỉ ghi một sê ri |
| Hàng đo theo cân nặng | Đơn vị đo, độ chính xác và dung sai được duyệt | Áp dụng quy tắc số nguyên của hàng đếm chiếc |

Dung sai chỉ có hiệu lực khi chính sách của dòng hàng cho phép. Người lấy không tự chấp nhận thiếu một chiếc vì “chênh lệch nhỏ”. Khi thùng bị rách niêm phong, việc có được lấy nguyên thùng hoặc phải kiểm đếm lại là quyết định vận hành cần được ghi rõ.

Một hệ thống thương mại có thể cung cấp nhiều chế độ xác nhận khác nhau. Chẳng hạn tài liệu [Microsoft về piece picking confirmation](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/piece-picking-confirmation) mô tả việc xem xét số lượng và đơn vị tính của mã quét, đồng thời nêu phạm vi riêng cho hàng quản lý sê ri. Không thể lấy một chế độ quét từng chiếc rồi áp dụng nguyên trạng cho mọi loại hàng.

## 4. Thiết kế luồng xác nhận tại vị trí lấy

### 4.1. Điều kiện trước khi nhận lần xác nhận

Trước khi tăng lượng đã lấy, cần trả lời đủ các câu hỏi sau:

- Công việc còn hiệu lực và người thao tác có quyền thực hiện không?
- Vị trí nguồn có đúng phân bổ hoặc thuộc phạm vi thay thế được cho phép không?
- Chủ hàng, sản phẩm và biến thể có khớp không?
- Lô có thuộc danh sách được phép, còn đủ điều kiện xuất và không bị khóa không?
- Sê ri có thuộc hàng tại nguồn, đúng sản phẩm và chưa được nhận cho công việc khác không?
- Lượng sau quy đổi có hợp lệ và còn nằm trong phần được phép lấy không?
- Khay đích có đúng vị trí của đơn trong đợt lấy ghép không?
- Có bằng chứng nhận diện và kiểm tra bắt buộc hay chưa?

Kiểm tra lô không dừng ở so khớp chuỗi. Một lô đúng mã có thể vừa bị phong tỏa hoặc không đạt hạn dùng tối thiểu cho khách. Nếu công việc cho phép chọn lô tại hiện trường thay vì ấn định trước, phải mô tả điều kiện của tập lô hợp lệ và trách nhiệm lựa chọn. “Được đổi lô” không đồng nghĩa “được lấy mọi lô”.

### 4.2. Luồng chuẩn và điểm dừng ngoại lệ

```mermaid
flowchart TD
    A["Nhận công việc còn hiệu lực"] --> B["Xác nhận vị trí nguồn và chủ hàng"]
    B --> C["Nhận diện sản phẩm và cấp bao gói"]
    C --> D{"Mã hàng và biến thể phù hợp?"}
    D -- "Không" --> X["Giữ nguyên lượng đã nhận; ghi ngoại lệ"]
    D -- "Có" --> E["Đối chiếu lô và sê ri theo chính sách"]
    E --> F{"Đúng định danh và đủ điều kiện xuất?"}
    F -- "Không" --> X
    F -- "Có" --> G["Xác định lượng thực lấy và đơn vị tính"]
    G --> H{"Không trùng, không vượt và còn quyền lấy?"}
    H -- "Không" --> X
    H -- "Có" --> I["Xác nhận vật chứa đích và nhận lượng hợp lệ"]
    I --> J{"Đủ lượng của dòng?"}
    J -- "Chưa" --> K["Tiếp tục lấy hoặc báo thiếu có lý do"]
    K --> C
    J -- "Đủ" --> L["Đóng dòng lấy; chờ bàn giao đóng gói"]
    X --> M["Người có trách nhiệm xử lý hoặc duyệt thay đổi"]
    M --> N["Tiếp tục theo công việc đã được xác nhận lại"]
    N --> B
```

Sơ đồ là một phương án nghiệp vụ tham khảo. Có kho xác nhận vị trí bằng mã kiểm tra, có kho xác nhận cả thùng chứa nguồn. BA phải xác định bước nào được lược bỏ khi đã có bằng chứng tương đương và rủi ro nào còn lại. Tài liệu [Microsoft về xác nhận lô, sê ri, vật chứa và vị trí](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/batch-and-license-plate-confirmation) cho thấy phạm vi xác nhận phụ thuộc cấu hình và cách quản lý công việc. Vì vậy không viết yêu cầu “WMS mặc định luôn hỏi lại mọi mã” nếu chưa khảo sát thực tế.

### 4.3. Quyết định khi có sai lệch

| Sai lệch tại hiện trường | Kết quả đối với lượng đang gửi | Ai xử lý tiếp và cần căn cứ gì? |
|---|---|---|
| Đúng dòng nhưng sai màu hoặc dung tích | Không nhận vào dòng hiện tại | Người lấy đổi đúng hàng; người quản lý dữ liệu kiểm tra nhãn nếu ánh xạ sai |
| Đúng sản phẩm, sai lô đã phân bổ | Chặn hoặc đưa vào luồng xin thay đổi lô | Điều phối kho xác minh chính sách, tồn và điều kiện khách |
| Không tìm thấy sê ri được chỉ định | Không điền một sê ri khác cho đủ lượng | Kiểm soát tồn xác minh vị trí; điều phối duyệt phân bổ lại nếu được phép |
| Sê ri đã được nhận trước đó | Không tăng lượng lần nữa | Phản hồi đã nhận; nếu hàng vật lý xuất hiện hai nơi thì mở chênh lệch định danh |
| Thực đếm ít hơn lượng yêu cầu | Chỉ nhận phần hợp lệ nếu được lấy một phần | Người lấy báo thiếu; kiểm soát tồn kiểm đếm; điều phối quyết định lấy bổ sung |
| Hàng dư tại vị trí | Không tự lấy vượt phần được phép | Xử lý theo điều chỉnh công việc hoặc kiểm đếm tồn, không tự tăng đơn |
| Hàng hỏng hoặc lô bị khóa | Không nhận vào phần hàng đủ điều kiện xuất | Cách ly theo quy trình, giữ liên kết bằng chứng và người chịu trách nhiệm |
| Không xác định được mã | Không cho xác nhận mù | Đọc nhãn bằng quy trình dự phòng có kiểm chứng hoặc giữ chờ xác minh |

Nhập tay có thể là phương án dự phòng, nhưng phải giữ cùng mức điều kiện nghiệp vụ. Khi buộc bỏ qua quét mã, cần nêu ai được phép, phải đối chiếu nhãn nào, ghi lý do gì và có cần kiểm tra độc lập không. Tránh biến nút “bỏ qua” thành đường tắt để mọi hàng sai đều được nhận.

## 5. Nhật ký làm căn cứ cho trạng thái và trách nhiệm

### 5.1. Bộ bằng chứng tối thiểu

Nhật ký hữu ích phải cho phép tái hiện một quyết định nhận hoặc từ chối, không chỉ liệt kê “người A quét lúc B”. Có thể nhóm dữ liệu nghiệp vụ như sau:

| Nhóm | Ví dụ dữ liệu cần lưu | Mục đích |
|---|---|---|
| Phạm vi công việc | Mã công việc, dòng, phiên bản phân bổ, dòng đơn liên quan | Biết người lấy đang thực hiện yêu cầu nào |
| Hàng dự kiến | Chủ hàng, mã sản phẩm, lô hoặc tập lô hợp lệ, sê ri nếu ấn định, lượng và đơn vị | Có chuẩn đối chiếu tại thời điểm quyết định |
| Quan sát hiện trường | Nội dung quét gốc, giá trị đã nhận diện, lượng đếm, vị trí, vật chứa | Phân biệt lỗi nhãn, lỗi diễn giải và lấy sai thực tế |
| Người và phương tiện | Người thao tác, ca làm, thiết bị khi cần truy vết | Gắn trách nhiệm, hỗ trợ xác minh các lần đồng bộ |
| Thời gian | Thời điểm thao tác, thời điểm tiếp nhận, múi giờ hoặc ngữ cảnh thời gian | Giải thích sự kiện đến muộn, không nhầm với thời điểm phát sinh |
| Kết quả | Nhận mới, từ chối, trùng, chờ đối soát; lượng thực sự có hiệu lực | Tính lượng hợp lệ mà không đếm mọi lượt quét |
| Quan hệ điều chỉnh | Sự kiện gốc, lý do đảo, người duyệt, công việc thay thế | Không xóa dấu vết khi sửa sai |
| Bàn giao | Vật chứa đích, lượng bàn giao, bên giao và bên nhận, sai lệch | Biết ai giữ hàng sau xác nhận lấy |

Không yêu cầu ảnh cho mọi lượt quét nếu không phục vụ rủi ro cụ thể. Với hàng sai nhãn hoặc thiếu trong thùng, ảnh và xác nhận người kiểm đếm có thể cần thiết; với giao nhận cuối chặng, bằng chứng giao hàng có nội dung và mục đích khác. Thời hạn lưu và người được xem dữ liệu phải theo chính sách doanh nghiệp.

### 5.2. Không gộp mọi loại trùng lặp

Có ít nhất ba dạng cần phân biệt:

1. **Gửi lại cùng sự kiện:** thiết bị không nhận được phản hồi nên gửi lại. Kết quả phải giữ nguyên; không trừ tồn hoặc tăng lượng lấy lần thứ hai.
2. **Quét lại cùng sê ri bằng sự kiện khác:** không phải bản gửi lại về kỹ thuật nhưng vẫn là cùng đơn vị hàng trong cùng ngữ cảnh lấy. Nếu đã nhận, lượng không được tăng thêm.
3. **Quét lại cùng mã sản phẩm không có sê ri:** có thể là chiếc thứ hai hợp lệ hoặc quét nhầm cùng chiếc. Không thể xóa mọi lượt lặp chỉ vì mã sản phẩm giống nhau. Phải dựa vào cách đếm, chế độ quét, lượng nhập và kiểm soát vật lý đã thống nhất.

Một mã sự kiện duy nhất hỗ trợ chống xử lý lặp nhưng không chứng minh hàng vật lý duy nhất. Ngược lại, hai mã sự kiện khác nhau không chứng minh có hai món hàng. Khi không có định danh đơn chiếc, quy trình thao tác và kiểm đếm là phần thiết yếu của bằng chứng.

### 5.3. Mất kết nối và sự kiện đến sai thứ tự

Thiết bị ngoại tuyến có thể ghi nhận thao tác nhưng chưa được hệ thống trung tâm công nhận. Cần tách **đã lưu trên thiết bị**, **đã gửi**, **đã chấp nhận** và **chờ xử lý xung đột**. Một màu xanh “đã quét” không nên được hiểu là đã được phép đóng gói nếu công việc còn chờ chấp nhận.

Quy tắc cần chốt với vận hành:

- Có cho lấy hàng khi mất kết nối không, trong giới hạn công việc và thời gian nào?
- Ai giữ quyền thực hiện công việc trong khoảng ngoại tuyến? Điều phối có được giao lại phần đó cho người khác không?
- Khi tải lên, đối chiếu với phiên bản nào và xử lý thế nào nếu công việc đã hủy hoặc đổi lô?
- Hàng đã di chuyển vật lý nhưng bị từ chối khi đồng bộ được giữ ở đâu, do ai kiểm kê và quyết định?
- Nếu sự kiện hợp lệ đến muộn, cập nhật lịch sử và lượng thế nào mà không lùi trạng thái hiện tại một cách máy móc?

Ví dụ sự kiện “đã lấy vào khay” đến sau bằng chứng “đã nhận tại bàn đóng gói”. Không được vì thời điểm tiếp nhận muộn mà chuyển hàng từ bàn đóng gói trở lại trạng thái đang lấy. Phải liên kết các bằng chứng, đối chiếu lượng và quyền thao tác, rồi bổ sung lịch sử nếu hợp lệ. Nếu hai bằng chứng mâu thuẫn thì giữ ngoại lệ để xác minh, không tự chọn bản có giờ tải lên mới hơn.

## 6. Chuyển trạng thái theo lượng, không theo cảm giác hoàn thành

Các tên trạng thái dưới đây chỉ là ví dụ. Điều quan trọng là điều kiện chuyển và phạm vi của chúng:

| Đối tượng và chuyển trạng thái | Điều kiện nghiệp vụ | Bằng chứng không đủ để thay thế |
|---|---|---|
| Dòng lấy: chưa thực hiện → đang lấy | Có công việc hiệu lực và thao tác bắt đầu được nhận | Chỉ mở màn hình trên thiết bị |
| Dòng lấy: đang lấy → lấy một phần | Có lượng hợp lệ nhỏ hơn lượng cần lấy; phần còn lại còn mở | Một lượt quét thiếu thông tin số lượng |
| Dòng lấy: đang lấy/lấy một phần → lấy đủ | Lượng hợp lệ đạt lượng được duyệt, đủ thuộc tính bắt buộc | Người lấy nhấn kết thúc mà còn thiếu sê ri |
| Dòng lấy: đang lấy → chờ xử lý thiếu | Báo thiếu có phạm vi vị trí, lượng, lý do và trách nhiệm | Tự giảm lượng đặt hàng để khớp thực tế |
| Hàng: tại nguồn → tại vật chứa tập kết | Xác nhận lấy có hiệu lực và biết đích giữ hàng | Chỉ thay đổi trạng thái của đơn hàng |
| Vật chứa: chờ bàn giao → đã bàn giao đóng gói | Hai bên đối chiếu lượng, định danh và chấp nhận sai lệch nếu có | Công việc lấy đủ nhưng hàng còn ở xe lấy |

Tổng tồn vật lý trong kho không nhất thiết giảm khi lấy từ kệ sang khay. Đây thường là thay đổi vị trí, tình trạng sẵn sàng hoặc nơi chịu trách nhiệm; thời điểm giảm tồn xuất kho phụ thuộc chính sách ghi nhận. Yêu cầu phải diễn đạt tác động chính xác, không ghi chung “quét xong thì trừ tồn” vì có thể gây giảm hai lần ở bước lấy và bước xuất.

Khi sửa một xác nhận đã có hiệu lực, không xóa lịch sử rồi nhập lại như chưa từng xảy ra. Cần ghi điều chỉnh liên kết với bản gốc, xác nhận hàng đang ở đâu và kiểm tra tác động đến bàn giao phía sau. Nếu hàng đã được đóng kiện hoặc giao cho hãng vận chuyển thì phạm vi xử lý không còn chỉ thuộc người lấy hàng.

## 7. Sản phẩm mẫu: đơn hai dòng, thiếu lô và quét sê ri trùng

### 7.1. Dữ kiện và chính sách của kho giả định

Chủ hàng `A` có đơn `DH-105`, được phép lấy một phần nhưng chỉ đóng gói sau khi đủ cả hai dòng. Không cho thay sản phẩm, đổi chủ hàng hoặc lấy vượt. Các sản phẩm trong ví dụ được quản lý theo chiếc/quyển nguyên, không có dung sai:

| Dòng đơn | Sản phẩm | Nhu cầu | Quản lý bắt buộc | Phân bổ ban đầu |
|---|---|---:|---|---|
| `D1` | `SO-A5-XANH` | 12 quyển | Đúng mã và lô | Công việc `P1`: 8 quyển lô `A-L1` tại `K01`, 4 quyển lô `A-L2` tại `K02` |
| `D2` | `DEN-D2` | 2 chiếc | Đúng mã và sê ri | Công việc `P2`: `S001`, `S002` tại `K03` |

Tồn ghi sổ ban đầu của chủ `A`: `A-L1` có 8 quyển ở `K01`, `A-L2` có 10 quyển ở `K02`; hai đèn `S001`, `S002` ở `K03`. Có một đèn `S003` của chủ `B` gần đó, không thuộc nguồn được phép. Khay `T105` chỉ phục vụ đơn này. Khi ghi nhận thiếu, lượng chưa tìm thấy phải chờ kiểm soát tồn, không tự động coi là đã tiêu hủy hoặc tự do phân bổ lại.

### 7.2. Nhật ký và quyết định nhận

| Sự kiện | Thao tác quan sát | Kết quả có hiệu lực | Trách nhiệm tiếp theo |
|---|---|---|---|
| `E01` | Người lấy kiểm tra tại `K01`, chỉ tìm thấy 7 quyển đúng `SO-A5-XANH`, lô `A-L1` | Nhận 7 quyển vào `T105`; báo thiếu 1 so với phân bổ vị trí | Kiểm soát tồn xác minh 1 quyển chưa tìm thấy tại `K01` |
| `E02` | Tại `K02`, lấy 4 quyển đúng lô `A-L2` | Nhận thêm 4; dòng `D1` đạt 11/12 | Điều phối quyết định nguồn cho 1 quyển còn mở |
| `E03` | Quét `S001`, đặt đúng đèn vào `T105` | Nhận 1 chiếc cho `D2` | Tiếp tục lấy sê ri còn lại |
| `E04` | Quét lại `S001` bằng lượt thao tác mới | Ghi nhận đã nhận trước đó; lượng tăng thêm bằng 0 | Không tạo thêm đèn trên hồ sơ khay |
| `E05` | Quét `S003` của chủ `B` | Từ chối; lượng tăng thêm bằng 0 | Giữ hàng của `B` tại nguồn phù hợp, không đưa sang khay của `A` |
| `E06` | Quét đúng `S002` và đặt vào khay | Nhận thêm 1; dòng `D2` đạt 2/2 | `P2` lấy đủ, vẫn chờ dòng `D1` |
| `E07` | Thiết bị gửi lại chính sự kiện `E02` vì phản hồi bị mất | Trả lại kết quả đã có; không nhận thêm 4 quyển | Giữ nguyên liên kết sự kiện gốc |
| `E08` | Điều phối đóng phần thiếu của phân bổ cũ bằng lý do thiếu tại nguồn, tạo `P3` lấy bổ sung đúng 1 quyển lô `A-L2` | Nhu cầu còn mở của `D1` vẫn là 1, không sinh thêm nhu cầu đặt hàng | Người lấy nhận công việc mới; phần chưa tìm thấy tại `K01` vẫn chờ kiểm kê |
| `E09` | `P3` lấy 1 quyển đúng `A-L2`, đặt vào `T105` | `D1` đạt 12/12 | Đối chiếu và bàn giao khay cho đóng gói |

`E08` không phải xác nhận đã lấy quyển thiếu ở `K01`, cũng không phải hủy một quyển trong đơn khách. Nó kết thúc phần phân bổ không thực hiện được để giao đúng phần còn thiếu sang nguồn khác. Hồ sơ phải giữ được quan hệ thay thế giữa `P1` và `P3` để không còn hai quyền lấy một quyển cùng lúc.

Sau `E07`, tổng hợp đúng là `D1 = 11/12 quyển`, `D2 = 2/2 chiếc`, không phải “đơn đã hoàn thành vì công việc đèn đã đủ”. Sau `E09`, khay có 12 quyển sổ và đúng hai đèn `S001`, `S002`. Không cộng quyển sổ với chiếc đèn để dùng một tổng số chung thay cho đối chiếu từng dòng.

### 7.3. Đối chiếu tồn và bàn giao

- Lô `A-L1`: đã xác nhận chuyển 7 quyển khỏi `K01`; một quyển chênh lệch chưa tìm thấy vẫn phải được kiểm soát tồn xử lý. Không tự ghi nhận nó đã lấy vào khay hoặc được xóa sổ.
- Lô `A-L2`: đã chuyển `4 + 1 = 5` quyển khỏi `K02`; còn 5 quyển tại nguồn theo dữ kiện không có biến động khác.
- Đèn: `S001` và `S002` ở khay `T105`, mỗi sê ri chỉ một lần; `S003` không thuộc lượng lấy của đơn.
- Bàn đóng gói chỉ xác nhận nhận `T105` sau khi kiểm được số lượng, lô/sê ri theo chính sách và xử lý các sai lệch còn ảnh hưởng đến phần bàn giao.

Trong ví dụ, chênh lệch tồn một quyển ở `K01` không ngăn đóng gói 12 quyển hợp lệ đã lấy đủ từ hai nguồn, vì không còn nghi ngờ về lượng thực trong khay. Nhưng chênh lệch đó vẫn là công việc tồn kho chưa kết thúc. Đây là hai phạm vi trạng thái khác nhau.

### 7.4. Từ lấy hàng đến giao một phần và COD

Sau khi nhận khay hợp lệ, bộ phận đóng gói tạo `K1` chứa 12 quyển sổ, `K2` chứa hai đèn. Giả định doanh nghiệp gắn một vận đơn cho mỗi kiện trong ca này: `VD1` cho `K1`, `VD2` cho `K2`. Giá trị cần thu là 360.000 đồng cho `K1`, 600.000 đồng cho `K2`; không có phí hoặc giảm trừ nào khác.

`K1` giao thành công và có bằng chứng thu 360.000 đồng. `K2` giao lần đầu thất bại, lần thứ hai thành công và có bằng chứng thu 600.000 đồng. Trong khoảng giữa hai kết quả, đơn chỉ được xác định giao một phần theo chính sách của ca này; việc cả hai dòng từng lấy đủ không đủ để ghi đơn đã giao xong.

Giả sử thông báo giao thành công của `K2` bị gửi lại. Nhật ký thô có ba bản ghi tiền: 360.000, 600.000 và 600.000 đồng. Tổng thô 1.560.000 đồng không phải tiền đã thu hợp lệ. Sau khi đối chiếu cùng lần giao và cùng bằng chứng, tổng phải thu đã được xác nhận thu là 960.000 đồng. Nếu bảng kê nộp tiền chỉ ghi 950.000 đồng thì chênh lệch 10.000 đồng phải chờ đối soát, không được xóa bằng cách đổi số lượng đã lấy hoặc đổi giá trị kiện.

Liên kết truy vết cần đi được theo chuỗi: dòng đơn → các xác nhận lấy hợp lệ → hàng trong `T105` → danh sách hàng của `K1`, `K2` → vận đơn → từng lần giao → bằng chứng giao/thu → bảng kê COD. Chuỗi này giúp xác định sai lệch xuất hiện tại lấy hàng, đóng gói, giao nhận hay nộp tiền. Một điểm xác nhận sớm không thể thay bằng chứng của các điểm muộn hơn.

### 7.5. Giải thích các quyết định thiết kế

1. **Giữ riêng nhu cầu, phân bổ và lượng nhận:** `E08` chỉ chuyển quyền lấy phần còn thiếu sang `P3`, không tăng đơn và không nhận khống quyển chưa tìm thấy. Thiết kế này bảo toàn nhu cầu 12 quyển, đồng thời ngăn hai công việc còn quyền lấy cùng một phần nhu cầu.
2. **Phân biệt trùng sự kiện với trùng đơn vị hàng:** `E07` gửi lại `E02`, còn `E04` là một lần quét mới của sê ri đã nhận. Cả hai đều không tăng lượng, nhưng phải giữ hai lý do khác nhau để vận hành phân biệt mất phản hồi với quét lại hàng vật lý.
3. **Chốt trách nhiệm theo vị trí và bằng chứng bàn giao:** Lấy đủ chưa chuyển trách nhiệm cho bàn đóng gói. Hồ sơ khay và xác nhận hai bên giúp kho tìm được người đang giữ hàng nếu số lượng thực nhận khác lượng hệ thống.
4. **Không bù sai lệch giữa các công đoạn:** Thiếu 1 quyển tại `K01` và lệch nộp COD 10.000 đồng là hai hồ sơ khác nhau. Giữ riêng chúng tránh sửa lượng đã lấy để che thiếu tiền, hoặc ngăn vô lý việc đóng gói 12 quyển đã có đủ bằng chứng hợp lệ.

Sản phẩm đầu ra của ca này là nhật ký quyết định `E01`–`E09`, đối chiếu tồn và bàn giao tại mục 7.3, chuỗi truy vết đến bảng kê COD tại mục 7.4 và bộ tiêu chí kiểm thử ở mục 8. Nhánh thiếu tại nguồn được giải quyết bằng công việc bổ sung; nhánh quét trùng hoặc sai chủ không tạo lượng hợp lệ. Chênh lệch kiểm kê và chênh lệch nộp tiền vẫn còn người chịu trách nhiệm, không bị đóng theo trạng thái lấy đủ.

## 8. Tiêu chí nghiệm thu cho các tình huống dễ sai

Các tiêu chí dưới đây sử dụng chính sách giả định không lấy vượt và cho phép lấy một phần. Khi áp dụng thực tế phải thay bằng chính sách đã được duyệt, nhưng vẫn giữ điều kiện đầu vào và kết quả quan sát được.

| Mã | Cho trước | Khi | Kết quả phải quan sát được |
|---|---|---|---|
| `AC01` | Công việc yêu cầu sổ A5 xanh | Quét sổ A5 đen | Báo sai sản phẩm/biến thể; lượng nhận của dòng không tăng |
| `AC02` | Dòng chỉ cho lấy lô `A-L1` | Quét đúng sản phẩm lô `A-L0` | Không tự thay lô; có lý do từ chối hoặc luồng duyệt thay đổi |
| `AC03` | Dòng yêu cầu `S001`, `S002`; `S001` đã được nhận | Quét `S001` lần nữa với mã sự kiện khác | Nhận diện trùng đơn vị; lượng vẫn là 1 và lưu kết quả lượt quét lại |
| `AC04` | Sự kiện nhận 4 quyển đã có hiệu lực | Thiết bị gửi lại cùng sự kiện | Trả kết quả cũ; không tăng lượng hoặc chuyển tồn thêm lần nữa |
| `AC05` | Còn phải lấy 1 quyển | Gửi lượng 2 quyển hợp lệ về mã và lô | Không cho vượt; không âm phần còn phải lấy |
| `AC06` | Cần 8 quyển tại một vị trí, thực có 7 | Người lấy báo thiếu và xác nhận 7 quyển | Lưu phần nhận 7 và phần thiếu 1 riêng; không tự giảm nhu cầu khách |
| `AC07` | Nhãn thùng tương ứng 6 chiếc, công việc cần 12 chiếc | Nhận hai thùng được phép theo quy trình | Ghi lượng quy đổi 12 chiếc, lưu căn cứ cấp bao gói; không ghi 2 chiếc |
| `AC08` | Sản phẩm thuộc chủ `A` | Quét cùng mã sản phẩm của chủ `B` | Chặn nhận vào công việc `A`, không chỉ so SKU |
| `AC09` | Công việc trên thiết bị đã bị thu hồi trong lúc mất kết nối | Sự kiện ngoại tuyến tải lên | Không tự chấp nhận theo bản cũ; lưu xung đột và xác định hàng vật lý đang ở đâu |
| `AC10` | Hàng đã được nhận tại bàn đóng gói bằng bằng chứng hợp lệ | Một sự kiện lấy trước đó đến muộn | Đối chiếu và bổ sung lịch sử hoặc mở ngoại lệ; không tự lùi trạng thái theo giờ tiếp nhận |
| `AC11` | Đã nhận hàng vào khay `T105` nhưng chưa bàn giao | Người khác xem trạng thái | Phân biệt được “lấy đủ” với “đã bàn giao”, biết người đang giữ hàng |
| `AC12` | Kiện đã giao thành công một lần, bằng chứng thu tiền đã nhận | Thông báo giao và thu được gửi lại | Không tăng lượng giao hoặc tiền thu; bảo toàn liên kết đến lần giao gốc |

Tiêu chí cần kiểm được cả phản hồi cho người thao tác, lượng có hiệu lực và nhật ký truy vết. Chỉ kiểm rằng màn hình có thông báo lỗi sẽ bỏ sót trường hợp vẫn âm thầm tăng lượng hoặc di chuyển tồn phía sau.

## Lỗi thường gặp và cách sửa

| Cách diễn đạt hoặc thiết kế thiếu | Hệ quả tại kho | Cách làm rõ |
|---|---|---|
| “Quét mã đúng thì hoàn thành” | Không biết đúng loại mã nào, chưa đối chiếu lượng hay đích đến | Tách đọc mã, nhận diện và chấp nhận theo dòng công việc |
| Chỉ so mã hàng | Lấy sai lô, sai chủ hoặc sai sê ri vẫn đi tiếp | Mô tả thuộc tính bắt buộc theo nhóm sản phẩm và phân bổ |
| Đếm mọi lượt quét | Một món quét nhiều lần thành nhiều món | Phân biệt sự kiện gửi lại, sê ri trùng và quét hàng không sê ri |
| Ghi số lượng không có đơn vị | Hai thùng bị hiểu là hai chiếc hoặc ngược lại | Lưu đơn vị quan sát, đơn vị công việc và căn cứ quy đổi |
| Quét nhãn thùng là xác nhận chắc chắn mọi thứ bên trong | Thùng đã mở hoặc trộn lô đi qua kiểm soát | Xác định điều kiện tin cậy của nguyên thùng và lúc phải kiểm đếm |
| “Thiếu hàng thì đóng công việc” | Nhu cầu còn lại bị mất hoặc hai người cùng lấy bù | Tách kết thúc phân bổ thiếu với xử lý phần nhu cầu còn mở |
| Dùng bản cập nhật nhận cuối cùng làm sự thật | Sự kiện cũ đến muộn ghi đè bằng chứng mới | Đối chiếu thời điểm phát sinh, phiên bản, quan hệ và trạng thái hiện hành |
| Cho sửa lượng đã nhận mà không có dấu vết | Không biết ai làm mất hoặc chuyển nhầm hàng | Ghi điều chỉnh liên kết và kiểm tra phạm vi bàn giao phía sau |
| Dùng “đã lấy đủ” để xác nhận giao đủ/COD đủ | Đóng khiếu nại hoặc đối soát sai công đoạn | Dùng bằng chứng giao và bảng kê COD cho phần nghiệp vụ tương ứng |

Một câu hỏi hữu ích khi khảo sát là: “Nếu số này tăng thêm một, ai đang giữ thêm một món hàng thực tế và bằng chứng nào chứng minh điều đó?” Nếu không trả lời được, điểm xác nhận có thể chỉ đang cộng dữ liệu chứ chưa phản ánh di chuyển hàng.

## Bài thực hành

Các bài dưới đây độc lập, không cộng số lượng hoặc tiền của bài này sang bài khác. Tự lập bảng kết quả trước khi xem phần gợi ý.

### Bài 1. Một mã sản phẩm, hai cấp bao gói

**Dữ kiện:** Dòng lấy yêu cầu 13 chai sản phẩm `NUOC-500`, thuộc chủ `A`, lô `L18`. Vị trí có hai thùng nguyên niêm phong, mỗi thùng được hồ sơ bao gói xác nhận chứa 6 chai, cùng 3 chai lẻ đúng mã và lô. Chính sách cho lấy nguyên thùng nếu niêm phong và nhãn đạt yêu cầu; không lấy vượt. Nhãn loại thùng chỉ thể hiện mã sản phẩm/cấp bao gói, không có mã duy nhất cho từng thùng. Thiết bị ghi ba lượt đọc nhãn thùng cùng loại, trong đó người lấy xác nhận lượt thứ ba là quét lại chính thùng thứ hai trước khi đặt hàng vào khay.

**Yêu cầu:** Xác định lượng hợp lệ từ hai thùng, lượng còn phải lấy, lượng lẻ cần nhận và lượng lẻ còn lại tại nguồn. Giải thích tại sao không được tự coi ba lượt đọc là ba thùng, cũng không được xóa tất cả lượt đọc giống mã rồi chỉ nhận một thùng. Nêu bằng chứng vận hành cần có để xử lý lượt đọc thứ ba.

### Bài 2. Đúng sê ri nhưng sai phạm vi

**Dữ kiện:** Công việc lấy hai máy `M2` cho chủ `A`, chỉ định sê ri `0007`, `0008`. Nhật ký lần lượt là: sự kiện `Q1` quét `0007`; `Q2` quét lại `0007`; `Q3` quét máy cùng mẫu mang sê ri `0009` thuộc chủ `B`; `Q4` quét `0008`; cuối cùng thiết bị gửi lại đúng `Q1`. Mỗi lần quét hợp lệ tương ứng một máy được kiểm tra và đặt vào đúng khay. Không có sửa đổi phân bổ.

**Yêu cầu:** Ghi lượng tăng thêm của từng sự kiện, lượng chấp nhận cuối, các sê ri trong khay và lý do cho từng trường hợp không tăng lượng. Chỉ rõ việc tự chuyển `0007` thành số `7` có rủi ro gì. Phân biệt bản gửi lại `Q1` với lần quét lại có mã sự kiện `Q2`.

### Bài 3. Lấy thiếu, đồng bộ muộn và bàn giao

**Dữ kiện:** Đơn cần 5 chiếc không quản lý sê ri. Công việc `W1` có quyền lấy 5 chiếc. Trong thời gian mất kết nối, nhân viên lấy 3 chiếc đúng hàng vào khay `T3` và lưu sự kiện `O1`. Quy trình của kho giữ quyền công việc cho người lấy trong thời gian ngoại tuyến, không cho điều phối giao trùng. Khi có kết nối, `O1` được trung tâm chấp nhận đúng một lần và phần thiếu 2 được xác nhận. Điều phối sau đó kết thúc phần phân bổ chưa thực hiện của `W1`, giao `W2` lấy đúng 2 chiếc khác; `O2` của `W2` được chấp nhận. Bàn đóng gói đã nhận đủ 5 chiếc. Sau đó thiết bị cũ gửi lại `O1` và một bản thông báo “đang lấy” của `W1` được tiếp nhận muộn.

**Yêu cầu:** Tính lượng đã nhận sau `O1`, sau `O2` và sau bản gửi lại. Xác định trạng thái phù hợp khi đã bàn giao đóng gói. Nêu cách xử lý thông báo cũ và các liên kết cần giữ để chứng minh không lấy 7 hoặc 8 chiếc. Nếu khi mất kết nối điều phối được phép giao lại toàn bộ 5 chiếc ngay, rủi ro nào sẽ xuất hiện và vì sao phải thay đổi quy trình kiểm soát quyền lấy?

### Bài 4. Thiết kế bộ quy tắc xác nhận và bàn giao

**Dữ kiện:** Công việc `W40` của chủ `C` cần 4 chai `SOT-500`, lô bắt buộc `L40`, lấy tại `N7` vào khay `T40`. Hàng đếm từng chai, không quản lý sê ri; không lấy vượt, không thay lô. Quét vị trí, nhãn hàng và khay là bắt buộc; người lấy thường không được bỏ qua quét. `T41` thuộc đơn khác. Công việc còn hiệu lực, hàng đủ điều kiện xuất và không có biến động khác. Mỗi quan sát dưới đây có mã sự kiện riêng, trừ lần gửi lại cuối:

| Thứ tự | Quan sát và thao tác |
|---|---|
| `G1` | Đối chiếu đúng nguồn, hàng, lô và khay; lấy 2 chai vào `T40` |
| `G2` | Đề nghị lấy 2 chai cùng mã nhưng lô `L39`; hàng vẫn ở nguồn khi bị từ chối |
| `G3` | Đề nghị lấy 2 chai đúng `L40` nhưng quét khay `T41`; hàng vẫn ở nguồn khi bị từ chối |
| `G4` | Người lấy thường xin nhập tay 2 chai đúng hàng/lô để bỏ qua bước quét bắt buộc; chưa di chuyển hàng |
| `G5` | Thực hiện đủ bước đối chiếu hợp lệ, lấy 2 chai đúng `L40` từ `N7` vào `T40` |
| Gửi lại `G5` | Thiết bị chưa nhận phản hồi nên gửi lại nguyên sự kiện; không có thao tác lấy mới |

**Yêu cầu:** Lập bảng quyết định cho sáu quan sát, ghi lý do, lượng tăng và lượng lũy kế. Đề xuất ít nhất sáu nhóm dữ liệu nhật ký đủ tái hiện quyết định. Viết bốn tiêu chí Cho trước–Khi–Thì cho sai lô, sai khay, bỏ qua quét trái quyền và gửi lại sự kiện. Chốt điều kiện chuyển từ lấy đủ sang đã bàn giao, giả sử bàn đóng gói chưa nhận khay.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

1. **Bài 1:** Hai thùng hợp lệ tương ứng `2 × 6 = 12` chai. Còn thiếu 1 chai; nhận thêm 1 trong 3 chai lẻ, còn lại 2 chai lẻ tại nguồn. Lượt đọc thứ ba không làm xuất hiện thùng vật lý thứ ba. Cần ghi nhận thao tác quét lại và kết quả xử lý, dựa vào quy trình đếm/thao tác hoặc bằng chứng kiểm tra phù hợp. Nhãn loại thùng không đủ làm khóa duy nhất cho từng thùng: nếu loại mọi mã lặp, thùng thứ hai thật cũng bị mất. Nếu cộng mọi lượt, một thùng bị đếm hai lần. Chính sách nhận lượng cần bao gồm cả kiểm soát vật lý, không chỉ so chuỗi mã.

2. **Bài 2:** Lượng tăng lần lượt là `Q1: +1`, `Q2: +0`, `Q3: +0`, `Q4: +1`, gửi lại `Q1: +0`. Khay có đúng hai máy `0007`, `0008` của chủ `A`. `Q2` là lượt thao tác mới nhưng trùng đơn vị đã nhận; `Q3` sai chủ và ngoài phân bổ; bản gửi lại `Q1` không được thực hiện tác động nghiệp vụ lần nữa. Bảo toàn `0007` như chuỗi để không làm sai đối chiếu hoặc gộp với định danh khác nếu quy tắc mã phân biệt chúng. Không suy ra `0009` được lấy thay chỉ vì cùng mẫu máy.

3. **Bài 3:** Sau `O1` nhận 3/5 chiếc; sau `O2` nhận 5/5; gửi lại `O1` vẫn 5/5, không thành 8/5. Hàng đang ở phạm vi đã bàn giao đóng gói, không quay về đang lấy vì thông báo cũ đến muộn. Giữ bản chấp nhận `O1`, báo thiếu 2, quyết định kết thúc phần còn lại của `W1`, liên kết thay thế sang `W2`, bản nhận `O2` và bằng chứng nhận 5 chiếc tại bàn đóng gói. Không cộng trạng thái “đang lấy” thành lượng. Nếu đồng thời cấp lại quyền lấy cả 5 khi 3 chiếc đang ngoại tuyến, hai nhân viên có thể cùng di chuyển hàng cho một nhu cầu. Chống gửi trùng không giải quyết được hai thao tác vật lý khác nhau; phải có kiểm soát thu hồi/chuyển giao quyền và xử lý hàng đang giữ trước khi giao lại.

4. **Bài 4:** Quyết định phải giữ lượng nhận gắn với di chuyển hợp lệ, không gắn với số đề nghị nhập:

   | Quan sát | Quyết định và lý do | Tăng | Lũy kế |
   |---|---|---:|---:|
   | `G1` | Nhận mới, đủ các điều kiện bắt buộc | 2 chai | 2 chai |
   | `G2` | Từ chối sai lô; cùng mã sản phẩm chưa đủ điều kiện | 0 chai | 2 chai |
   | `G3` | Từ chối sai khay; không chuyển hàng sang đơn khác | 0 chai | 2 chai |
   | `G4` | Từ chối bỏ qua quét trái quyền; đúng hàng không thay thế thẩm quyền | 0 chai | 2 chai |
   | `G5` | Nhận mới 2 chai còn thiếu sau khi kiểm tra đầy đủ | 2 chai | 4 chai |
   | Gửi lại `G5` | Trả kết quả cũ, không có lần lấy vật lý mới | 0 chai | 4 chai |

   Sáu nhóm nhật ký tối thiểu có thể là: (1) công việc, phiên bản và dòng đơn; (2) chủ hàng, mã, lô dự kiến; (3) dữ liệu quét gốc, giá trị nhận diện, lượng và đơn vị; (4) vị trí nguồn và khay đích; (5) người thao tác, thời điểm phát sinh và tiếp nhận; (6) mã sự kiện, quan hệ gửi lại, quyết định, lý do và lượng có hiệu lực. Các nhóm này cho phép phân biệt dữ kiện quan sát với căn cứ ra quyết định, không chỉ biết ai bấm nút.

   Bốn tiêu chí tương ứng:

   - **Sai lô:** Cho trước `W40` chỉ nhận `L40`, khi quét `L39`, thì từ chối có lý do, lượng giữ 2 chai sau `G1` và hàng vẫn ở nguồn.
   - **Sai khay:** Cho trước khay được phép là `T40`, khi quét `T41`, thì không nhận lượng, không tạo liên kết hàng với đơn của `T41` và ghi lý do sai đích.
   - **Sai quyền:** Cho trước người lấy không có quyền bỏ qua quét, khi yêu cầu nhập tay để lược bước bắt buộc, thì từ chối đường tắt, ghi người yêu cầu và lượng không tăng.
   - **Gửi lại:** Cho trước `G5` đã được chấp nhận, khi nhận lại cùng sự kiện, thì trả kết quả cũ, tổng vẫn 4 chai và không di chuyển tồn lần nữa.

   Sau `G5`, dòng lấy đủ 4/4 nhưng khay còn chờ bàn giao. Chỉ chuyển sang đã bàn giao khi bên nhận kiểm tra và chấp nhận 4 chai đúng mã/lô của `W40` trong `T40`, xác định hai bên, lượng thực nhận và sai lệch nếu có. Không tự đánh dấu đơn đã giao khách hoặc COD đã thu từ kết quả này.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mã sản phẩm đúng vẫn chưa đủ căn cứ để nhận một lượng vào công việc lấy?
2. Khi nào số sê ri đứng riêng không đủ để định danh duy nhất một đơn vị hàng?
3. Vì sao không thể dùng một quy tắc “bỏ mọi mã quét giống nhau” cho cả hàng có và không có sê ri?
4. Nếu sửa một xác nhận sau khi hàng đã bàn giao đóng gói, vì sao không được chỉ sửa số lượng của dòng lấy?
5. “Đơn lấy đủ” và “đơn giao đủ, nộp COD đủ” khác nhau về bằng chứng như thế nào?
6. Sự kiện đến sau có luôn được phép quyết định trạng thái hiện tại không? Cần đối chiếu thêm những gì?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. **Chưa đủ vì còn ngữ cảnh:** Phải đối chiếu chủ hàng, biến thể, lô/sê ri bắt buộc, nguồn, lượng/đơn vị, quyền lấy và khay đích. Đúng mã nhưng sai lô bị khóa hoặc sai chủ vẫn không được xuất theo công việc đó.
2. **Khi phạm vi duy nhất còn phụ thuộc thuộc tính khác:** Cùng chuỗi sê ri có thể xuất hiện ở các sản phẩm hoặc phạm vi quản lý khác nhau. Phải dùng tổ hợp định danh đã được thống nhất, chẳng hạn GTIN và sê ri, đồng thời xác định quyền sở hữu; không suy diễn tính duy nhất toàn kho chỉ từ chuỗi.
3. **Vì mã sản phẩm không định danh từng chiếc:** Hai chai thật có thể mang cùng mã sản phẩm, còn cùng một sê ri đã nhận chỉ đại diện một đơn vị trong phạm vi của nó. Chống gửi lại dựa vào sự kiện; chống trùng sê ri dựa vào đơn vị; hàng không sê ri cần quy trình đếm và kiểm soát vật lý.
4. **Vì trách nhiệm và bằng chứng phía sau đã phát sinh:** Sửa âm thầm có thể làm hồ sơ khay khác hồ sơ nhận của bàn đóng gói hoặc kiện đã tạo. Cần ghi điều chỉnh liên kết, xác minh hàng đang ở đâu và phối hợp bên đang giữ hàng để cập nhật nhất quán.
5. **Mỗi kết luận thuộc một công đoạn:** Lấy đủ dựa vào xác nhận hợp lệ và lượng từng dòng; giao đủ dựa vào kiện, lần giao và bằng chứng giao; nộp COD đủ dựa vào tiền thu hợp lệ so với bảng kê nộp/đối soát. Bằng chứng lấy hàng không chứng minh khách đã nhận hoặc tiền đã được nộp đủ.
6. **Không, vì giờ tiếp nhận không đồng nghĩa thứ tự nghiệp vụ:** Cần đối chiếu thời điểm phát sinh, phiên bản công việc, quyền thao tác, sự kiện liên quan và bằng chứng hiện hành. Sự kiện cũ hợp lệ có thể bổ sung lịch sử, nhưng không được tự lùi trạng thái đã bàn giao; mâu thuẫn phải được đưa vào xử lý ngoại lệ.

</details>

## Checklist nghiệm thu

- [ ] Xác định được chủ hàng, dòng công việc còn hiệu lực, vị trí nguồn và khay đích cho mỗi xác nhận.
- [ ] Chỉ rõ trường nào là mã sản phẩm, lô hoặc sê ri; bảo toàn ký tự và phạm vi duy nhất theo chính sách định danh.
- [ ] Kiểm tra điều kiện xuất của lô, sê ri và biến thể, không chỉ so chuỗi mã bằng nhau.
- [ ] Ghi lượng cùng đơn vị và căn cứ quy đổi; kiểm được giới hạn không lấy vượt và điều kiện nhận nguyên thùng.
- [ ] Tính được lượng chấp nhận ròng từ các quyết định có hiệu lực, không cộng mọi lượt quét hoặc đếm thùng lẫn chiếc hai lần.
- [ ] Kiểm thử riêng gửi lại cùng sự kiện, quét lại cùng sê ri và hai đơn vị thật cùng mã sản phẩm.
- [ ] Khi thiếu hàng, giữ riêng lượng đã nhận, phần nhu cầu còn mở, chênh lệch tồn và người xử lý; liên kết được công việc lấy bù.
- [ ] Chốt quyền lấy khi ngoại tuyến, cách xử lý công việc bị thu hồi và nơi giữ hàng có xác nhận chưa được trung tâm chấp nhận.
- [ ] Kiểm được sự kiện đến muộn không tự lùi trạng thái; mọi đảo hoặc sửa xác nhận giữ dấu vết và quan hệ với bàn giao sau đó.
- [ ] Phân biệt lấy đủ với bàn giao đóng gói; truy được lượng từng dòng đến kiện, vận đơn, lần giao và đối soát COD mà không bù chéo sai lệch.

## Tóm lược áp dụng

Một xác nhận lấy đáng tin cậy phải nối được yêu cầu của dòng công việc với hàng thực tế và người đang giữ hàng. Mã hàng, lô, sê ri, số lượng và đơn vị tính cần được đối chiếu trong cùng ngữ cảnh chủ hàng, vị trí nguồn, phiên bản phân bổ và vật chứa đích. Nhật ký cần chỉ ra lượng thực sự được chấp nhận, không chỉ số lần máy đọc được nhãn.

Khi có thiếu hàng, quét trùng, mất kết nối hoặc cập nhật đến muộn, ưu tiên bảo toàn dấu vết và phần nhu cầu còn mở. Không che một chênh lệch bằng cách sửa số của công đoạn khác. Lấy đủ, đóng đủ, giao đủ và nộp đủ COD là các kết luận riêng, mỗi kết luận phải dựa trên bằng chứng đúng phạm vi.

## Tài liệu tham khảo

- [GS1 Application Identifiers](https://ref.gs1.org/ai/): tra ý nghĩa trường GTIN, lô và sê ri trong mã theo GS1; không thay thế chính sách quản lý hàng cụ thể của chủ hàng.
- [Microsoft Learn: Batch, serial, license plate, and location confirmation](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/batch-and-license-plate-confirmation): tham khảo cách một WMS phân tách các loại xác nhận và giới hạn áp dụng.
- [Microsoft Learn: Piece picking confirmation](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/piece-picking-confirmation): tham khảo quan hệ giữa quét, lượng, đơn vị tính và phạm vi hàng áp dụng. Các ví dụ và quy tắc nghiệp vụ trong bài là phương án học tập, không phải bản mô tả cấu hình bắt buộc của sản phẩm này.
