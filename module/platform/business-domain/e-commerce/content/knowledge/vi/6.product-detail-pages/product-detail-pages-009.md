# Thực hành nghiệm thu trang sản phẩm có nhiều biến thể và chính sách khác nhau

> Trọng tâm của bài thực hành là chứng minh khách đang xem và chấp nhận đúng mặt hàng, giá, khả năng cung ứng và chính sách của từng lựa chọn. Nguyên tắc cốt lõi: một trang nhìn đúng chưa đủ để nghiệm thu; phải nối được lựa chọn trên trang với dòng giỏ, lượng được giữ và căn cứ hậu mãi của đơn đã chốt.

## Mục tiêu học tập

- Lập bộ dữ kiện và kết quả mong đợi cho một trang có nhiều biến thể, phương án cá nhân hóa và cách đáp ứng khác nhau.
- Kiểm chứng việc đổi lựa chọn không ghép giá, hình ảnh, khả dụng hoặc chính sách của hai cấu hình vào cùng một thông tin bán.
- Viết tiêu chí nghiệm thu cho chiếc cuối, yêu cầu gửi lại, thay đổi chính sách trước và sau thời điểm khách chấp nhận.
- Tính giá phải trả và tiền hoàn của một phần dòng đơn từ các điều kiện đã chốt, không lấy dữ liệu hiện hành trên trang để sửa giao dịch cũ.
- Phân biệt lỗi trình bày, lỗi cam kết giao dịch và sai lệch bằng chứng khi bàn giao kết quả nghiệm thu.

## 1. Đề bài: nghiệm thu một cam kết bán, không chỉ một màn hình

Cửa hàng mẫu **Mây** chuẩn bị đưa trang bình giữ nhiệt **Bình Mộc** vào sử dụng. Khách có thể chọn dung tích, màu, số lượng và dịch vụ khắc tên. Một số lựa chọn có sẵn, một lựa chọn nhận đặt trước; điều kiện đổi ý, hủy và thời gian giao không giống nhau.

Nhóm phụ trách cần xác định trang đã đủ điều kiện phục vụ giao dịch chưa. Bộ bàn giao của bài thực hành gồm:

1. Ma trận cấu hình bán được và chính sách áp dụng.
2. Ma trận kiểm thử theo hành động của khách và sự kiện thay đổi dữ liệu.
3. Một ca đầu-cuối có bản chốt tiền, lượng giữ, giao và hoàn một phần.
4. Danh sách phát hiện có bằng chứng, phạm vi ảnh hưởng và tiêu chí kiểm tra lại.

Không cần thiết kế lại kỹ thuật phỏng vấn, quản lý yêu cầu hay quy trình kiểm thử tổng quát. Mọi con số, mã và chính sách dưới đây là **dữ kiện giả định để học**, không phải quy định pháp luật, chính sách phổ biến của ngành hoặc lời khuyên áp dụng nguyên trạng cho một cửa hàng thật.

Nghiệm thu phải quan sát được ít nhất ba lớp kết quả:

| Lớp | Câu hỏi phải trả lời | Ví dụ bằng chứng |
|---|---|---|
| Thông tin trước mua | Khách có biết chính xác đang chọn gì và điều kiện nào chưa được bảo đảm không? | Ảnh chụp trạng thái lựa chọn, bản tính được hiển thị, nội dung chính sách |
| Chấp nhận giao dịch | Hệ thống đã nhận đúng yêu cầu và dành đúng tài nguyên chưa? | Mã yêu cầu, phiên bản lựa chọn, dòng đơn, phân bổ giữ hàng, trạng thái khoản thu |
| Thực hiện và hậu mãi | Điều gì đã được giao và khách còn quyền gì trên phần lượng nào? | Dòng–kiện–phần lượng, chính sách đã chốt, yêu cầu trả, khoản hoàn có kết quả |

Ảnh chụp “Đặt hàng thành công” chỉ chứng minh màn hình từng hiển thị thông điệp đó. Nó không thay thế bằng chứng hàng đã được giữ hoặc tiền đã được thu đúng một lần.

## 2. Dữ kiện chuẩn của cửa hàng Mây

### 2.1. Ma trận biến thể và cách đáp ứng

Các giá tiền trong bài đều tính bằng đồng, đã là giá cần dùng cho bài toán, không cộng thêm thuế hoặc phụ phí nào ngoài các khoản được nêu.

| Mã biến thể | Dung tích | Màu | Giá bình trước ưu đãi | Cách đáp ứng | Khả dụng ban đầu | Cho phép khắc tên? |
|---|---|---|---:|---|---:|---|
| V500-X | 500 ml | Xanh | 300.000 | Có sẵn tại K1 | 2 bình | Không |
| V750-X | 750 ml | Xanh | 400.000 | Có sẵn tại K1 | 1 bình | Có, thêm 40.000/bình |
| V750-D | 750 ml | Đồng | 450.000 | Đặt trước theo đợt PRE-A | 4 suất nhận mới | Không |

Tổ hợp **500 ml – Đồng không tồn tại** trong danh mục này. Không được tạo giả một biến thể giá bằng 0 hoặc một SKU “hết hàng” chỉ để lấp đủ bảng màu × dung tích. Tồn khả dụng nêu trên đã loại phần không được bán; không cần trừ thêm một lượng giữ nào ngoài các ca thử của bài.

Đợt PRE-A có thời gian dự kiến bàn giao vận chuyển từ **05/01/2027 đến 07/01/2027**, theo múi giờ UTC+07:00. Đây là dự kiến gửi hàng của đợt, không phải lời hứa khách chắc chắn nhận hàng trong cùng khoảng. Khi chưa biết nơi nhận, trang không được tự biến khoảng gửi này thành ngày giao đến nhà.

Bình V750-X có thể bán không khắc hoặc có khắc. Hai cấu hình cùng dùng nguồn bình V750-X; dịch vụ khắc không làm xuất hiện thêm một bình trong tồn. Nội dung khắc trong ví dụ tối đa 12 ký tự hiển thị, không tính khoảng trắng đầu/cuối sau bước chuẩn hóa đã thống nhất. Kịch bản này chỉ nhận chữ và chữ số trong nội dung đã được cửa hàng hỗ trợ; trang phải báo rõ khi nội dung không hợp lệ, không âm thầm cắt chữ.

### 2.2. Giá, ưu đãi và phí giao

Các quy tắc để tính trong bài:

- Ưu đãi `READY10-v1`: giảm 10% **giá bình** cho V500-X và V750-X; không áp V750-D.
- Phí khắc 40.000 đồng không được giảm bởi READY10-v1.
- Không có mã giảm khác, ngưỡng đơn hoặc mức trần trong bộ dữ kiện này.
- Giỏ chỉ có hàng sẵn tại K1 có phí giao 30.000 đồng cho địa chỉ thử nghiệm A1.
- Giá phải trả cuối được xác định khi khách cung cấp địa chỉ và chấp nhận bản tính; giá trên trang chưa tự giữ hàng hoặc bảo đảm phí giao.
- Ca đặt trước được kiểm thử riêng. Không cộng phí hay lượng của ca PRE-A vào giỏ hàng sẵn của ca chính.

Khi chưa chọn cấu hình, trang có thể trình bày **“Giá bình trước ưu đãi: 300.000–450.000 đồng/bình”**, đồng thời nêu phạm vi gồm các biến thể đang mở bán, trong đó có đặt trước. Nếu trình bày khoảng giá sau ưu đãi, phải gọi đúng tên và tính trên cùng phạm vi: **270.000–450.000 đồng/bình**, chưa gồm phí khắc và phí giao.

Không được lấy 270.000 đồng làm con số “giá phải trả” cho mọi lựa chọn. Khi chọn V750-X có khắc, kết quả là **360.000 tiền bình + 40.000 phí khắc = 400.000 đồng/bình**, chưa gồm phí giao. Khi chọn V750-D, kết quả là 450.000 đồng/bình, không hiện giảm READY10-v1 chỉ vì biến thể khác cùng trang có ưu đãi.

### 2.3. Bộ chính sách giả định cần nghiệm thu

| Mã và phiên bản | Phạm vi | Điều kiện và kết quả cần thể hiện |
|---|---|---|
| `R7-v1` | Hàng không cá nhân hóa, gồm hàng có sẵn và PRE-A sau khi được giao | Cho phép gửi yêu cầu đổi ý trong 168 giờ từ lúc xác nhận giao phần lượng đó, với điều kiện chưa sử dụng và còn đủ thành phần theo chính sách. Gửi yêu cầu chưa đồng nghĩa được duyệt |
| `CUST-v1` | V750-X có khắc tên | Không áp nhánh đổi ý của R7-v1. Yêu cầu sai nội dung đã duyệt, lỗi sản phẩm hoặc giao sai vẫn có nhánh tiếp nhận và thẩm định riêng; không được hiện “không nhận mọi khiếu nại” |
| `PRE-v1` | V750-D đặt trước đợt PRE-A | Được yêu cầu hủy khi phần lượng chưa được xác nhận đưa vào cấp hàng; tiền hàng chưa đáp ứng được hoàn theo kết quả duyệt. Sau điểm đó không tự hứa hủy tức thì; phải chuyển yêu cầu để thẩm định |
| `W30-v1` | Các bình trong bộ dữ kiện | Cửa hàng tiếp nhận báo lỗi theo phạm vi bảo hành giả định trong 30 ngày từ giao hàng; phải phân biệt báo lỗi, quyết định xử lý và hoàn tiền |

Trong bài, “trong 168 giờ” được hiểu là **thời điểm gửi yêu cầu phải nhỏ hơn thời điểm giao cộng 168 giờ**. Ví dụ giao lúc 10:00 ngày 10/01/2027 thì nhánh R7-v1 tiếp nhận yêu cầu trước 10:00 ngày 17/01/2027; yêu cầu đúng 10:00 không nằm trong nhánh này. Thời gian tính theo UTC+07:00. Nếu doanh nghiệp chọn cách tính theo cuối ngày hoặc một biên khác, phải sửa dữ kiện và kết quả mong đợi trước khi thử; không để nhóm nghiệm thu tự đoán.

Chính sách phí giao trong ca trả đổi ý chính: khi đã giao đủ kiện và chỉ trả một bình V500-X, không hoàn phí giao ban đầu 30.000 đồng. Quy tắc này chỉ dùng cho ca đã nêu. Không suy ra mọi lỗi cửa hàng, hủy toàn bộ hay giao thất bại đều có cùng cách xử lý phí.

### 2.4. Trạng thái ảnh và thông tin lựa chọn

- Ảnh `IMG-500-X-v1` mô tả bình 500 ml xanh, không thể dùng như bằng chứng cấu hình 750 ml đồng.
- Ảnh `IMG-750-X-v1` là ảnh bình 750 ml xanh không khắc; nếu khách chọn khắc, phải có mô tả riêng về nội dung được chấp nhận và cách duyệt, không coi ảnh bình trơn là bản duyệt chữ.
- Ảnh `IMG-750-D-v1` mô tả lựa chọn đặt trước màu đồng.
- Ảnh phối cảnh chung có nhiều bình được đánh dấu là minh họa; đơn vị bán vẫn là một bình cho mỗi số lượng 1.

Kết quả mong đợi phải chỉ rõ khi ảnh cấu hình thiếu: có thể dùng ảnh dự phòng được gắn nhãn trung thực theo thiết kế đã duyệt, nhưng không được âm thầm dùng ảnh sai màu như ảnh chính xác của lựa chọn đang mua.

## 3. Lập ma trận nghiệm thu trước khi thao tác

Không thử ngẫu nhiên nhiều lần rồi mới viết lại điều đáng lẽ phải đúng. Hãy chọn các lớp tổ hợp có thể làm đổi giá, quyền hoặc khả năng cung ứng.

### 3.1. Các cấu hình đại diện phải được phủ

| Mã ca | Lựa chọn và lượng | Kết quả tiền hàng dự kiến | Khả năng hành động và chính sách |
|---|---|---:|---|
| CFG-01 | V500-X, 1, không khắc | 270.000 | Có thể thêm giỏ; R7-v1 và W30-v1 |
| CFG-02 | V500-X, 2, không khắc | 540.000 | Có thể yêu cầu mua; chỉ được chấp nhận nếu giữ đủ 2 |
| CFG-03 | V750-X, 1, không khắc | 360.000 | Hàng sẵn; R7-v1 và W30-v1 |
| CFG-04 | V750-X, 1, khắc “AN” | 400.000 | Cần nội dung hợp lệ; CUST-v1 và W30-v1 |
| CFG-05 | V750-D, 1 | 450.000 | Hiển thị đặt trước, PRE-A và PRE-v1; không READY10-v1 |
| CFG-06 | 500 ml – Đồng | Không có giá mua cho tổ hợp | Giải thích không có cấu hình; không gửi mã của lựa chọn cũ |
| CFG-07 | V750-X, 2 | Không được cam kết đủ 2 theo dữ kiện | Báo không đủ lượng; không lén đổi một bình sang V750-D |
| CFG-08 | V750-X có khắc nhưng nội dung rỗng hoặc vượt 12 ký tự | Chưa đủ điều kiện xác nhận cấu hình | Không thêm dòng cá nhân hóa thiếu nội dung, không tự bỏ phí khắc |

Chỉ việc nút “Thêm vào giỏ” bật không chứng minh cửa hàng đã dành riêng được hàng. Nếu thêm giỏ chưa giữ tồn theo thiết kế, người thử phải kiểm tra lại ở điểm chốt chứ không ghi sai mong đợi “khả dụng phải giảm ngay sau thêm”.

### 3.2. Phủ tương tác và biến động dữ liệu

Bổ sung các chiều sau vào từng ca phù hợp:

| Chiều thử | Điều cần tạo ra | Bất biến cần giữ |
|---|---|---|
| Thứ tự chọn | Chọn màu trước rồi dung tích; làm ngược lại | Cùng cấu hình cuối cho cùng kết quả, không phụ thuộc đường đi |
| Đổi nhanh | V500-X → V750-X → V750-D trong khi phản hồi về lệch thứ tự | Không hiển thị giá V500-X cùng nhãn V750-D hoặc ảnh sai cấu hình |
| Cấu hình cũ | Chọn khắc trên V750-X rồi chuyển V500-X | Không giữ ngầm dịch vụ không được hỗ trợ và không thu 40.000 không có căn cứ |
| Mua nhiều dòng | Thêm V500-X rồi thêm V750-X có khắc | Giữ riêng định danh, nội dung, giá và chính sách của hai dòng |
| Dữ liệu thay đổi | Ưu đãi, giá, mở bán hoặc chính sách đổi trước chốt | Tính lại và yêu cầu chấp nhận khi thay đổi điều kiện theo thiết kế |
| Phản hồi mất | Gửi đặt rồi không thấy kết quả; gửi lại cùng mã | Theo dõi cùng giao dịch, không giữ hoặc thu lần thứ hai |
| Nhiều khách | Hai yêu cầu độc lập mua bình V750-X cuối | Tổng giữ hợp lệ không vượt 1 bình |
| Sau mua | Đổi nội dung trên trang rồi mở đơn cũ | Lịch sử không bị viết lại theo trang hiện hành |

Không phải mọi chiều đều cần nhân với mọi dòng ma trận. Người nghiệm thu phải giải thích được vì sao bộ ca đã phủ các rủi ro, thay vì tạo số lượng ca lớn bằng cách lặp lại cùng một kiểm tra màu trên nhiều màn hình.

### 3.3. Cấu trúc một bản ghi kết quả thử

Mỗi ca cần giữ tối thiểu: mã ca, bản dữ liệu thử, chủ thể thử, điều kiện trước, thao tác hoặc sự kiện, kết quả mong đợi, kết quả quan sát, bằng chứng và quyết định đạt/chưa đạt.

Với giá và chính sách, bằng chứng phải có **cấu hình cụ thể và thời điểm**. Ghi “chính sách sai” mà không biết người thử đang chọn có khắc hay không thì chưa đủ để kết luận.

Ví dụ bản ghi không đạt có thể ghi:

> Ca CFG-04, V750-X khắc “AN”, lượng 1. Trước thao tác trang đã hiện tổng tiền hàng 400.000 đồng. Khi mở chính sách đổi ý, trang vẫn hiện R7-v1 mà không nêu ngoại lệ CUST-v1. Dòng giỏ sau đó lưu cấu hình có khắc. Kết quả mong đợi: khách được biết đúng nhánh cá nhân hóa trước khi chấp nhận. Phát hiện ảnh hưởng việc chấp nhận điều kiện, không chỉ lỗi màu chữ.

Không cần thu thập dữ liệu thanh toán bí mật để chứng minh ca này. Mã giao dịch thử, số tiền và trạng thái phù hợp là đủ cho phạm vi nghiệm thu nghiệp vụ.

## 4. Kiểm chứng sự nhất quán từ trang đến dòng giỏ

### 4.1. Đổi lựa chọn là đổi một bộ thông tin liên quan

Khi đổi biến thể, kiểm tra đồng thời tên cấu hình, đơn vị bán, ảnh, giá, ưu đãi, trạng thái cung ứng, chính sách và hành động được phép. Không chấp nhận việc giá cập nhật ngay nhưng chính sách vài giây sau mới đổi trong khi nút mua vẫn cho chấp nhận bộ điều kiện chưa nhất quán.

Trong khoảng đang tải, thiết kế có thể khóa hành động xác nhận hoặc thể hiện rõ dữ liệu chưa sẵn sàng. Cách hiển thị cụ thể không quan trọng bằng kết quả: khách không được chốt V750-D bằng giá và thời gian giao của V500-X.

Nếu khách quay lại cấu hình cũ, kết quả cần được xác định theo ngữ cảnh hiện tại. Việc trình duyệt còn nhớ ảnh và giá cũ không chứng minh giá đó vẫn có hiệu lực.

### 4.2. Dòng giỏ phải giữ được điều khách thực sự chọn

Với V750-X khắc “AN”, dòng giỏ cần nối được:

- Sản phẩm Bình Mộc và đúng biến thể V750-X.
- Lượng 1 bình và nội dung khắc đã chấp nhận “AN”.
- Giá bình 400.000, giảm READY10-v1 40.000, phí khắc 40.000.
- Tiền dòng 400.000 trước phí giao của giỏ.
- Chính sách áp dụng theo cấu hình: CUST-v1 và W30-v1.
- Căn cứ chấp nhận, gồm phiên bản điều kiện hoặc bản chốt có khả năng tái dựng tương đương.

Không bắt buộc hệ thống phải dùng đúng tên trường hoặc một dạng cơ sở dữ liệu riêng. Tuy nhiên, nhóm nghiệm thu phải lấy được bằng chứng tương đương từ giao dịch thử. Một dòng chỉ lưu tên “Bình Mộc” và tổng 400.000 sẽ không đủ phân biệt bình trơn giá 400.000 với cấu hình đã giảm giá rồi cộng phí khắc.

### 4.3. Không gộp những dòng chỉ giống SKU nhưng khác cam kết

Nếu cho phép cùng V750-X khắc hai nội dung khác nhau, mỗi phần lượng phải gắn được với đúng nội dung. Gộp thành lượng 2 và giữ duy nhất chữ “AN” có thể làm sai sản xuất và hậu mãi.

Ngược lại, hai lượt thêm cùng V500-X không khắc có thể được cộng lượng theo quy tắc giỏ của cửa hàng. Đó là quyết định hợp lệ nếu không mất phân bổ cần thiết. Nghiệm thu không áp một quy tắc “mọi lần thêm đều phải tạo dòng mới” cho tất cả cấu hình.

```mermaid
flowchart TD
    A["Chọn cấu hình trên trang"] --> B["Xác định biến thể và nội dung bổ sung"]
    B --> C["Đọc giá, ảnh, khả dụng và chính sách cùng ngữ cảnh"]
    C --> D{"Bộ điều kiện đầy đủ và nhất quán?"}
    D -->|Không| E["Giải thích và chưa cho chấp nhận"]
    D -->|Có| F["Thêm đúng cấu hình vào giỏ"]
    F --> G["Tính lại giỏ với địa chỉ và điều kiện hiện tại"]
    G --> H{"Khách chấp nhận bản tính hợp lệ?"}
    H -->|Chưa| E
    H -->|Có| I["Giữ đúng nguồn hàng và ghi giao dịch"]
    I --> J["Theo dõi thu tiền, đáp ứng và giao phần lượng"]
    J --> K["Xét hậu mãi theo căn cứ đã chốt"]
    K --> L["Đối soát lượng và tiền theo bằng chứng"]
```

Sơ đồ mô tả các điểm kiểm chứng, không mặc định mọi nền tảng đều giữ hàng hoặc thu tiền ở cùng một mốc. Bài này chọn trình tự giữ đủ hàng sẵn rồi mới khởi tạo thu; khi hệ thống thực tế chọn trình tự khác, phải đặc tả cả nhánh bù và kết quả chưa rõ tương ứng.

## 5. Ví dụ hoàn chỉnh: nghiệm thu một giỏ có hai chính sách

### 5.1. Giả định bổ sung của ca chính

Khách K1 chọn hai bình V500-X không khắc và một bình V750-X khắc “AN”, nhận tại A1. Giỏ hàng sẵn của ca này được chấp nhận **toàn bộ hoặc không**; chỉ khởi tạo thu khi đã giữ đủ ba bình. Tất cả được giao trong một kiện. Các lần thu và hoàn đều có mã giao dịch thử duy nhất, gắn được với yêu cầu gốc.

Sau khi giao, khách gửi yêu cầu trả đổi ý một trong hai V500-X. Điều kiện chưa sử dụng và đủ thành phần đã được thẩm định đạt. Dòng khắc “AN” không nằm trong yêu cầu này. Không áp thêm thu hồi ưu đãi cho bình được giữ lại; không hoàn phí giao theo chính sách của ca chính.

### 5.2. Bản chốt dòng và tiền phải đối soát được

| Dòng | Cấu hình | Lượng | Giá bình trước giảm | Giảm READY10-v1 | Phí khắc | Tiền dòng |
|---|---|---:|---:|---:|---:|---:|
| L1 | V500-X, không khắc | 2 | 600.000 | 60.000 | 0 | 540.000 |
| L2 | V750-X, khắc “AN” | 1 | 400.000 | 40.000 | 40.000 | 400.000 |
| **Tổng tiền hàng và dịch vụ** | | **3 bình** | **1.000.000** | **100.000** | **40.000** | **940.000** |
| Phí giao A1 | Một kiện hàng sẵn | | | | | 30.000 |
| **Tổng phải trả** | | | | | | **970.000** |

Phần lượng mỗi V500-X trong L1 nhận 30.000 giảm giá và có tiền hàng thực trả 270.000. Ở L2, tiền bình sau giảm là 360.000, cộng phí khắc 40.000. Không lấy 940.000 chia đều cho ba bình để suy số tiền được hoàn.

### 5.3. Nhật ký đầu-cuối và kết quả nghiệm thu

| Mốc | Sự kiện hoặc thao tác | Kết quả cần quan sát | Điều chưa được suy ra |
|---|---|---|---|
| T1 | K1 mở trang, chọn V500-X lượng 2 | Ảnh 500 ml xanh, tiền bình 540.000 sau giảm, R7-v1, chưa có phí giao chốt | Hai bình đã được giữ cho K1 |
| T2 | K1 thêm V750-X, bật khắc và nhập “AN” | Nội dung hợp lệ, tiền cấu hình 400.000, CUST-v1 hiện đúng phạm vi | Mọi bình cùng trang đều mất quyền đổi ý |
| T3 | Giỏ nhập địa chỉ A1 | Hai dòng riêng, phí giao 30.000, tổng 970.000 | Bản tính cũ luôn còn hiệu lực nếu dữ liệu đổi |
| T4 | K1 chấp nhận bản tính và gửi REQ-K1 | Giữ 2 V500-X và 1 V750-X; ghi một giao dịch O-K1 theo chính sách toàn bộ | Đã thu tiền khi chưa có kết quả thanh toán |
| T5 | Phản hồi đặt bị mất; K1 gửi lại REQ-K1 cùng nội dung | Trả giao dịch hoặc tiến độ O-K1; không thêm giữ hoặc tạo đơn mới | Được tạo yêu cầu thu mới không kiểm soát |
| T6 | Khoản thu PAY-K1 được xác nhận thành công | Tổng thu 970.000, liên kết O-K1 và hai dòng | Đơn đã giao hoặc chữ khắc đã đúng |
| T7 | Kho hoàn tất khắc và giao; xác nhận giao đủ | L1 giao 2, L2 giao 1 đúng chữ “AN”; ghi thời điểm cho từng phần lượng | Một thông báo gửi email đủ chứng minh khách đã nhận |
| T8 | Khách yêu cầu trả 1 V500-X trong hạn | Tạo RET-K1 gắn L1 lượng 1; kiểm điều kiện R7-v1; không mở trả L2 | Nhận yêu cầu là đã duyệt và đã hoàn |
| T9 | Yêu cầu được duyệt, gửi hoàn RF-K1 | Dành đúng lượng 1 và nghĩa vụ hoàn 270.000; hiện đang xử lý | Khách đã nhận tiền nếu chưa có kết quả cuối |
| T10 | Hoàn RF-K1 thành công | Tổng hoàn 270.000, thu ròng 700.000; L1 đã trả 1/2 | Xóa lượng đặt gốc 2 để chỉ còn lượng đang giữ |
| T11 | Nhận lại thông báo hoàn thành hoặc gửi lại RF-K1 | Giữ nguyên một kết quả hoàn 270.000 | Cộng thêm tiền hoàn theo số lần thông báo |

Đối soát sau ca:

- **Lượng đặt:** 2 V500-X và 1 V750-X; lịch sử vẫn giữ số lượng này.
- **Đã giao:** cả ba bình; **đã chấp nhận trả:** 1 V500-X, không phải toàn L1.
- **Tiền hoàn:** 270.000, không phải giá niêm yết 300.000 và không phải một phần ba tổng thu.
- **Thu ròng:** 970.000 − 270.000 = **700.000 đồng**.
- Kiểm tra độc lập: V500-X còn lại 270.000 + V750-X khắc 400.000 + phí giao 30.000 = **700.000 đồng**.

Một ca đạt phải nối được tất cả mốc trên. Nếu chỉ kiểm trang và giỏ, lỗi dùng chính sách mới để từ chối đơn cũ có thể vẫn bị bỏ sót.

### 5.4. Những quyết định phân tích phải giải thích được

1. **Tách biến thể và dịch vụ khắc:** cả có khắc và không khắc cùng chiếm nguồn V750-X, nhưng khác phí và điều kiện hậu mãi. Tách đúng giúp không bán quá chiếc cuối hoặc làm mất chữ khắc ở cấp dòng.
2. **Lưu căn cứ giá và chính sách tại điểm chấp nhận:** hậu mãi của O-K1 không thay đổi chỉ vì trang hôm nay đổi giá hay sửa điều kiện. Việc lưu phải đủ tái dựng điều đã được khách chấp nhận, không chỉ giữ tên mã trỏ tới nội dung có thể bị ghi đè.
3. **Dành phần lượng khi trả đang xử lý:** một V500-X đã nằm trong RET-K1 không được nhận thêm một yêu cầu khác cho chính đơn vị đó rồi tạo nghĩa vụ hoàn thứ hai. Tuy nhiên, bình V500-X còn lại vẫn có thể được xét một yêu cầu riêng nếu đủ điều kiện.
4. **Tách thu, giao, duyệt trả và hoàn:** mỗi chiều có bằng chứng riêng. Không đóng đơn hoặc tuyên bố khách đã được hoàn chỉ vì hồ sơ đã được chuyển cho bên thực hiện.
5. **Tính theo dòng và thành phần tiền:** tiền bình, giảm giá, phí khắc và phí giao có quy tắc khác nhau. Cách chia trung bình mọi thành phần sẽ làm sai số tiền được hoàn.

### 5.5. Các nhánh ngoại lệ kiểm thử độc lập

**Nhánh A — Khách khác giữ V750-X cuối trước K1.** Đặt lại môi trường về dữ kiện ban đầu, cho K2 giữ 1 V750-X trước. K1 không thể được chấp nhận toàn giỏ theo ca này. Nếu thao tác của K1 đã giữ tạm 2 V500-X trước khi phát hiện thất bại L2, phải nhả đúng phần giữ của K1. Không nhả V750-X của K2, không tự chuyển K1 sang bình đặt trước màu đồng và không thu 970.000 cho một đơn không được chấp nhận.

**Nhánh B — Đổi chính sách trước khi K1 chấp nhận.** Bản tính hiện R7-v1 nhưng cửa hàng áp R3-v2 cho giao dịch mới trước điểm chấp nhận. Hệ thống phải thực hiện quy tắc hiệu lực đã chốt: nếu cần dùng bản mới thì hiển thị điều kiện mới và yêu cầu khách chấp nhận lại. Không lặng lẽ lưu R3-v2 trong đơn trong khi màn hình khách xác nhận vẫn nói R7-v1. Giỏ không tạo quyền dùng chính sách cũ vô thời hạn.

**Nhánh C — Đổi trang sau khi O-K1 đã chốt.** Giá V500-X đổi thành 330.000 và trang chỉ còn R3-v2 cho mua mới. Yêu cầu trả hợp lệ của O-K1 vẫn xét theo R7-v1 và tiền thực trả 270.000 của một bình. Không dùng giá 330.000 để hoàn, không dùng thời hạn 3 ngày hiện hành để phủ định cam kết cũ.

**Nhánh D — Khách chọn đặt trước.** V750-D phải có cảnh báo đúng đợt PRE-A, khoảng gửi dự kiến và PRE-v1. Hành động nhận đặt trước không được làm giảm tồn K1 của V750-X. Yêu cầu hủy được gửi trước mốc cấp hàng có nhánh riêng; nếu kết quả thu hoặc hoàn chưa rõ, tiếp tục đối soát giao dịch gốc thay vì coi việc ẩn nút mua là đã hủy và hoàn xong.

**Nhánh E — Khách báo chữ khắc sai.** CUST-v1 không cho đổi ý tự động, nhưng không được dùng câu đó để chặn việc tiếp nhận báo giao sai chữ đã duyệt. So sánh bản duyệt “AN” với bằng chứng sản phẩm được giao, giữ yêu cầu có chủ sở hữu và quyết định theo nhánh sai cam kết. Không tự kết luận được hoàn toàn đơn khi chưa thẩm định phạm vi.

Các nhánh A–E không cộng dồn tiền, tồn hoặc kết quả với luồng thành công. Mỗi ca phải chỉ rõ trạng thái được khôi phục và các tác động đã tạo để lần thử sau không vô tình dùng tồn bị giữ từ lần trước.

## 6. Tiêu chí nghiệm thu trọng yếu

### AC1 — Cấu hình không tồn tại không mượn dữ liệu cũ

**Given** khách đang xem V750-D rồi chọn dung tích 500 ml trong khi màu Đồng còn được thể hiện, **When** tổ hợp 500 ml – Đồng được đánh giá, **Then** trang giải thích không có cấu hình phù hợp hoặc yêu cầu chọn lại theo thiết kế; không cho thêm V750-D hoặc V500-X dưới nhãn 500 ml – Đồng.

### AC2 — Giá cấu hình khắc đủ thành phần

**Given** READY10-v1 còn hiệu lực và khách chọn V750-X khắc “AN”, lượng 1, **When** trang hoàn tất đánh giá lựa chọn, **Then** giá bình sau giảm là 360.000, phí khắc 40.000, tiền cấu hình 400.000; không giảm thêm 10% phí khắc và chưa tuyên bố phí giao cuối khi chưa có địa chỉ.

### AC3 — Đổi lựa chọn nhanh không chốt dữ liệu ghép

**Given** khách đổi từ V500-X sang V750-D và phản hồi giá V500-X đến sau, **When** trang nhận phản hồi cũ, **Then** lựa chọn V750-D không được trình bày hoặc xác nhận bằng giá 270.000, ảnh xanh và chính sách hàng sẵn. Nếu dữ liệu còn đang đánh giá thì trạng thái hành động phải ngăn chấp nhận bộ điều kiện chưa nhất quán.

### AC4 — Chính sách theo đúng cấu hình, không theo toàn trang

**Given** một dòng V500-X không khắc và một dòng V750-X có khắc cùng được thêm vào giỏ, **When** khách xem điều kiện trước chốt, **Then** L1 thể hiện R7-v1, L2 thể hiện CUST-v1; chính sách của L2 không làm mất nhánh đổi ý của L1. Khi báo lỗi của hàng khắc, vẫn có lối tiếp nhận theo phạm vi đã công bố.

### AC5 — Chiếc cuối chỉ có một phân bổ giữ hợp lệ

**Given** V750-X còn 1 bình khả dụng, hai yêu cầu mua độc lập cùng muốn 1 bình và chưa có giữ trước, **When** các yêu cầu cạnh tranh được xử lý, **Then** chỉ một yêu cầu giữ thành công bình đó; tổng lượng giữ không vượt 1. Không dùng “có khắc” và “không khắc” như hai kho riêng để cả hai cùng thành công.

### AC6 — Gửi lại không tạo thêm cam kết hoặc khoản thu

**Given** REQ-K1 đã được tiếp nhận cho nội dung ca chính, **When** cùng khách gửi lại đúng mã và cùng nội dung sau mất phản hồi, **Then** hệ thống trả giao dịch hoặc tiến độ gốc, không tăng lượng giữ và không khởi tạo khoản thu thứ hai. Cùng mã nhưng khác lượng hoặc chữ khắc phải được phát hiện xung đột; không âm thầm sửa đơn cũ.

### AC7 — Hậu mãi dùng bản đã chốt và số lượng còn đủ điều kiện

**Given** O-K1 đã thu 970.000, giao đủ và chính sách/giá hiện hành trên trang đã đổi, **When** một V500-X được chấp nhận trả theo R7-v1, **Then** nghĩa vụ hoàn là 270.000 và không thay đổi L2. Khi RET-K1 còn đang xử lý, yêu cầu khác không được chiếm lại cùng phần lượng; bình còn lại được xét độc lập theo số lượng và tiền còn có thể hoàn.

### AC8 — Kiểm tra đúng biên thời hạn và trạng thái thực hiện

**Given** phần lượng V500-X được xác nhận giao lúc 10:00 ngày 10/01/2027, **When** gửi yêu cầu theo R7-v1 lúc 09:59:59 ngày 17/01/2027 và một ca độc lập lúc 10:00 cùng ngày, **Then** ca trước nằm trong cửa sổ thời gian, ca đúng biên không nằm trong nhánh đổi ý của dữ kiện. Cả hai vẫn phải phân biệt điều kiện thời gian với các điều kiện thẩm định khác; ca được tiếp nhận không tự hiện “Đã hoàn tiền”.

## Lỗi thường gặp và cách sửa

Một lỗi có thể xuất hiện ở nhiều nơi nhưng chỉ có một nguyên nhân nghiệp vụ. Ví dụ chính sách theo cấu hình không được lưu có thể gây sai cả trang xác nhận lẫn xử lý trả. Báo cáo cần liên kết các biểu hiện, không chỉ nhân số lượng lỗi theo số màn hình.

| Hành vi sai | Hậu quả hoặc nguyên nhân | Cách sửa và nghiệm thu lại |
|---|---|---|
| Chọn V750-D nhưng giá 270.000 còn hiện sau khi tải xong | Ghép giá và nhãn của hai lựa chọn khiến khách chấp nhận sai tiền | Chỉ cho chấp nhận bộ dữ liệu cùng cấu hình; thử đổi nhanh và xác nhận bản tiền không lấy phản hồi cũ |
| Dòng khắc ghi 400.000 nhưng không giải thích 40.000 phí | Thiếu thành phần tạo tổng làm người xử lý không phân biệt tiền bình với dịch vụ | Hiện và lưu tách thành phần; kiểm tra cả trang, giỏ và hồ sơ đơn, không chỉ sửa một dòng chữ |
| V500-X mất quyền đổi ý khi giỏ có thêm hàng khắc | Áp chính sách toàn giỏ làm mất quyền của dòng không cá nhân hóa | Gắn chính sách theo cấu hình; kiểm tra giỏ hỗn hợp và trả riêng từng dòng L1/L2 |
| Hai yêu cầu giữ thành công cùng bình V750-X cuối | Coi hai cấu hình khắc/không khắc là hai nguồn gây bán vượt tài nguyên dùng chung | Dùng chung nguồn V750-X; thử cạnh tranh, hết hạn và gửi lại, đối soát tổng lượng giữ không vượt 1 |
| Hoàn một V500-X bằng giá mới 330.000 | Mất căn cứ tiền đã chốt gây hoàn thừa so với phần thực trả | Dùng phân bổ giá gốc của dòng; đối soát đơn cũ sau thay giá, kết quả đúng là 270.000 theo ca |
| Hiển thị đã hoàn ngay khi RF-K1 được gửi | Gộp nghĩa vụ với kết quả tiền khiến khách nhận thông báo hoàn tất sai | Tách trạng thái gửi/chờ/thất bại/thành công; chỉ công bố hoàn thành khi có bằng chứng cuối |
| Ảnh nhiều bình khiến người mua nghĩ số lượng 1 là cả bộ | Không rõ đơn vị bán gây lệch kỳ vọng về hàng nhận và lượng cần giữ | Gắn nhãn minh họa, nêu rõ một bình mỗi đơn vị; kiểm tra chọn lượng không vô tình đổi định mức giữ |
| Sửa chữ khắc sau chốt làm bản duyệt cũ biến mất | Ghi đè nội dung cam kết khiến không xác định được giao sai hay khách đổi ý | Giữ bản đã duyệt và luồng sửa riêng; kiểm tra yêu cầu sửa cùng giao dịch cũ, không viết đè dấu vết đã dùng sản xuất |

Đừng chấp nhận kết quả “đã sửa” chỉ vì người triển khai gửi ảnh mới. Việc kiểm tra lại phải lặp đúng điều kiện tạo lỗi và ít nhất một nhánh liên quan để chứng minh sửa không làm sai phạm vi khác. Với dữ kiện của bài, lỗi tạo cam kết sai giá, bán vượt tồn hoặc làm sai quyền hoàn phải được xử lý trước khi chấp nhận luồng bị ảnh hưởng.

Có thể ghi **chưa đủ bằng chứng**, khác với **đạt** và **không đạt**. Ví dụ trang có vẻ đúng nhưng môi trường thử không cho quan sát dòng giao dịch đã chốt. Khi đó cần nêu rõ còn thiếu liên kết chính sách hoặc lượng giữ nào; không coi một lời xác nhận miệng là bằng chứng thay thế.

## Bài thực hành

### Bài 1 — Tìm lỗi trong bộ thông tin của một lựa chọn

Dữ kiện vẫn là cửa hàng Mây. Người thử chọn V750-D, lượng 1. Trang hiện ảnh đồng đúng, dòng “Có sẵn, giao theo hàng kho”, giá 405.000 sau giảm 10%, R7-v1 và nút “Mua ngay”. Giỏ sau thêm ghi V750-D, PRE-A và 450.000. Chưa phát sinh giữ hoặc thu tiền.

Hãy bàn giao: (a) bảng thông tin đúng/sai theo dữ kiện; (b) ba kết quả cần kiểm tra lại từ trang đến chốt; (c) có được kết luận đây chỉ là lỗi hiển thị vô hại vì giỏ đã tính đúng không? Không tự thêm quy định vận chuyển hoặc ưu đãi chưa có trong đề.

### Bài 2 — Đối soát hai cấu hình và một yêu cầu trả

Một giỏ thử độc lập có L1 gồm 2 V500-X không khắc, L2 gồm 1 V750-X không khắc. READY10-v1 áp đúng; phí giao A1 là 30.000. Khách đã trả đủ, nhận đủ và được duyệt trả 1 V500-X. Không hoàn phí giao; không tính lại ưu đãi của hàng giữ lại.

Hãy lập bảng: tiền từng dòng, tổng đã thu, tiền hoàn, thu ròng sau hoàn. Nêu chính sách đổi ý áp dụng cho L2 và ba bằng chứng cần kiểm khi một yêu cầu khác cùng nhắm tới bình V500-X đã nằm trong hồ sơ trả đang xử lý. Không cộng kết quả bài này với ca khắc tên ở mục 5.

### Bài 3 — Viết nghiệm thu cho dữ liệu đổi và chiếc cuối

V750-X còn 1 bình. Khách A đã thấy cấu hình khắc “MAI”, giá 400.000 theo READY10-v1 nhưng chưa chấp nhận bản chốt. Khách B độc lập gửi yêu cầu mua bình V750-X không khắc. Trong cùng khoảng xử lý, READY10-v1 hết hiệu lực cho giao dịch mới. Giá bình gốc và phí khắc không đổi. Chính sách của ca là chỉ nhận mua sau khi khách chấp nhận bản tính còn hiệu lực; chỉ thu khi giữ thành công. Không quy định A hoặc B thắng trước.

Hãy viết ít nhất bốn tiêu chí Given–When–Then phủ: tính lại tiền của A; hai yêu cầu tranh một nguồn; phản hồi cũ đến muộn; và A gửi lại cùng mã nhưng đổi chữ khắc. Chỉ ra hai nhánh giữ thành công hợp lệ và điều không được kết luận khi chưa có bằng chứng thứ tự xử lý.

### Bài 4 — Quyết định nghiệm thu nhánh hủy đặt trước khi kết quả hoàn chưa rõ

Đây là ca độc lập. Đơn O-PRE-04 chỉ có 1 V750-D thuộc PRE-A, đã chấp nhận PRE-v1, đã thu đúng 450.000 đồng; không thu phí giao hay khoản khác. Cửa hàng đã duyệt hủy toàn bộ phần lượng này trước khi xác nhận cấp hàng. Trong ca này, duyệt hủy chấm dứt nghĩa vụ giao, giải phóng 1 suất PRE-A và phát sinh nghĩa vụ hoàn 450.000 đồng. Kết quả tiền hoàn được theo dõi riêng, không mở lại nghĩa vụ giao khi khoản hoàn còn chờ.

Nhật ký thử ghi nhận:

1. Yêu cầu hủy CAN-04 được duyệt; suất PRE-A tăng lại đúng 1.
2. Gửi hoàn RF-04 cho 450.000 đồng; mất phản hồi, chưa biết kết quả.
3. Trang đơn lập tức hiện “Đã hoàn tiền”, còn bộ phận vận hành tạo RF-05 cho cùng nghĩa vụ vì cho rằng RF-04 thất bại.
4. Sau đó nhận hai lần cùng thông báo thành công của RF-04; chưa có bằng chứng kết quả RF-05.

Hãy bàn giao: (a) bảng trạng thái đúng của nghĩa vụ giao, suất đặt trước, nghĩa vụ hoàn và tiền đã hoàn tại mỗi mốc; (b) ít nhất ba tiêu chí kiểm tra lại và bằng chứng tương ứng; (c) quyết định nghiệm thu nhánh này. Không mặc định RF-05 thành công hoặc thất bại khi chưa có kết quả; không cộng hai thông báo của RF-04 thành hai khoản hoàn.

<details>
<summary>Đáp án và giải thích cho bốn bài thực hành</summary>

**Bài 1.**

| Thông tin | Đối chiếu |
|---|---|
| Ảnh đồng | Đúng biến thể theo dữ kiện |
| “Có sẵn” | Sai: V750-D là đặt trước theo PRE-A, không phải nguồn K1 |
| Giá 405.000 | Sai: READY10-v1 không áp V750-D; tiền bình là 450.000 |
| R7-v1 | Có liên quan sau giao nếu đủ điều kiện, nhưng chưa đủ; cần công bố PRE-v1 và khoảng gửi dự kiến của PRE-A |
| Nút “Mua ngay” | Chỉ riêng tên nút chưa đủ kết luận sai; toàn bộ hành động phải làm rõ nhận đặt trước, không tạo hiểu nhầm hàng sẵn |
| Dòng giỏ 450.000/PRE-A | Đúng phần đã quan sát, nhưng không sửa được việc trang trước đó cung cấp điều kiện khác |

Ba kết quả cần kiểm lại: lựa chọn V750-D tải xong phải có giá và trạng thái đúng; dòng giỏ và bản tính phải giữ đúng đợt/căn cứ; điểm khách chấp nhận phải thể hiện đặt trước và điều kiện liên quan, không tự dùng lựa chọn hàng sẵn. Không thể kết luận vô hại: thông tin sai có thể làm khách quyết định mua theo giá hoặc thời gian khác. Tuy nhiên, đề chưa có bằng chứng đã thu sai hoặc đã tạo giữ sai; không báo những tác động đó là sự cố đã xảy ra.

**Bài 2.**

| Thành phần | Kết quả |
|---|---:|
| L1 trước giảm | 2 × 300.000 = 600.000 |
| L1 sau giảm | 540.000 |
| L2 trước giảm | 400.000 |
| L2 sau giảm, không có phí khắc | 360.000 |
| Phí giao | 30.000 |
| Tổng đã thu | **930.000** |
| Hoàn 1 V500-X | **270.000** |
| Thu ròng sau hoàn thành | **660.000** |

Đối chiếu độc lập: một V500-X giữ lại 270.000 + V750-X không khắc 360.000 + phí giao 30.000 = 660.000. L2 không khắc nên được xét R7-v1, không tự áp CUST-v1 chỉ vì biến thể đó có khả năng khắc.

Ba nhóm bằng chứng: (1) lượng đã giao, đã trả và đang được dành cho hồ sơ trả; (2) quan hệ giữa yêu cầu mới với đúng dòng và phần lượng, không chỉ so mã yêu cầu; (3) nghĩa vụ hoàn và kết quả tiền đã có/đang xử lý. Chưa hoàn xong không có nghĩa phần lượng đó rảnh để nhận một hồ sơ trùng. Bình V500-X còn lại vẫn có thể đủ điều kiện cho yêu cầu riêng.

**Bài 3.**

1. **Given** ưu đãi đã hết hiệu lực trước khi A chấp nhận, **When** đánh giá bản chốt mới của A, **Then** tiền cấu hình là 400.000 tiền bình + 40.000 phí khắc = **440.000 đồng**, chưa gồm phí giao; yêu cầu A xác nhận lại thay vì thu theo sự đồng ý chưa từng có với giá mới.
2. **Given** hai yêu cầu độc lập cùng dùng nguồn V750-X có lượng 1, **When** xử lý giữ, **Then** chỉ một yêu cầu có thể giữ bình đó, tổng giữ không vượt 1 và chỉ yêu cầu giữ thành công được khởi tạo thu theo điều kiện của đề.
3. **Given** A hiện chọn bản tính mới 440.000 nhưng phản hồi cũ 400.000 đến sau, **When** nhận phản hồi cũ, **Then** không ghi lùi giá hoặc cho chấp nhận bộ điều kiện hết hiệu lực; màn hình và yêu cầu phải cùng ngữ cảnh được xác nhận.
4. **Given** mã yêu cầu của A gắn với nội dung khắc “MAI”, **When** A dùng lại mã đó nhưng đổi chữ, **Then** phát hiện nội dung khác, không coi như lần gửi lại nguyên trạng và không âm thầm thay chữ trên cam kết cũ. Luồng sửa hoặc yêu cầu mới phải kiểm lại điều kiện và tồn thực tế.

Hai nhánh hợp lệ là A giữ được thì B không giữ được, hoặc B giữ được thì A không giữ được. A thấy trang trước không chứng minh A được ưu tiên hoặc đã có giữ. Tương tự, câu “B gửi yêu cầu” không đủ xác định B đã thắng thao tác giữ. Cần bằng chứng kết quả, không suy từ thứ tự kể trong đề.

**Bài 4.**

| Mốc | Nghĩa vụ giao và suất PRE-A | Nghĩa vụ hoàn và tiền có bằng chứng |
|---|---|---|
| 1 | Hủy đã duyệt: không còn phải giao; trả đúng 1 suất | Phải hoàn 450.000; chưa có khoản hoàn thành công được xác nhận |
| 2 | Không thay đổi trạng thái hủy hoặc trả suất lần nữa | RF-04 chưa rõ kết quả; chưa thể kết luận tiền hoàn thực tế bằng 0 hay 450.000 |
| 3 | Vẫn không giao, không trả thêm suất | Nhãn “Đã hoàn tiền” sai căn cứ; RF-05 tạo nguy cơ hoàn trùng, chưa có kết quả để tính tổng cuối |
| 4 | Không thay đổi lượng vì thông báo tiền | RF-04 chứng minh đã hoàn 450.000 đúng một lần; nghĩa vụ 450.000 đã được đáp ứng bởi RF-04. RF-05 còn chưa rõ nên tổng tiền thực tế cuối chưa đối soát xong |

Ba tiêu chí kiểm tra lại tối thiểu:

1. **Given** CAN-04 đã duyệt và 1 suất đã được trả, **When** gửi lại CAN-04 hoặc nhận sự kiện hủy trùng, **Then** không trả thêm suất và không mở lại giao hàng. Bằng chứng: dòng đơn, kết quả hủy và sổ biến động suất PRE-A; số dư chỉ tăng 1 vì đây là một nghĩa vụ lượng.
2. **Given** RF-04 đang chưa rõ kết quả, **When** vận hành thực hiện đối soát hoặc gửi lại cùng yêu cầu hoàn, **Then** tiếp tục theo dõi giao dịch gốc, không tạo thêm một khoản hoàn độc lập cho cùng nghĩa vụ. Bằng chứng: mã hoàn gốc, quan hệ với CAN-04 và lịch sử yêu cầu/kết quả. Mất phản hồi không chứng minh thất bại.
3. **Given** RF-04 đã có kết quả thành công, **When** cùng thông báo được gửi lại, **Then** tiền hoàn đã xác nhận vẫn là 450.000, không thành 900.000. Bằng chứng: định danh giao dịch, kết quả nguồn và tổng đối soát; số lần nhận thông báo không phải số lần chuyển tiền.

Quyết định: **chưa nghiệm thu nhánh hủy–hoàn**, vì có bằng chứng nhãn trạng thái sai và phát sinh RF-05 không kiểm soát. Cần xác minh RF-05 với bên xử lý tiền và xử lý sai lệch nếu có, sửa luồng chống hoàn trùng, rồi chạy lại ca mất phản hồi và thông báo trùng. RF-04 thành công không đủ chứng minh toàn luồng đã an toàn; cũng không đủ căn cứ khẳng định đã hoàn trùng 900.000. Không tự tạo một khoản thu để bù trong ca thử này.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao thêm thành công V750-X có khắc vào giỏ chưa chứng minh khách đã được giữ chiếc cuối?
2. Tổ hợp 500 ml – Đồng không tồn tại khác với V750-X có thật nhưng hết khả dụng ở điểm nghiệm thu nào?
3. Sau khi trang đổi sang R3-v2, dùng căn cứ nào để xét một phần lượng đã mua theo R7-v1?
4. Vì sao không lấy tổng thu 970.000 chia ba để hoàn một V500-X trong ca chính?
5. Cùng mã đặt hàng được gửi lại nhưng chữ khắc đổi từ “AN” sang “MAI” có được xem là yêu cầu lặp nguyên trạng không?
6. Tại sao hồ sơ trả được duyệt và yêu cầu hoàn đã gửi vẫn chưa đủ để hiển thị “Đã hoàn tiền”?

<details>
<summary>Đáp án và giải thích câu hỏi tự kiểm tra</summary>

1. Thêm giỏ chỉ ghi lựa chọn trong thiết kế của bài, chưa tạo giữ hàng. Phải kiểm kết quả phân bổ tại điểm chốt và tổng lượng giữ của nguồn V750-X; cấu hình có khắc cũng dùng nguồn đó.
2. Tổ hợp không tồn tại không có định danh cấu hình bán hợp lệ để dùng; không được mượn mã cũ. Biến thể hết khả dụng vẫn có định danh nhưng chưa đủ nguồn cho cam kết mua; thông điệp và hành động phải phản ánh thiếu hàng, không nói cấu hình không có trong danh mục.
3. Dùng bản điều kiện khách đã chấp nhận hoặc bằng chứng tái dựng tương đương, cùng thời điểm giao phần lượng và các điều kiện R7-v1. Trang hiện hành chỉ mô tả mua mới, không được viết lại quyền của đơn cũ.
4. Ba bình có giá thực trả khác nhau và tổng thu còn có phí khắc, phí giao. Một V500-X thực trả 300.000 − 30.000 = 270.000; ca chính không hoàn phí giao và không thu hồi ưu đãi của phần giữ lại, nên chia bình quân sẽ sai căn cứ.
5. Không. Nội dung giao dịch đã thay đổi dù mã giống nhau; phải phát hiện xung đột và chuyển sang luồng sửa hoặc yêu cầu mới hợp lệ. Nếu coi là lặp, hệ thống có thể ghi đè chữ đã duyệt hoặc sản xuất sai cam kết.
6. Duyệt trả tạo nghĩa vụ và gửi hoàn chỉ chứng minh đã khởi tạo xử lý. Kết quả có thể còn chờ hoặc thất bại; cần bằng chứng thành công gắn đúng khoản hoàn trước khi công bố hoàn tất, đồng thời không cộng trùng thông báo.

</details>

## Checklist nghiệm thu

- [ ] Đối chiếu từng cấu hình với đúng biến thể, đơn vị bán, ảnh và nội dung cá nhân hóa đã duyệt.
- [ ] Thử tổ hợp không tồn tại và biến thể hết khả dụng; không ca nào mượn mã của lựa chọn cũ.
- [ ] Đối chiếu tiền bình, giảm giá, phí khắc và phí giao từ trang đến bản chốt của từng dòng.
- [ ] Kiểm chính sách theo cấu hình và phiên bản chấp nhận, gồm lối tiếp nhận báo lỗi của hàng cá nhân hóa.
- [ ] Đổi nhanh lựa chọn và cho phản hồi về lệch thứ tự; không chấp nhận bộ thông tin ghép.
- [ ] Cho hai khách tranh V750-X cuối, gồm một cấu hình có khắc; tổng giữ hợp lệ không vượt 1.
- [ ] Gửi lại cùng mã/cùng nội dung và cùng mã/khác nội dung; phân biệt kết quả gốc với xung đột, không giữ hoặc thu thêm.
- [ ] Đối soát ca trả một phần theo đúng dòng, phần lượng đang xử lý và tiền thực trả; không chiếm lại lượng đã dành.
- [ ] Thử yêu cầu đúng trước biên và đúng biên 168 giờ; giữ riêng kết quả thời gian với quyết định thẩm định.
- [ ] Thử hoàn chưa rõ kết quả và thông báo trùng; chỉ báo hoàn thành khi có bằng chứng, tổng hoàn không tăng theo số thông báo.
- [ ] Ghi bằng chứng, phạm vi ảnh hưởng, quyết định đạt/chưa đạt/chưa đủ bằng chứng và ca kiểm tra lại cho mỗi phát hiện.

## Ghi nhớ khi bàn giao kết quả nghiệm thu

Bộ nghiệm thu có giá trị khi người khác có thể tái hiện cùng cấu hình, cùng bộ điều kiện và giải thích được chênh lệch bằng bằng chứng. Hãy giữ mối nối từ thông tin khách thấy đến bản chấp nhận, nguồn hàng, tiền và phần lượng hậu mãi.

Một trang nhiều biến thể không đạt chỉ vì mọi tổ hợp đều hiện được một con số. Kết quả đúng phải phân biệt tổ hợp không tồn tại với thiếu hàng, giá tham khảo với tiền đã chốt, cá nhân hóa với hàng trơn, nhận đặt trước với hàng sẵn, tiếp nhận yêu cầu trả với hoàn tiền hoàn tất. Chính các ranh giới đó quyết định khách có nhận được đúng cam kết và đúng quyền lợi đã mua hay không.

## Tài liệu tham khảo

- [Shopify Help Center — Variants](https://help.shopify.com/en/manual/products/variants): tra cách phân biệt sản phẩm, lựa chọn và tổ hợp biến thể, cùng việc quản lý dữ kiện/tồn của biến thể. Dùng để rà ma trận cấu hình, không suy rằng mọi cấu hình dịch vụ đều phải có SKU riêng.
- [Shopify Help Center — Refunding orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/refunding-orders): tham khảo phần hoàn một phần đơn và hoàn phí giao để kiểm tách lượng, tiền hàng và tiền vận chuyển. Quy trình của Shopify là ví dụ nền tảng, không thay chính sách giả định của cửa hàng Mây.
- [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): tra hành vi gửi lại theo cùng khóa và kiểm tham số thay đổi để xây ca mất phản hồi/xung đột. Cơ chế của bên thanh toán không tự chứng minh dòng đơn hay lượng giữ của cửa hàng cũng đã chống lặp; vẫn phải nghiệm thu từng tác động nghiệp vụ.
