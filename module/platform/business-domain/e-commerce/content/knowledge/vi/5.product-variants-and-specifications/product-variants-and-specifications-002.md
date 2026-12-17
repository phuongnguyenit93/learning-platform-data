# Phân biệt thuộc tính mô tả với thuộc tính làm thay đổi mã hàng

> Trọng tâm là xác định khách đang chọn một cách trình bày khác của cùng mặt hàng hay đang chọn một mặt hàng có thể mua và thực hiện đơn khác. Nguyên tắc cốt lõi: phân loại thuộc tính theo cam kết bán, khả năng thay thế và cách quản lý nguồn hàng, không theo việc trường đó đang hiện dưới dạng văn bản, bộ lọc hay nút chọn.

## Mục tiêu học tập

- Phân biệt thuộc tính mô tả, thuộc tính xác định biến thể và thông tin chào bán bằng các câu hỏi nghiệp vụ kiểm chứng được.
- Quyết định khi nào cần một mã hàng riêng, khi nào chỉ cần một giá trị mô tả, và khi nào cần nhận diện lựa chọn ở cấp dòng mà không tạo thêm SKU tồn kho.
- Nối lựa chọn biến thể từ trang sản phẩm tới giỏ, bản chốt đơn, giữ hàng và xử lý trả một phần.
- Viết tiêu chí nghiệm thu cho thuộc tính đổi trước khi chốt, hai khách mua mã hàng cuối và yêu cầu đặt hoặc hoàn bị gửi lại.
- Tính giá phải trả và tiền được hoàn từ đúng biến thể cùng điều kiện đã chốt, không từ mô tả sản phẩm hiện tại.

## 1. Hai loại thuộc tính đang giải quyết hai câu hỏi khác nhau

Trong một danh mục thương mại điện tử, thuộc tính mô tả trả lời **mặt hàng có đặc điểm gì để khách hiểu và so sánh**. Thuộc tính xác định biến thể trả lời **khách chọn chính xác phiên bản nào để cửa hàng thực hiện cam kết**. Hai vai trò này có thể dùng cùng một tên trường nhưng không được xác định chỉ bằng tên.

Ví dụ, “dung tích 350 ml” có thể là thông số cố định mô tả một mẫu cốc chỉ bán đúng một dung tích. Khi cửa hàng bán cùng mẫu với hai lựa chọn 350 ml và 500 ml, có nguồn hàng và việc giao nhận riêng, dung tích trở thành một chiều xác định biến thể. Đơn vị 350 ml không tự chứng minh vai trò của trường; danh sách mặt hàng có thể chọn và hợp đồng giao dịch mới quyết định.

Trong bài này, **SKU** là mã nội bộ nhận diện một mặt hàng cửa hàng cần quản lý riêng theo chính sách danh mục và vận hành đã chọn. SKU không đồng nghĩa với tên sản phẩm, mã vạch, mã của nhà bán khác hay mã của từng chiếc riêng lẻ. Mỗi chiếc của cùng SKU còn có thể có số sê-ri riêng. Không bắt buộc mã SKU phải chứa chữ viết tắt của mọi thuộc tính.

| Đối tượng | Câu hỏi chính | Ví dụ trong cửa hàng cốc | Điều không được suy ra |
|---|---|---|---|
| Sản phẩm gốc | Nhóm nội dung chung nào được giới thiệu cùng nhau? | Cốc Mộc | Tất cả lựa chọn của sản phẩm dùng được cùng một nguồn tồn |
| Thuộc tính mô tả | Khách cần biết đặc điểm nào của mặt hàng? | Hướng dẫn rửa bằng tay, kiểu dáng trụ | Không quan trọng với cam kết chỉ vì không sinh SKU |
| Thuộc tính xác định biến thể | Lựa chọn nào phân biệt mặt hàng được đặt? | Dung tích 350/500 ml, màu trắng/xanh | Mọi tổ hợp toán học đều tồn tại hoặc đều bán được |
| SKU | Mặt hàng được quản lý bằng mã nội bộ nào? | C350-W, C350-B, C500-W | Một mã xuất hiện trên nhiều trang là nhiều lượng tồn khác nhau |
| Thông tin chào bán | Ai bán, với điều kiện thương mại nào? | Giá 180.000 đồng, mã giảm áp dụng, phạm vi giao | Giá đổi là bắt buộc tạo SKU mới |
| Cấu hình riêng của dòng | Khách yêu cầu thực hiện khác nhau điều gì? | Khắc tên “An” trên cốc C350-W | Mỗi tên khắc phải trở thành một SKU tồn kho lâu dài |

Một thuộc tính có thể cùng phục vụ tìm kiếm và xác định biến thể. Màu vừa giúp lọc kết quả, vừa giúp chọn đúng cốc cần giao. Ngược lại, đưa “hướng dẫn bảo quản” vào bộ lọc không làm nó trở thành một chiều biến thể. **Cách hiển thị không phải quy tắc nhận diện hàng hóa.**

## 2. Dùng quyết định nghiệp vụ để phân loại thuộc tính

### 2.1. Bắt đầu bằng khả năng thay thế theo điều khách đã chọn

Hãy hỏi: nếu khách đã chấp nhận lựa chọn A, kho có được giao lựa chọn B mà không cần khách đồng ý lại không?

- Nếu khách chọn áo cỡ M, giao cỡ L thường không thực hiện đúng lựa chọn dù hai áo cùng giá và cùng hình sản phẩm gốc. Cỡ là thuộc tính nhận diện biến thể trong mô hình này.
- Nếu cửa hàng sửa một lỗi chính tả trong hướng dẫn giặt nhưng áo thực tế không đổi, không cần vì lỗi chữ đó mà tạo một mã hàng khác.
- Nếu vật liệu thực tế đổi từ cotton 100% sang hỗn hợp, đây không còn là sửa cách trình bày. Phải đánh giá lại nhận diện hàng, thông tin công bố và cam kết của đơn đang mở. Không được dùng nhãn “thuộc tính mô tả” để hợp thức hóa giao hàng khác đặc tả khách đã mua.

Khả năng thay thế phải được hiểu trong phạm vi hàng, kênh, nhà bán và điều kiện đã xác nhận. Cùng tên màu “trắng” của hai mẫu khác nhau không khiến hai mặt hàng thay thế cho nhau. Hai mã của hai nhà cung cấp cũng không tự chứng minh là hai biến thể khác nhau đối với khách; có thể là hai nguồn đáp ứng cho cùng mặt hàng nếu doanh nghiệp đã xác nhận tương đương và cho phép thay nguồn.

### 2.2. Kiểm tra nhu cầu tách nguồn hàng và thực hiện đơn

Các dấu hiệu mạnh cho thấy cần nhận diện riêng gồm:

1. Phải đếm, giữ chỗ, nhập, lấy hàng hoặc đối soát số lượng riêng.
2. Khách được chọn khác biệt trước khi đặt và cửa hàng phải giao đúng lựa chọn đó.
3. Quy cách bán hoặc nội dung gói khác nhau làm thay đổi đơn vị giao và lượng cần tiêu thụ.
4. Bằng chứng chấp nhận hàng trả cần xác định được đúng phiên bản đã giao.
5. Luồng cung ứng hoặc thời gian đáp ứng riêng làm một lựa chọn có thể mua được trong khi lựa chọn khác không thể.

Không dùng một dấu hiệu duy nhất một cách máy móc. Chỉ có giá khác chưa đủ chứng minh cần SKU khác: cùng SKU có thể có giá theo khách, hợp đồng, thời điểm hoặc nhà bán. Chỉ có hai kho cũng chưa đủ: một SKU có thể có số lượng ở nhiều kho. Phải phân biệt **mã của mặt hàng** với **phân bổ nguồn đáp ứng cho mặt hàng đó**.

### 2.3. Ma trận phân loại mẫu

Bảng sau nêu bối cảnh cụ thể, không đặt quy luật cố định cho mọi ngành hàng.

| Thuộc tính hoặc dữ kiện | Bối cảnh | Cách phân loại phù hợp | Câu hỏi BA phải chốt |
|---|---|---|---|
| Cỡ áo M/L | Khách chọn cỡ, kho đếm riêng | Chiều biến thể, thường có SKU riêng | Tổ hợp cỡ–màu nào thực sự tồn tại? |
| Dung tích cốc | 350 ml và 500 ml là hai vật phẩm khác nhau | Chiều biến thể | Dung tích nào gắn với từng mã, giá và ảnh? |
| Hướng dẫn rửa | Cùng mặt hàng và quy trình đáp ứng | Thuộc tính mô tả | Hướng dẫn có đúng với mọi biến thể đang kế thừa không? |
| Khối lượng đóng gói | Ảnh hưởng tính phí giao, không phải lựa chọn mua | Dữ liệu vận hành của mặt hàng | Nằm ở sản phẩm, biến thể hay kiện thực tế? |
| Một hộp 6 chiếc | Có thể mua hộp hoặc mua chiếc | Quy cách bán cần nhận diện rõ | Hộp có mã tồn riêng hay tiêu thụ 6 chiếc từ nguồn chung? |
| Nhãn “quà tặng” | Tập trưng bày được thay đổi theo mùa | Thuộc tính phân nhóm/mô tả | Có được dùng xét ưu đãi không, xét tại thời điểm nào? |
| Giá thành viên | Cùng vật phẩm, khách có điều kiện giá riêng | Điều kiện chào bán | Quyền giá được chốt khi nào và hoàn theo căn cứ nào? |
| Tên cần khắc | Sản phẩm được xử lý sau đặt | Cấu hình dòng và yêu cầu thực hiện | Có gộp được hai cốc khắc khác tên trên một dòng không? |
| Số sê-ri | Nhận diện từng chiếc trong cùng mặt hàng | Nhận diện đơn vị vật lý | Khi giao/trả phải đối chiếu chiếc nào, không chỉ tổng SKU? |
| Chứng nhận riêng | Khách mua một cấu hình được chứng nhận cụ thể | Phải đánh giá nhận diện và truy vết theo cam kết | Bản chứng nhận thuộc mẫu, biến thể hay lô, và có được thay bằng hàng khác không? |

Kết quả phân tích không chỉ là cột “có/không tạo SKU”. Nó còn phải chỉ rõ thuộc tính được quản lý ở đâu, có hiệu lực với biến thể nào, được phép sửa lúc nào và phải lưu lại thông tin gì của lần mua.

## 3. Xác định bộ chiều biến thể mà không tạo tổ hợp giả

### 3.1. Lập danh sách mặt hàng có thể bán trước khi sinh mã

Giả sử Cốc Mộc có hai dung tích và hai màu. Không được tự suy ra có đủ bốn mặt hàng. Cửa hàng có thể chỉ bán:

| SKU | Dung tích | Màu | Tình trạng mô hình |
|---|---:|---|---|
| C350-W | 350 ml | Trắng | Mặt hàng có tồn và được bán |
| C350-B | 350 ml | Xanh | Mặt hàng có tồn và được bán |
| C500-W | 500 ml | Trắng | Mặt hàng có tồn và được bán |
| Không có SKU | 500 ml | Xanh | Tổ hợp chưa được cung ứng, không phải hàng đang hết |

Cần phân biệt ba kết quả cho khách:

- **Không có tổ hợp này:** không tồn tại một mặt hàng cho lựa chọn 500 ml–xanh.
- **Có mặt hàng nhưng hiện hết:** tồn tại SKU hợp lệ, chưa đủ khả dụng để nhận yêu cầu theo điều kiện hiện tại.
- **Có mặt hàng nhưng không bán trong phạm vi này:** SKU tồn tại nhưng bị giới hạn kênh, nơi giao hoặc thời gian bán.

Ba kết quả dẫn tới cách giải thích và phục hồi khác nhau. Không tạo SKU 500 ml–xanh với lượng bằng 0 chỉ để màn hình đủ ô rồi coi đó là dữ liệu hàng hóa thật.

### 3.2. Chốt mức lưu và kế thừa của từng thuộc tính

Một mẫu khai báo nghiệp vụ có thể gồm:

| Thuộc tính | Mức quản lý | Vai trò | Khi thiếu dữ liệu |
|---|---|---|---|
| Tên dòng sản phẩm | Sản phẩm gốc | Nội dung chung | Không đủ thông tin công bố của mẫu |
| Dung tích, màu | Biến thể | Nhận diện lựa chọn mua | Không cho đưa một lựa chọn chưa xác định vào giao dịch |
| Hướng dẫn rửa | Chung, có ngoại lệ theo biến thể nếu được phép | Mô tả sử dụng | Không tự bịa giá trị từ biến thể khác |
| Vật liệu thực tế | Mức thấp nhất có thể khác nhau | Đặc tả hàng được hứa | Nếu kế thừa sai thì phải dừng công bố hoặc chốt cho phạm vi bị ảnh hưởng |
| Giá và điều kiện giảm | Chào bán/quy tắc thương mại | Xác định tiền phải trả | Không lấy giá của biến thể đang được chọn trước đó |
| Khả dụng | SKU và nguồn được phép dùng | Khả năng cam kết số lượng | Không dùng tồn của sản phẩm gốc để che thiếu biến thể |

Quy tắc kế thừa phải nêu rõ giá trị chung áp dụng cho ai và ngoại lệ nào được phép. Nếu cốc 500 ml có cách bảo quản khác, đặt một hướng dẫn chung cho cả mẫu mà không có cơ chế ngoại lệ sẽ tạo cam kết sai dù không làm sai SKU.

### 3.3. Không dùng tên hiển thị làm khóa nghiệp vụ

Tên “xanh”, “xanh dương” hoặc “Blue” có thể được đổi để trình bày mà không đổi hàng thực tế. Vì vậy cần một nhận diện ổn định cho giá trị lựa chọn và một ánh xạ đã xác minh tới mã hàng. Không nối dòng bằng việc so chuỗi nhãn đang hiển thị.

Ngược lại, cùng nhãn “xanh” nhưng hai lô có đặc điểm không thể coi tương đương theo cam kết cũng không được gộp chỉ vì chuỗi chữ giống nhau. Khi thay đổi có ý nghĩa, doanh nghiệp phải quyết định cách quản lý phiên bản, lô hoặc mặt hàng; không để tên trường quyết định thay chính sách đó.

## 4. Nối thuộc tính với giỏ hàng, ưu đãi và giữ chỗ

### 4.1. Dòng giỏ phải xác định được mặt hàng khách chọn

Một dòng có thể lưu liên kết tới sản phẩm gốc để trình bày, nhưng thao tác tính tiền và kiểm tra khả dụng phải nhận được mặt hàng cụ thể. Tối thiểu cần phân biệt:

- Sản phẩm gốc và biến thể/mặt hàng đã chọn.
- Chào bán và nhà bán nếu giao dịch có nhiều bên bán.
- Đơn vị bán, số lượng và các cấu hình làm thay đổi nội dung thực hiện.
- Phiên bản giỏ hoặc căn cứ kiểm tra để biết yêu cầu đang áp dụng cho bộ lựa chọn nào.
- Giá và ưu đãi đang ước tính hay đã được chấp nhận.

Nếu khách đổi từ C350-W sang C500-W, đó là đổi mặt hàng của dòng, không phải sửa một nhãn màu/dung tích trên cùng nội dung yêu cầu. Giá, điều kiện giảm, nguồn hàng, phí giao và quyền lợi liên quan phải được kiểm tra lại theo mô hình đã công bố.

### 4.2. Thuộc tính mô tả vẫn có thể là căn cứ xét ưu đãi

Nhãn trưng bày, thương hiệu hoặc ngành hàng có thể được chương trình dùng để xác định tập hàng đủ điều kiện. Khi đó chúng có tác động thương mại nhưng chưa chắc là chiều sinh SKU. Cần tách hai quyết định:

1. Thuộc tính có tham gia nhận diện mặt hàng không?
2. Thuộc tính có được quy tắc giá hoặc ưu đãi tham chiếu không, và tham chiếu ở thời điểm nào?

Ví dụ “nhãn quà tặng” không tạo thêm nguồn tồn cho C350-W. Nếu mã giảm chỉ áp cho hàng có nhãn đó, việc bỏ nhãn trước khi khách chấp nhận có thể làm thay đổi giá ước tính. Sau khi đơn đã chốt, không tự tính lại tiền hoàn từ nhãn hiện tại; phải dùng căn cứ đã được chấp nhận và chính sách điều chỉnh của giao dịch gốc.

### 4.3. Giữ đúng SKU, không giữ thay bằng tổng sản phẩm

C350-W còn 0 không được xem là đủ chỉ vì C500-W còn 2. Hai mặt hàng không thay thế cho nhau nếu khách chưa đồng ý. Tương tự, một C350-B xuất hiện trong hai bộ sưu tập không trở thành hai chiếc khả dụng.

Lượng được giữ phải nối được với nguồn thực hiện của đúng SKU. Nếu một SKU được chia qua hai kho, hệ thống có thể có hai phân bổ kho dưới cùng dòng thương mại. Điều đó không tự làm dòng được hưởng mã giảm hai lần hoặc tăng số lượng khách được trả.

Với chiếc cuối, điều kiện nghiệm thu cần kiểm chứng kết quả: tổng lượng giữ hợp lệ không vượt phần khả dụng, không có hai cam kết bán cùng dùng một đơn vị nguồn. Tắt nút mua trên một màn hình không đủ vì khách khác có thể đang dùng một phiên cũ.

### 4.4. Yêu cầu gửi lại phải giữ nguyên nghĩa lựa chọn

Cùng mã yêu cầu và cùng nội dung giao dịch phải nối về giao dịch ban đầu, không tạo thêm đơn hoặc giữ thêm hàng. Nếu khách dùng lại mã đó nhưng đổi dung tích từ 350 ml sang 500 ml, đây là nội dung khác. Không được coi là một lần gửi lại hợp lệ rồi âm thầm sửa đơn gốc, cũng không tự tạo một giao dịch mới có tác động tiền ngoài kiểm soát.

Quy tắc chống trùng cần áp dụng tới đúng ý định, chủ thể và phạm vi giao dịch. Hai khách độc lập cùng mua một SKU không phải yêu cầu trùng. Cũng không gộp hai dòng khắc tên khác nhau chỉ vì chúng dùng cùng một SKU cốc trơn để sản xuất.

```mermaid
flowchart TD
    A["Khách chọn đặc điểm trên trang sản phẩm"] --> B["Xác định vai trò của lựa chọn"]
    B --> C{"Có làm đổi mặt hàng được cam kết?"}
    C -->|Có| D["Ánh xạ tới biến thể và SKU hợp lệ"]
    C -->|Không| E["Giữ đúng mô tả hoặc cấu hình dòng theo phạm vi"]
    D --> F["Kiểm tra chào bán và căn cứ ưu đãi"]
    E --> F
    F --> G["Đưa bản tính và điều kiện cho khách xác nhận"]
    G --> H["Giữ đúng nguồn hàng của SKU được chọn"]
    H --> I{"Giữ đủ theo chính sách đơn?"}
    I -->|Không| J["Không hứa giao sai biến thể và xử lý phần đã giữ"]
    I -->|Có| K["Chốt dòng đơn cùng lựa chọn và phân bổ tiền"]
    K --> L["Giao đúng hàng rồi xử lý hậu mãi theo dòng gốc"]
```

## 5. Thay đổi thuộc tính không được làm mất lịch sử cam kết

### 5.1. Phân biệt sửa thông tin với đổi hàng thực tế

| Thay đổi | Cách phân tích | Tác động với đơn đã phát sinh |
|---|---|---|
| Sửa lỗi gõ “350m l” thành “350 ml” | Sửa trình bày, không đổi dung tích thực tế | Không biến thành một lựa chọn mua mới; giữ dấu vết cần thiết |
| Đổi tên màu “trắng sữa” thành “trắng” cho cùng vật phẩm đã xác minh | Có thể là đổi nhãn hiển thị | Không đổi quan hệ mặt hàng hoặc nguồn hoàn tiền chỉ theo tên mới |
| Thực tế đổi từ 350 ml sang 500 ml | Đổi đặc tả vật phẩm | Không thay hàng khách đã chốt bằng cách ghi đè dữ liệu trên SKU cũ |
| Thêm màu mới có tồn riêng | Bổ sung mặt hàng/biến thể hợp lệ | Không gán màu mới vào đơn cũ chưa có lựa chọn này |
| Đổi giá theo đợt bán | Đổi chào bán, chưa đủ căn cứ tạo SKU mới | Giá của đơn cũ vẫn theo căn cứ giao dịch và chính sách đã chốt |
| Ngừng một SKU | Thay đổi khả năng nhận đơn mới | Đơn và hậu mãi cũ vẫn phải truy được đúng SKU đã giao |

Một thay đổi được phép áp dụng cho danh mục hiện tại không tự có quyền áp dụng hồi tố cho mọi giao dịch. Nếu phát hiện mô tả cũ sai tới mức ảnh hưởng quyền lợi, cần luồng xử lý có chủ sở hữu cho các đơn bị ảnh hưởng; không xóa dấu vết để báo cáo trông nhất quán.

### 5.2. Bản chốt cần đủ để giải thích hàng và tiền

Không bắt buộc sao chép toàn bộ nội dung trang sản phẩm vào từng đơn. Tuy nhiên, phải giữ được các dữ kiện cần chứng minh khách đã chọn gì, số lượng nào đã cam kết, điều kiện giá và ưu đãi nào được chấp nhận. Có thể thực hiện bằng dữ liệu chốt và tham chiếu phiên bản còn truy xuất được, miễn không bị thay bởi cấu hình hiện tại.

Ví dụ, hoàn một C350-W phải xác định được lượng đã giao, lượng đã chấp nhận trả, lượng đang được dành cho yêu cầu trả khác và phần tiền còn được hoàn của dòng đó. Không tìm theo chuỗi “Cốc Mộc trắng” rồi lấy giá mới, vì tên ấy có thể đồng thời xuất hiện ở nhiều dung tích.

Khi nhận hàng trả, việc hoàn tiền không tự chứng minh hàng có thể bán lại. Kho còn phải kiểm tra đúng biến thể, tình trạng hàng và chính sách nhập lại. Hàng trả C350-W không được cộng vào khả dụng C350-B để bù một đơn đang thiếu màu xanh.

## 6. Ví dụ hoàn chỉnh: chọn đúng biến thể rồi trả một phần

### 6.1. Danh mục và chính sách giả định

Cửa hàng Mộc bán sản phẩm gốc **P-CUP — Cốc Mộc** với ba SKU. Đây là bộ dữ kiện học tập, không phải chính sách mặc định của một nền tảng.

| SKU | Dung tích | Màu | Đơn giá trước giảm | Căn cứ ưu đãi |
|---|---:|---|---:|---|
| C350-W | 350 ml | Trắng | 180.000 đồng | Giảm 10% tiền hàng của SKU dung tích 350 ml |
| C350-B | 350 ml | Xanh | 180.000 đồng | Cùng chính sách giảm 10% |
| C500-W | 500 ml | Trắng | 240.000 đồng | Không đủ điều kiện giảm theo dung tích |

Thuộc tính mô tả chung gồm kiểu dáng trụ và hướng dẫn rửa bằng tay. Dung tích và màu xác định biến thể. Không cung ứng tổ hợp 500 ml–xanh. Khách mua theo chiếc, không có khắc tên trong giao dịch này.

Giả định về tồn trước giao dịch:

| SKU | Kho | Tồn vật lý | Đã dành cho giao dịch khác | Cách ly | Khả dụng cho ca này |
|---|---|---:|---:|---:|---:|
| C350-W | K-Bắc | 2 | 1 | 0 | 1 |
| C350-W | K-Nam | 1 | 0 | 0 | 1 |
| C350-B | K-Bắc | 1 | 0 | 0 | 1 |
| C350-B | K-Nam | 0 | 0 | 0 | 0 |
| C500-W | K-Bắc | 0 | 0 | 0 | 0 |
| C500-W | K-Nam | 2 | 0 | 0 | 2 |

Ca thành công dưới đây giả định chưa có người khác giữ chiếc C350-B cuối. Không lấy nhánh tranh chiếc cuối ở phần ngoại lệ cộng vào ca thành công.

Chính sách bổ sung:

- Đơn chỉ được chấp nhận khi giữ đủ mọi dòng. Phân bổ hai kho không làm phát sinh dòng thương mại mới.
- Phí giao đã được xác định cho cả đơn là 40.000 đồng; không tham gia nền tính giảm 10%.
- Khách trả trước toàn bộ. “Đã thu” chỉ ghi khi có kết quả tiền hợp lệ, không ghi từ việc mở màn hình thanh toán.
- Sau khi đã nhận hàng, khách được chấp nhận trả một chiếc trong ca mẫu; hoàn theo tiền hàng thực trả của chiếc đó. Không hoàn phí giao, không tính lại giảm của hàng giữ lại.
- Mỗi lần đặt và mỗi nghĩa vụ hoàn có nhận diện riêng để lần gửi lại không tạo tác động trùng.

### 6.2. Bản tính được khách chấp nhận

Giỏ C-21 có ba dòng:

| Dòng | SKU và lựa chọn | Lượng | Tiền trước giảm | Giảm 10% | Tiền hàng khách trả |
|---|---|---:|---:|---:|---:|
| L1 | C350-W, 350 ml, trắng | 2 | 360.000 | 36.000 | 324.000 |
| L2 | C350-B, 350 ml, xanh | 1 | 180.000 | 18.000 | 162.000 |
| L3 | C500-W, 500 ml, trắng | 1 | 240.000 | 0 | 240.000 |
| **Tổng** | **4 chiếc** | **4** | **780.000** | **54.000** | **726.000** |

Cộng phí giao 40.000 đồng, tổng phải trả là **766.000 đồng**. Hai chiếc L1 có cùng căn cứ giá, nên mỗi chiếc thực trả **162.000 đồng**.

Không áp giảm 10% cho L3 chỉ vì nó cùng P-CUP hoặc cùng màu trắng với L1. Điều kiện của ví dụ là dung tích 350 ml, không phải mọi hàng thuộc sản phẩm gốc.

### 6.3. Nhật ký đầu-cuối cần quan sát được

| Mốc | Kết quả hàng và lựa chọn | Kết quả tiền và cam kết |
|---|---|---|
| Khách chọn giỏ | L1, L2, L3 nhận diện đúng SKU; ảnh và dung tích tương ứng | Khách thấy tổng 766.000 và chính sách trả đã nêu |
| Gửi R-21 | Nội dung yêu cầu gắn với phiên bản giỏ đã xác nhận | Chưa suy ra đã thu tiền chỉ vì hệ thống nhận yêu cầu |
| Giữ đủ hàng | L1 giữ 1 trắng ở K-Bắc và 1 trắng ở K-Nam; L2 giữ 1 xanh ở K-Bắc; L3 giữ 1 cốc lớn ở K-Nam | Chấp nhận đơn O-21 theo chính sách chốt đủ; không tạo hai lần giảm cho L1 |
| Khách gửi lại R-21 | Nối về O-21 hoặc tiến độ của cùng yêu cầu | Không sinh đơn mới, giữ thêm hoặc thu thêm |
| Có kết quả thu hợp lệ | Giữ hàng tiếp tục theo luồng thực hiện đã chốt | Đã thu 766.000 đúng một lần |
| Kho giao theo hai phân bổ | Mỗi phần lượng nối đúng SKU và dòng; khách nhận đủ 4 chiếc | Hoàn thành giao không tự xóa quyền hậu mãi |
| Khách yêu cầu trả 1 C350-W | Yêu cầu T-21 gắn L1, lượng 1; không chuyển sang cốc xanh hoặc cốc lớn | Quyền hoàn của phần được duyệt là 162.000 đồng |
| Khởi tạo hoàn F-21 | Lượng 1 được dành cho đúng yêu cầu đang xử lý, không cho yêu cầu khác dùng chồng | Đang hoàn 162.000; chưa thông báo đã hoàn trước bằng chứng cuối |
| Có kết quả hoàn thành | L1 đã trả 1/2; L2 và L3 không đổi; hàng trả chờ kiểm tra tình trạng theo quy trình kho | Đã hoàn 162.000; thu ròng còn 604.000 đồng |

Kiểm tra độc lập số tiền sau hoàn: một trắng 162.000 + một xanh 162.000 + một cốc lớn 240.000 + phí giao 40.000 = **604.000 đồng**. Không lấy 766.000 chia 4 vì phí giao và điều kiện giảm khác nhau giữa các mặt hàng.

### 6.4. Sản phẩm BA bàn giao và lý do thiết kế

1. **Bảng ánh xạ lựa chọn–SKU:** ba tổ hợp hợp lệ, một tổ hợp không cung ứng; giúp kiểm thử không chọn nhầm cốc lớn màu xanh không tồn tại.
2. **Quy tắc tiền theo dòng:** điều kiện dung tích quyết định giảm, phân bổ tiền của từng chiếc L1 rõ ràng; giúp hoàn đúng 162.000 thay vì giá niêm yết 180.000.
3. **Bảng giữ theo kho dưới dòng:** tổng giữ L1 là 2 nhưng phân bổ 1+1; giúp chứng minh nguồn đáp ứng mà không nhân đôi dòng giá hoặc quyền trả.
4. **Bảng trạng thái tiền và hậu mãi tách biệt:** duyệt trả, đang hoàn và đã hoàn có bằng chứng khác nhau; giúp tránh cả hoàn trùng lẫn đóng nghĩa vụ sớm.
5. **Dữ liệu chốt không phụ thuộc danh mục hiện tại:** đổi tên màu hoặc giá sau mua không làm L1 thành một SKU khác và không thay công thức hoàn đã chốt.

### 6.5. Các nhánh ngoại lệ độc lập

**Nhánh A — C350-B cuối đã được khách khác giữ:** O-21 không được chấp nhận thành công đủ ba dòng. Theo chính sách toàn giỏ của ví dụ, những phần đã giữ cho yêu cầu này phải được xử lý giải phóng; không giao C350-W thay C350-B. Nếu xuất hiện khoản tiền đã thu hoặc kết quả tiền chưa rõ, phải theo dõi và xử lý chính khoản đó, không chỉ báo “hết hàng” rồi bỏ quên tiền.

**Nhánh B — Khách đổi L2 thành C500-W trước khi xác nhận:** giỏ mới gồm 2 C350-W và 2 C500-W. Tiền hàng là 324.000 + 480.000 = 804.000; cộng phí giao giả định vẫn 40.000 thành **844.000 đồng**. Cần khách xác nhận bản mới và kiểm tra lại giữ đủ hai cốc lớn; không thu 844.000 từ sự chấp nhận bản 766.000 cũ.

**Nhánh C — Cùng R-21 nhưng đổi dung tích của L2:** phải phát hiện xung đột nội dung so với yêu cầu gốc, không đổi O-21 âm thầm. Kết quả của R-21 cũ vẫn gắn đúng nội dung đã tiếp nhận; khách muốn đổi cần đi qua luồng thay đổi được phép hoặc một ý định mới theo quy tắc của hệ thống.

**Nhánh D — Sau giao, trang sản phẩm đổi giá C350-W thành 195.000 đồng:** tiền hoàn của một chiếc L1 trong chính sách mẫu vẫn là 162.000 đồng. Nếu mô tả mới cho biết hàng thực tế đã đổi vật liệu, cần phân biệt mặt hàng mới với hàng cũ; không dùng việc chỉnh danh mục để xóa căn cứ khách đã mua hoặc chấp nhận mọi hàng trả như cùng một mặt hàng.

## 7. Tiêu chí nghiệm thu theo mặt hàng và thuộc tính

### AC1 — Không sinh tổ hợp không cung ứng

**Given** sản phẩm chỉ có C350-W, C350-B và C500-W, **When** khách chọn dung tích 500 ml, **Then** lựa chọn xanh không thể được đưa vào giỏ như một mặt hàng hợp lệ. Hệ thống giải thích tổ hợp không cung ứng, không giả vờ rằng kho chỉ đang hết một SKU chưa tồn tại.

### AC2 — Giá và giảm đi cùng biến thể đã chọn

**Given** L2 đang là C350-B được giảm 10%, **When** khách đổi sang C500-W, **Then** bản tính mới không giữ mức giảm của dung tích 350 ml; khách được thấy và xác nhận tổng mới trước khi tạo cam kết theo bản đó.

### AC3 — Một mặt hàng qua nhiều trang không nhân tồn

**Given** C350-B còn đúng 1 khả dụng và xuất hiện ở hai danh mục, **When** hai khách độc lập cùng mua chiếc đó, **Then** tổng lượng giữ hợp lệ không vượt 1. Không coi lối vào từ hai trang là hai nguồn hàng khác nhau.

### AC4 — Không thay biến thể khi thiếu hàng

**Given** khách chấp nhận mua màu xanh nhưng chỉ còn trắng khả dụng, **When** hệ thống kiểm tra thực hiện, **Then** không tự chuyển dòng sang trắng chỉ vì cùng mẫu và giá. Luồng thất bại hoặc đề xuất thay thế phải có kết quả rõ theo chính sách; thay thế chỉ có hiệu lực khi đạt điều kiện đồng ý tương ứng.

### AC5 — Gửi lại phải giữ đúng ý nghĩa giao dịch

**Given** R-21 đã được tiếp nhận với ba dòng của bản 766.000 đồng, **When** cùng khách gửi lại R-21 cùng nội dung, **Then** nối về kết quả gốc, không tạo thêm giữ hoặc thu. Cùng mã nhưng đổi SKU hay lượng phải bị nhận diện là nội dung khác, không được âm thầm sửa giao dịch cũ.

### AC6 — Thay mô tả không thay lịch sử dòng

**Given** O-21 đã được chấp nhận, **When** cửa hàng sửa nhãn trình bày “trắng sữa” thành “trắng” cho cùng vật phẩm, **Then** quan hệ L1–SKU, lượng và phân bổ giảm của đơn không đổi; người xử lý hậu mãi vẫn truy được lựa chọn đã chốt.

### AC7 — Trả một phần theo đúng mặt hàng và phần lượng

**Given** L1 giao 2 C350-W, chưa trả và chưa có yêu cầu khác dành lượng, **When** chấp nhận trả 1 chiếc, **Then** nghĩa vụ hoàn của ca mẫu là 162.000 đồng và lượng còn có thể xét trả giảm tương ứng. L2, L3 cùng các phân bổ tiền của chúng không bị hoàn theo.

### AC8 — Không đồng nhất gửi lại với một quyền hoàn mới

**Given** F-21 đang xử lý hoặc đã hoàn 162.000 đồng cho một chiếc L1, **When** sự kiện hoặc yêu cầu cùng nghĩa vụ được gửi lại, **Then** không tạo một khoản hoàn thứ hai. Một yêu cầu khác muốn trả cùng phần lượng phải được kiểm tra lượng đang dành và tiền còn được hoàn; không chỉ đổi mã là có thêm quyền hoàn.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách sửa trong bản phân tích |
|---|---|---|
| Mọi trường trong danh sách “thuộc tính” đều được tạo thành biến thể | Sinh hàng nghìn tổ hợp không tồn tại, khó vận hành và kiểm chứng | Lập danh sách mặt hàng thực có, chọn chiều phân biệt bằng cam kết và nguồn hàng |
| Mọi khác biệt không làm đổi giá đều là mô tả | Hai cỡ cùng giá dùng chung tồn, giao nhầm lựa chọn | Kiểm tra khả năng thay thế và nhu cầu giữ/đếm riêng, không chỉ so giá |
| Thuộc tính mô tả không cần giữ căn cứ ở đơn | Không chứng minh được đặc tả hoặc quyền ưu đãi khách đã chấp nhận | Chọn dữ liệu chốt và phiên bản cần truy vết theo rủi ro hàng, tiền và hậu mãi |
| Sản phẩm gốc còn tồn là được nhận mọi màu/cỡ | Cam kết chiếc không tồn tại hoặc đang hết trong khi biến thể khác còn | Kiểm tra đúng SKU và nguồn được phép dùng của lựa chọn hiện tại |
| Một SKU ở hai kho hoặc hai danh mục thành hai mặt hàng bán khác nhau | Tăng giảm sai, giữ trùng hoặc nhân số lượng | Tách phân loại/trưng bày, SKU và phân bổ nguồn; mỗi lớp có nhận diện riêng |
| Đổi tên màu là đổi mọi quan hệ lịch sử, hoặc đổi hàng thực tế mà vẫn giữ nguyên nghĩa mã cũ | Hoàn/giao dựa trên cấu hình không còn phản ánh hàng đã mua | Phân biệt sửa nhãn với đổi đặc tả, quản lý hiệu lực và cam kết của đơn cũ |
| Mọi nội dung khắc riêng đều sinh một SKU tồn kho mới | Danh mục phình theo từng đơn mà vẫn có thể gộp sai yêu cầu thực hiện | Giữ SKU đầu vào và nhận diện cấu hình dòng phù hợp; chốt quy tắc tách/gộp và trả |
| Hoàn theo giá hiện tại của sản phẩm gốc | Hoàn vượt hoặc thiếu vì các biến thể có giá và ưu đãi khác nhau | Truy dòng gốc, phần lượng, phân bổ giảm và các nghĩa vụ hoàn đang mở |

## Bài thực hành

### Bài 1 — Chọn vai trò cho thuộc tính theo bối cảnh

Một cửa hàng bán mẫu áo A với cỡ M/L, màu trắng/đen. Chỉ có ba tổ hợp: M–trắng, L–trắng và L–đen; mỗi tổ hợp được đếm và lấy hàng riêng. Hai màu cùng giá. Trên trang còn có hướng dẫn “giặt mặt trái”, nhãn bộ sưu tập “Đi làm” và lựa chọn thêu tên sau khi đặt. Bộ sưu tập có thể được dùng xét mã giảm nhưng không có nguồn tồn riêng. Tên thêu không có sẵn trong kho; hai chiếc thêu khác tên phải được thực hiện khác nhau.

Hãy lập bảng: dữ kiện nào xác định biến thể/SKU, dữ kiện nào mô tả hoặc phân nhóm, dữ kiện nào thuộc cấu hình dòng. Nêu cách xử lý M–đen và giải thích vì sao cùng giá không đủ để gộp hai màu vào một nguồn tồn.

### Bài 2 — Tính giá và hoàn theo đúng dung tích

Một đơn độc lập có 3 cốc X350 giá 200.000 đồng/chiếc và 1 cốc X500 giá 300.000 đồng/chiếc. Giảm 10% chỉ cho X350, không cộng ưu đãi khác. Phí giao 25.000 đồng; khách đã thanh toán và nhận đủ. Chính sách mẫu cho phép trả một X350, không hoàn phí giao và không tính lại giảm của hàng giữ lại. Chưa có yêu cầu trả hoặc hoàn nào khác. Sau mua, giá X350 đổi thành 220.000 đồng.

Hãy lập bảng tiền theo dòng, tổng đã thu, tiền được hoàn cho một X350 và khoản thu ròng sau khi hoàn thành. Nêu dữ liệu cần kiểm tra trước khi chấp nhận yêu cầu và vì sao không dùng giá mới hoặc bình quân tổng tiền toàn đơn.

### Bài 3 — Viết nghiệm thu cho chiếc cuối và cấu hình bị đổi

SKU T-M còn đúng 1 chiếc khả dụng; T-L còn 4 chiếc nhưng không được thay T-M nếu khách chưa đồng ý. Khách A gửi R-A mua 1 T-M, khách B gửi R-B mua 1 T-M độc lập. Chỉ yêu cầu giữ hàng thành công mới đủ điều kiện khởi tạo thu. Sau đó A gửi lại R-A cùng nội dung. Ở một nhánh kiểm thử khác, A dùng lại R-A nhưng đổi thành T-L. Các nhánh không cộng dồn. Chưa có yêu cầu nào giữ hàng trước khi kiểm thử.

Hãy viết ít nhất ba tiêu chí Given–When–Then: tranh chiếc cuối, gửi lại cùng nội dung và dùng lại mã với mặt hàng khác. Nêu các kết quả hợp lệ tùy yêu cầu nào giữ được trước; không mặc định A thắng vì tên A được kể trước.

### Bài 4 — Bàn giao thuộc tính khi hai cấu hình dòng và khoản hoàn cùng tồn tại

Một giao dịch độc lập bán hai bình ST-500-W, mỗi bình có dung tích thực 500 ml, màu trắng, giá hàng 250.000 đồng. Khách chọn khắc “An” trên chiếc thứ nhất và “Bình” trên chiếc thứ hai; mỗi dịch vụ khắc giá 20.000 đồng, được thực hiện sau đặt và không có SKU tồn riêng. Hai chiếc dùng cùng SKU bình nền nhưng phải truy được cấu hình từng chiếc. Giảm 10% chỉ áp lên tiền bình, không áp lên dịch vụ khắc hoặc phí giao 30.000 đồng. Khách đã trả đủ và nhận cả hai chiếc đúng cấu hình.

Chính sách giả định: hai bình đều có thể được xét trả; khi được duyệt, hoàn tiền hàng thực trả của đúng chiếc, không hoàn dịch vụ khắc đã thực hiện hoặc phí giao, không tính lại ưu đãi hàng giữ lại. Đã duyệt trả chiếc khắc “An” và tạo F1 đang hoàn, chưa có kết quả hoàn thành. Lượng của chiếc này đã được dành riêng cho yêu cầu đó; chiếc “Bình” chưa có yêu cầu trả nào. Sau đó danh mục đổi nhãn màu từ “trắng” thành “trắng kem” nhưng vật phẩm không đổi, đồng thời chuẩn bị đưa bình dung tích thực 600 ml vào bán. Khách gửi thêm R2 khác mã nhưng vẫn yêu cầu hoàn chiếc “An”.

Hãy bàn giao: (a) bảng phân loại dung tích, màu/nhãn màu, hướng dẫn rửa và tên khắc; (b) bảng tiền tại thời điểm F1 đang xử lý và sau khi F1 được xác nhận hoàn thành; (c) cách xử lý R2 và quyền còn có thể xét trả của chiếc “Bình”; (d) ba tiêu chí Given–When–Then bảo vệ nhận diện, lượng và tiền. Không coi thay nhãn màu là thay hàng thực tế, không gộp hai tên khắc thành cùng nội dung thực hiện và không coi khoản hoàn đang xử lý là đã hoàn thành.

<details>
<summary>Gợi ý đối chiếu bài thực hành</summary>

**Bài 1:** Cỡ và màu là các chiều biến thể trong mô hình đã cho vì khách chọn và kho phải giao đúng mặt hàng; ba SKU tương ứng ba tổ hợp thực có. M–đen là tổ hợp không cung ứng, không tự sinh một mã tồn bằng 0. Hướng dẫn giặt là mô tả sử dụng nhưng vẫn phải đúng với hàng; “Đi làm” là phân nhóm, có thể là căn cứ ưu đãi mà không sinh nguồn tồn. Tên thêu là cấu hình yêu cầu của dòng: cùng áo nền có thể phải tách dòng hoặc tách chi tiết thực hiện để không thêu nhầm. Cùng giá chỉ cho biết một phần điều kiện thương mại, không làm hai màu thay thế được nhau hoặc khiến kho có thể lấy màu khác.

| Dữ kiện | Kết quả phân loại | Điều cần bảo vệ |
|---|---|---|
| Cỡ M/L và màu trắng/đen | Hai chiều xác định ba biến thể thực có | Ánh xạ đúng M–trắng, L–trắng, L–đen; không sinh M–đen giả |
| Hướng dẫn “giặt mặt trái” | Mô tả sử dụng | Hướng dẫn đúng với áo đã bán, không tự tạo nguồn tồn |
| Bộ sưu tập “Đi làm” | Phân nhóm có thể được quy tắc ưu đãi tham chiếu | Giữ căn cứ ưu đãi theo thời điểm chốt, không nhân hàng vì nhiều tập |
| Tên thêu | Cấu hình dòng/phần lượng | Giao đúng tên cho từng chiếc dù cùng SKU áo nền |

**Bài 2:** X350 có tiền trước giảm 600.000 đồng, giảm 60.000, thực trả 540.000; mỗi chiếc 180.000. X500 thực trả 300.000. Tổng tiền hàng 840.000; cộng phí giao 25.000, đã thu **865.000 đồng**. Hoàn một X350 là **180.000 đồng**; khi hoàn thành, thu ròng **685.000 đồng** = hai X350 giữ lại 360.000 + X500 300.000 + phí giao 25.000. Cần kiểm tra đúng SKU/dòng, lượng đã giao, lượng chưa trả hoặc chưa dành cho yêu cầu đang xử lý, chính sách và phần tiền còn có thể hoàn. Giá mới 220.000 không phải căn cứ khách đã trả; bình quân 865.000/4 cũng trộn hàng khác giá với phí giao không được hoàn.

**Bài 3:** Có hai nhánh thắng hợp lệ: R-A giữ T-M thì R-B không giữ được, hoặc R-B giữ thì R-A không giữ được. Tổng giữ T-M không vượt 1; không tự lấy T-L bù thiếu. Với cùng R-A và cùng nội dung, hệ thống trả giao dịch/kết quả gốc hoặc trạng thái đang xử lý, không thêm đơn, giữ hoặc thu. Quy tắc này đúng cả khi R-A đã thành công hoặc đã bị từ chối vì hết hàng. Dùng lại R-A đổi sang T-L là xung đột nội dung, không âm thầm sửa yêu cầu gốc hoặc khởi tạo một khoản thu mới. Nếu khách muốn chọn T-L, cần luồng thay đổi hay ý định mới được xác nhận; lượng T-L còn phải kiểm tra ở thời điểm đó.

1. **Given** T-M còn một chiếc và chưa được giữ, **When** R-A và R-B cùng được xử lý, **Then** chỉ một yêu cầu giữ T-M thành công, tổng giữ không vượt một và chỉ bên giữ thành công mới đủ điều kiện khởi tạo thu; không tự thay T-L.
2. **Given** R-A đã được tiếp nhận với nội dung mua T-M, **When** A gửi lại cùng R-A và nội dung đó, **Then** trả kết quả hoặc tiến độ cũ mà không tạo tác động giữ, đơn hay tiền mới, kể cả kết quả cũ là hết hàng.
3. **Given** R-A đã gắn với nội dung T-M, **When** A dùng lại R-A cho T-L trong nhánh độc lập, **Then** báo xung đột nội dung, không sửa yêu cầu gốc và không tự thu cho một giao dịch mới chưa được xác nhận.

**Bài 4:** Bảng phân loại cần giữ riêng vai trò nhận diện với nhãn trình bày:

| Dữ kiện | Vai trò trong tình huống | Căn cứ phải giữ |
|---|---|---|
| Dung tích thực 500 ml | Đặc tả nhận diện mặt hàng đã bán | Hai chiếc đã mua đều là 500 ml; không ghi đè thành 600 ml từ danh mục mới |
| Màu trắng và nhãn “trắng kem” | Màu tham gia nhận diện ST-500-W; đổi nhãn chỉ là trình bày khi vật phẩm đã được xác minh không đổi | Nhận diện màu/SKU ổn định và lựa chọn đã chốt; không dò lịch sử chỉ bằng chuỗi nhãn mới |
| Hướng dẫn rửa | Thuộc tính mô tả cần phù hợp vật phẩm | Hướng dẫn có hiệu lực cho đúng hàng; không tự sinh SKU chỉ vì sửa câu chữ |
| Khắc “An” hoặc “Bình” | Cấu hình thực hiện theo chiếc/dòng, không phải hai SKU bình nền | Liên kết cấu hình với đúng phần lượng; cùng SKU không đủ để gộp hai yêu cầu khắc |
| Bình thực 600 ml sắp bán | Mặt hàng có đặc tả khác cần được doanh nghiệp nhận diện riêng phù hợp | Không biến bình 500 ml trong đơn cũ thành 600 ml bằng cách sửa dữ liệu dùng chung |

Tiền bình trước giảm là 500.000 đồng, giảm 50.000, còn 450.000 đồng, tương đương **225.000 đồng mỗi chiếc**. Cộng khắc 40.000 và phí giao 30.000, tổng đã thu là **520.000 đồng**.

| Khoản đối soát | F1 đang xử lý | F1 đã hoàn thành, chưa có yêu cầu mới được duyệt |
|---|---:|---:|
| Tổng đã thu thành công | 520.000 | 520.000 |
| Hoàn thành công cho chiếc “An” | 0 | 225.000 |
| Khoản đang hoàn theo F1 | 225.000 | 0 |
| Tiền thu ròng theo kết quả tiền đã xác nhận | 520.000 | 295.000 |
| Tiền hàng chiếc “Bình” còn có thể xét trả nếu đủ điều kiện | 225.000 | 225.000 |

Sau khi F1 hoàn thành, 295.000 đồng còn lại gồm bình “Bình” 225.000 + hai dịch vụ khắc đã thực hiện 40.000 + phí giao 30.000. Khi F1 còn chờ, không lấy 295.000 làm số thu ròng thực tế và không thông báo khách đã nhận 225.000 đồng.

R2 có mã khác nhưng trùng chiếc “An” đang dành cho yêu cầu được duyệt, nên không được tạo nghĩa vụ hoàn mới cho cùng phần lượng. Có thể liên kết R2 tới hồ sơ F1 và phản hồi tiến độ theo thiết kế, nhưng việc đó không tạo thêm quyền hoàn. Chiếc “Bình” là phần lượng khác còn có thể được xét; chưa có yêu cầu và phê duyệt thì chưa phát sinh nghĩa vụ hoàn thứ hai.

Ba tiêu chí mẫu:

1. **Given** hai chiếc ST-500-W đã chốt cấu hình khắc khác nhau, **When** đổi nhãn màu hoặc công bố bình 600 ml, **Then** cả hai chiếc cũ vẫn truy được dung tích 500 ml, cấu hình riêng và tiền hàng 225.000 đồng/chiếc; không tự thay hàng hoặc tính lại ưu đãi.
2. **Given** một chiếc “An” đã được dành cho yêu cầu đang hoàn F1, **When** R2 khác mã yêu cầu hoàn chính chiếc đó, **Then** không dành lượng hoặc khởi tạo thêm 225.000 đồng; chiếc “Bình” không bị đánh dấu đã trả thay.
3. **Given** F1 đang xử lý, **When** nhận kết quả hoàn thành hợp lệ rồi nhận lại cùng kết quả, **Then** tổng hoàn thành công chỉ tăng một lần lên 225.000 đồng, thu ròng còn 295.000 và không tăng tồn bán được nếu kho chưa xác nhận điều kiện nhập lại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một trường xuất hiện dưới dạng nút chọn trên trang không đủ chứng minh rằng mỗi giá trị phải sinh SKU?
2. Thuộc tính không tạo SKU có thể ảnh hưởng giá hoặc quyền hoàn không? Cần tách những quyết định nào?
3. Vì sao một mặt hàng có ở hai kho không tự trở thành hai biến thể, còn hai màu cùng giá vẫn có thể cần quản lý riêng?
4. Đổi nhãn màu và đổi dung tích thực tế khác nhau thế nào đối với một đơn đã được chấp nhận?
5. Vì sao xác nhận hoàn tiền cho một chiếc chưa đủ căn cứ làm tăng tồn khả dụng của SKU đó?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Kiểu hiển thị là cách thu lựa chọn, không phải hợp đồng hàng hóa.** Nút có thể chọn gói quà, dịch vụ khắc hoặc điều kiện khác không có nguồn tồn riêng. Cần kiểm tra khách được hứa gì, khả năng thay thế và cách đếm/giữ/thực hiện trước khi chọn mô hình SKU.
2. **Có.** Nhãn phân nhóm có thể được quy tắc giảm giá tham chiếu; cấu hình khắc có thể phát sinh phí và điều kiện trả riêng. Phải tách nhận diện mặt hàng khỏi điều kiện thương mại, đồng thời lưu căn cứ tiền và chính sách đã chốt để hậu mãi không dùng dữ liệu hiện tại thay lịch sử.
3. **Kho là nguồn đáp ứng, màu có thể là lựa chọn hàng hóa không thay thế được.** Một SKU ở hai kho có thể có hai phân bổ dưới cùng dòng và cùng tiền hàng. Hai màu cùng giá vẫn cần được nhận diện, giữ và giao đúng lựa chọn khi khách chưa cho phép thay thế.
4. **Đổi nhãn có thể không đổi vật phẩm; đổi dung tích thực tế làm khác đặc tả đã hứa.** Nếu đã xác minh cùng hàng, đổi chữ trình bày không sửa quan hệ dòng–SKU hoặc tiền hoàn. Hàng 600 ml không được dùng việc cập nhật danh mục để tự thay cam kết 500 ml của đơn cũ.
5. **Hoàn tiền chứng minh kết quả ở chiều tiền, không chứng minh tình trạng vật phẩm.** Kho còn phải xác định đúng SKU/chiếc, đã thực nhận và đáp ứng điều kiện tái bán; hàng hỏng hoặc đã cá nhân hóa có thể không trở lại nguồn bán được. Cộng tồn từ thông báo hoàn có thể tạo lượng hàng không thật.

</details>

## Checklist nghiệm thu

- [ ] Mỗi thuộc tính quan trọng có lý do phân loại theo cam kết và khả năng thay thế, không chỉ dựa vào nhãn trường hoặc giá.
- [ ] Chỉ ánh xạ tới các tổ hợp thực sự cung ứng; phân biệt tổ hợp không tồn tại, hết hàng và không bán trong phạm vi hiện tại.
- [ ] Xác định mức lưu, điều kiện kế thừa và ngoại lệ cho mô tả chung/riêng của biến thể.
- [ ] Dòng mua giữ đúng nhận diện ổn định của SKU và cấu hình thực hiện; các tên khắc khác nhau không bị gộp mất thông tin.
- [ ] Nguồn hai kho hoặc lối vào hai danh mục không nhân bản mặt hàng, tồn, lượng hoặc ưu đãi.
- [ ] Đổi biến thể trước chốt kiểm tra lại giá, ưu đãi và nguồn hàng, rồi yêu cầu xác nhận theo chính sách.
- [ ] Tranh chiếc cuối không tạo tổng lượng giữ vượt khả dụng của đúng SKU; không tự lấy biến thể khác bù.
- [ ] Gửi lại cùng nội dung nối tới giao dịch gốc; cùng mã đổi SKU hoặc cấu hình bị nhận diện xung đột.
- [ ] Đổi nhãn và đổi đặc tả thực tế có hiệu lực rõ; danh mục mới không ghi đè lựa chọn và căn cứ tiền của đơn cũ.
- [ ] Tiền hoàn theo đúng dòng/phần lượng đã chốt, tính cả lượng và tiền đang dành cho các yêu cầu còn mở.
- [ ] Kết quả trả, kết quả hoàn và nhập lại tồn được kiểm chứng riêng; tin lặp không tạo khoản hoàn hoặc lượng khả dụng trùng.

## 8. Ghi nhớ khi bàn giao quy tắc thuộc tính

Đừng bàn giao một danh sách trường chỉ có kiểu dữ liệu và nhãn “mô tả/biến thể”. Với mỗi thuộc tính quan trọng, cần giải thích nó phân biệt mặt hàng nào, được quản lý ở mức nào, tác động tới quyết định thương mại nào và thay đổi của nó có hiệu lực từ đâu.

Một mô hình tốt cho phép trả lời đồng thời bốn câu hỏi: khách chọn đúng gì; cửa hàng giữ và giao đúng nguồn hàng nào; khách trả đúng bao nhiêu; khi chỉ trả một phần thì còn nghĩa vụ gì. Thuộc tính không sinh SKU vẫn có thể ảnh hưởng quyết định mua và quyền lợi, còn thuộc tính sinh biến thể phải đi trọn tới dòng đơn, phần lượng và căn cứ hậu mãi thay vì dừng ở nút chọn trên trang sản phẩm.

## Tài liệu tham khảo

1. [Shopify Help Center — Variants](https://help.shopify.com/en/manual/products/variants). Tra cứu tổ hợp lựa chọn như màu/cỡ và cách quản lý từng biến thể; dùng đối chiếu ánh xạ lựa chọn mua với mặt hàng, không suy mọi tổ hợp đều được cửa hàng cung ứng.
2. [Shopify Help Center — Using SKUs to manage inventory](https://help.shopify.com/en/manual/products/details/sku). Tra cứu vai trò mã nội bộ, khác biệt với mã vạch và quản lý ở nhiều địa điểm; đối chiếu vì sao mã hàng và phân bổ kho là hai lớp khác nhau.
3. [commercetools — Product Types](https://docs.commercetools.com/api/projects/productTypes). Tra cứu định nghĩa và mức của thuộc tính sản phẩm/biến thể; dùng làm ví dụ mô hình hóa cấu trúc dữ liệu, không coi tên trường kỹ thuật là quyết định thay cho cam kết nghiệp vụ.
