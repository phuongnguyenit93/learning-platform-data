# Thực hành tổ chức danh mục cho áo, giày và bộ quà của cửa hàng mẫu

> Trọng tâm là tổ chức một danh mục mà khách tìm đúng hàng, chọn đúng biến thể và được cam kết đúng phần hàng cửa hàng có thể giao. Nguyên tắc cốt lõi: một sản phẩm xuất hiện ở nhiều lối mua hoặc được đưa vào bộ quà không làm phát sinh thêm tồn kho, thêm quyền dùng ưu đãi hay thêm tiền được hoàn.

## Mục tiêu học tập

- Dựng cây ngành hàng và các lối điều hướng cho áo, giày và bộ quà mà không nhân bản mặt hàng.
- Xác định sản phẩm, biến thể, đơn vị bán và thành phần bộ quà ở mức đủ để đặt, giữ hàng và xử lý trả một phần.
- Tính số tiền khách phải trả, lượng cần giữ và tiền hoàn từ bản chốt của từng dòng đơn.
- Viết tiêu chí nghiệm thu cho trường hợp mua bộ và mua lẻ tranh cùng đôi giày cuối, yêu cầu đặt hàng gửi lại và danh mục thay đổi sau mua.
- Bàn giao bộ dữ liệu mẫu có thể đối chiếu bằng mã, số lượng và phép tính, không chỉ bằng hình ảnh trang bán.

## 1. Nhiệm vụ và ranh giới của bộ danh mục

Cửa hàng giả định **Mộc** bán áo cotton, giày canvas và một bộ quà phối sẵn. Nhóm nghiệp vụ cần một bộ danh mục để thử các luồng tìm hàng, chọn biến thể, chốt đơn, chia phần lượng và trả hàng. Bài thực hành không yêu cầu cấu hình một nền tảng cụ thể, xây cơ sở dữ liệu hay áp dụng chính sách mặc định của nhà cung cấp nào.

Đầu ra cần trả lời đồng thời ba nhóm câu hỏi:

| Người sử dụng đầu ra | Câu hỏi phải trả lời được | Bằng chứng cần có |
|---|---|---|
| Khách mua | Tôi đang mua áo cỡ nào, đôi giày cỡ nào, bộ quà gồm những gì và trả bao nhiêu? | Tên, thuộc tính, đơn vị bán, thành phần, giá và điều kiện thể hiện rõ trước xác nhận |
| Vận hành | Lấy đúng những đơn vị hàng nào, từ kho nào và có đang giữ cho đơn khác không? | Mã nguồn hàng, định mức thành phần và lượng giữ theo giao dịch |
| Hậu mãi | Khách được trả phần nào và hoàn bao nhiêu nếu chỉ trả áo trong bộ? | Bản cấu thành và phân bổ tiền đã chốt, lịch sử giao/trả/hoàn theo phần lượng |

Bộ bàn giao gồm sáu phần: cây phân loại; bảng thuộc tính; bảng biến thể hợp lệ; bảng cấu thành bộ quà; quy tắc giá, giữ và hoàn; một hồ sơ giao dịch từ giỏ đến hậu mãi. Các bảng trong bài là **dữ liệu và chính sách giả định đã được chọn cho cửa hàng mẫu**, không phải một quy tắc chung cho mọi cửa hàng.

Không lấy tên danh mục làm định danh hàng. “Áo đi học”, “Quà cho bạn” và “Phong cách tối giản” là những cách tìm khác nhau; cùng một áo bên trong vẫn phải nối về một mặt hàng có thể bán và một nguồn tồn được quản lý.

## 2. Dựng cây quản trị và lối mua sắm trước khi nhập dữ liệu

### 2.1. Cây ngành hàng quản trị

Mộc chọn mỗi sản phẩm một ngành chính để xác định bộ thuộc tính và trách nhiệm quản trị:

```text
Danh mục quản trị
├── Thời trang
│   ├── Áo
│   │   └── Áo cotton
│   └── Giày
│       └── Giày canvas
└── Bộ quà
    └── Bộ phối áo và giày
```

Đây không phải cây chứa tồn kho. Nút “Áo cotton” quản lý các sản phẩm thuộc loại đó; số chiếc có thể hứa bán nằm ở biến thể và nguồn hàng. Không tạo một bản áo riêng ở ngành Áo và một bản nữa ở Bộ quà để có đủ dữ liệu hiển thị.

“Hộp quà” là vật tư dùng khi đóng bộ trong tình huống này, không bán lẻ cho khách. Nó được quản lý nguồn hàng nội bộ nhưng không cần xuất hiện như một sản phẩm khách có thể đặt. Nếu sau này Mộc bán hộp riêng, đó là một quyết định mở thêm mặt hàng bán được, không chỉ là bật một nhãn đang có.

### 2.2. Những lối tìm có thể cùng trỏ về sản phẩm gốc

| Lối mua sắm | Loại quan hệ | Sản phẩm xuất hiện | Điều không được suy ra |
|---|---|---|---|
| Áo cotton | Ngành chính | Áo cotton Mộc | Một lượng tồn riêng cho trang ngành |
| Giày canvas | Ngành chính | Giày canvas Mộc | Mọi cỡ giày đều còn hàng |
| Đi học nhẹ nhàng | Bộ sưu tập theo mục đích | Áo, giày, bộ quà | Các món này tự hợp thành một bộ bán chung |
| Quà tặng | Lối điều hướng | Bộ Quà Đi Học và sản phẩm lẻ có thể chọn tặng | Mọi dòng đều được hưởng giá bộ |
| Màu trắng, cỡ M | Bộ lọc thuộc tính | Những biến thể phù hợp của áo | Sản phẩm có một biến thể phù hợp thì mọi biến thể đều phù hợp |

Bộ sưu tập “Đi học nhẹ nhàng” chỉ tổ chức cách khám phá. **Bộ Quà Đi Học** là mặt hàng bán có cấu thành và giá riêng. Đặt áo và giày cạnh nhau trên một trang không tự sinh chính sách mua theo bộ; ngược lại, bán bộ phải làm rõ lượng thành phần dù trang chỉ hiển thị một ảnh hộp quà.

Áo trong bài là unisex. Nếu có hai lối “Quà cho nam” và “Quà cho nữ”, cả hai có thể dẫn đến cùng sản phẩm theo quyết định trưng bày, nhưng không được tạo hai mã tồn tương ứng chỉ vì hai tên trang khác nhau.

## 3. Chuẩn hóa thuộc tính và tập biến thể hợp lệ

### 3.1. Ba sản phẩm gốc và thuộc tính của chúng

| Mã sản phẩm | Tên sản phẩm | Ngành chính | Thuộc tính chung ở sản phẩm | Lựa chọn tạo mặt hàng bán được |
|---|---|---|---|---|
| P-AO | Áo cotton Mộc | Thời trang / Áo / Áo cotton | Thương hiệu Mộc; chất liệu cotton theo mô tả mẫu; đơn vị bán một chiếc | Màu và cỡ áo |
| P-GIAY | Giày canvas Mộc | Thời trang / Giày / Giày canvas | Thương hiệu Mộc; kiểu canvas; đơn vị bán một đôi | Màu và cỡ giày |
| P-QUA | Bộ Quà Đi Học | Bộ quà / Bộ phối áo và giày | Một bộ gồm áo, đôi giày và hộp; cấu thành chọn tại bảng bộ quà | Cấu hình bộ được Mộc cho phép bán |

Không sử dụng cùng một trường “Cỡ” không có ngữ cảnh cho cả M và 38 rồi coi chúng là các giá trị có thể thay thế. Có thể trình bày cùng nhãn dễ hiểu trên giao diện, nhưng bộ dữ liệu phải giữ được **cỡ áo** và **cỡ giày** để không lọc nhầm, ghép nhầm hoặc giao nhầm.

Bảng màu dùng tên chuẩn “Trắng” và “Đen”; dữ liệu nguồn có “trắng”, “TR” hay “white” phải được đối chiếu về lựa chọn đã quản trị. Chuẩn hóa hiển thị không cho phép tự gộp hai màu thực tế khác nhau. Tên hiển thị có thể chỉnh, còn định danh biến thể đã gắn với đơn cũ phải truy vết được.

### 3.2. Những mặt hàng thực sự được phép đặt

| Mã mặt hàng bán | Sản phẩm gốc | Lựa chọn cụ thể | Đơn vị bán | Giá công khai trước ưu đãi trong bài | Nguồn đáp ứng |
|---|---|---|---|---:|---|
| AO-COT-TR-M | P-AO | Trắng, cỡ M | Chiếc | 300.000 đồng | Cùng mã nguồn áo trắng M |
| AO-COT-TR-L | P-AO | Trắng, cỡ L | Chiếc | 300.000 đồng | Cùng mã nguồn áo trắng L |
| AO-COT-DEN-M | P-AO | Đen, cỡ M | Chiếc | 320.000 đồng | Cùng mã nguồn áo đen M |
| AO-COT-DEN-L | P-AO | Đen, cỡ L | Chiếc | 320.000 đồng | Cùng mã nguồn áo đen L |
| GIAY-CAN-TR-38 | P-GIAY | Trắng, cỡ 38 | Đôi | 700.000 đồng | Cùng mã nguồn giày trắng 38 |
| GIAY-CAN-TR-39 | P-GIAY | Trắng, cỡ 39 | Đôi | 700.000 đồng | Cùng mã nguồn giày trắng 39 |
| QUA-DIHOC-M38 | P-QUA | Áo trắng M và giày trắng 38 | Bộ | 900.000 đồng | Ghép thành phần khi nhận đơn, không có tồn bộ độc lập |

Tập trên có **bảy mặt hàng bán được**: bốn áo, hai giày và một bộ. Trong số đó, sáu mặt hàng lẻ nối tới hàng tồn trực tiếp; mặt hàng bộ dùng chung nguồn của các thành phần. Vật tư HOP-QUA có tồn riêng nội bộ nhưng không thuộc bảy lựa chọn bán này.

Mộc chưa khai báo bộ áo L–giày 39. Dù từng món đều tồn tại, hệ thống không được tự sinh thêm cấu hình bộ chỉ từ tích của các lựa chọn. Muốn mở bán cấu hình mới phải có bảng cấu thành, giá, hình/mô tả, khả năng đáp ứng và chính sách hậu mãi tương ứng.

Giá công khai trong bảng là dữ kiện của cửa hàng mẫu. Không dùng tên SKU để suy giá, ví dụ suy mọi áo đều 300.000 đồng. Trong bài, áo đen có giá khác áo trắng; tên sản phẩm gốc chung không xóa khác biệt đó.

## 4. Tổ chức bộ quà mà không tạo thêm nguồn hàng giả

### 4.1. Cấu thành có phiên bản và có định mức

Mộc chọn bán bộ ghép theo đơn, chưa đóng sẵn thành kho bộ. Cấu thành **QUA-DIHOC-M38 phiên bản B1** như sau:

| Thành phần | Mã nguồn cần giữ | Lượng cho một bộ | Đơn vị nguồn | Giá trị phân bổ trong giá bộ 900.000 đồng |
|---|---|---:|---|---:|
| Áo trắng M | AO-COT-TR-M | 1 | Chiếc | 270.000 đồng |
| Giày trắng 38 | GIAY-CAN-TR-38 | 1 | Đôi | 630.000 đồng |
| Hộp đóng bộ | HOP-QUA | 1 | Hộp | 0 đồng tiền bán phân bổ |
| **Tổng giá bộ** | | | | **900.000 đồng** |

Hai thành phần bán chính được phân bổ theo tỷ lệ 30% và 70%, tương ứng giá lẻ giả định 300.000 và 700.000 đồng. Đây là **quy tắc đã chọn của bộ mẫu**, không phải yêu cầu phải dùng giá lẻ hiện tại trong mọi lần hoàn. Giá bộ đã bao gồm hộp, không có phí hộp tách riêng; bảng phân bổ không khẳng định chi phí mua hộp bằng không.

Chính sách trả trong bài cho phép trả riêng áo hoặc riêng đôi giày của bộ nếu phần đó đủ điều kiện. Hộp không có khoản tiền bán riêng để hoàn; không đòi khách trả hộp trong nhánh trả riêng áo này. Không tính lại giá của phần giữ lại và không thu hồi phần lợi ích giá bộ. Mọi điều kiện chấp nhận khác được coi là thỏa mãn khi đề bài nói “đã chấp nhận trả”.

Khi bàn giao phải lưu dấu B1 và phân bổ 270.000/630.000 theo dòng bộ. Nếu tuần sau Mộc thay áo trong bộ hoặc bán bộ giá 950.000 đồng, đơn B1 cũ vẫn dùng cấu thành và giá đã chốt của nó. Không đọc cấu thành mới để quyết định khách cũ đã được giao hoặc được hoàn phần nào.

### 4.2. Khả năng bán bộ là kết quả đối chiếu thành phần

Trong tình huống này, các thành phần của một bộ phải lấy từ **cùng một kho** để đóng chung. Tồn khả dụng được hiểu là lượng vật lý đủ điều kiện trừ lượng đang giữ hợp lệ; hàng cách ly không được đưa vào lượng đủ điều kiện. Bảng ban đầu dưới đây không có hàng cách ly và chưa có lượt giữ:

| Mã nguồn | Kho Hà Nội HN: vật lý / đã giữ / khả dụng | Kho TP.HCM HCM: vật lý / đã giữ / khả dụng |
|---|---|---|
| AO-COT-TR-M | 2 / 0 / 2 | 2 / 0 / 2 |
| AO-COT-TR-L | 1 / 0 / 1 | 2 / 0 / 2 |
| AO-COT-DEN-M | 2 / 0 / 2 | 1 / 0 / 1 |
| AO-COT-DEN-L | 3 / 0 / 3 | 1 / 0 / 1 |
| GIAY-CAN-TR-38 | 1 / 0 / 1 | 1 / 0 / 1 |
| GIAY-CAN-TR-39 | 2 / 0 / 2 | 1 / 0 / 1 |
| HOP-QUA | 2 / 0 / 2 | 2 / 0 / 2 |

Trước giao dịch, HN có thể ghép tối đa `min(2 áo, 1 đôi giày, 2 hộp) = 1 bộ`; HCM cũng có thể ghép 1 bộ. Đây là số bộ **có thể đáp ứng theo điều kiện hiện tại**, không phải hai đơn vị tồn bộ được cộng thêm ngoài tồn áo và giày.

Đặt một bộ từ HN cần giữ 1 áo trắng M, 1 đôi giày trắng 38 và 1 hộp ở HN. Nếu khách khác mua lẻ đôi giày HN cuối, cả luồng bộ và luồng lẻ phải tranh cùng nguồn GIAY-CAN-TR-38/HN. Không cho mỗi luồng dùng một bộ đếm riêng rồi cùng hứa giao.

Nếu không giữ đủ cả ba thành phần, bộ chưa được nhận theo chính sách chốt trọn bộ. Những giữ tạm đã có cho lần thử thất bại phải được giải phóng hoặc đưa vào trạng thái xử lý bù có kiểm soát; không để áo bị treo chỉ vì giày đã hết. Giao dịch không được hiển thị đã nhận bán thành công trong lúc còn thiếu một thành phần bắt buộc.

## 5. Chốt quy tắc tiền và dữ liệu dòng trước khi chạy giao dịch

Mộc chọn các quy tắc sau cho luồng chính:

1. Giá và tồn chỉ được cam kết sau khi kiểm tra tại điểm nhận đơn. Thêm vào giỏ chưa giữ hàng.
2. Mã **AO10** giảm 10% cho áo mua lẻ; không áp cho bộ quà, giày hoặc hộp. Mỗi đơn vị áo lẻ nhận cùng tỷ lệ trong ví dụ, không có hạn mức hoặc trần giảm khác.
3. Bộ giá 900.000 đồng không nhận AO10 trên phần áo nằm bên trong. Việc sản phẩm áo đồng thời xuất hiện ở trang “Áo” không làm bộ được nhận thêm mã.
4. Phí giao đơn mẫu là 40.000 đồng cho một lần giao từ HN. Trong nhánh trả sau khi giao thành công, phí này không được hoàn.
5. Trả một phần dùng tiền thực trả của phần lượng đã chốt, không lấy giá niêm yết mới. Phần tiền đang được dành cho yêu cầu hoàn còn xử lý cũng phải được tính khi xét yêu cầu mới.
6. Cùng mã yêu cầu, cùng khách và cùng nội dung gửi lại phải nối về giao dịch gốc; cùng mã nhưng nội dung khác phải được phát hiện xung đột, không âm thầm đổi giỏ đã chốt.

Mỗi dòng thương mại cần giữ tối thiểu: mặt hàng bán, lựa chọn cụ thể, đơn vị và lượng đặt; bản giá và căn cứ ưu đãi; tiền thực trả; nhóm đáp ứng. Riêng dòng bộ cần thêm cấu thành B1, định mức nguồn, lượng thành phần và phân bổ tiền. Một dòng bộ có thể được trình bày gọn trên hóa đơn trải nghiệm, nhưng phần bên trong không được mất khỏi hồ sơ thực hiện và hậu mãi.

Phải phân biệt ba quan hệ: **dòng khách mua**, **phần hàng lấy từ nguồn** và **phần tiền có thể hoàn**. Chúng liên kết nhưng không luôn trùng một-một. Một dòng bộ chứa ba loại nguồn; hộp cần lấy nhưng không có tiền bán riêng; áo trong bộ và áo lẻ dù cùng loại vẫn có thể có căn cứ tiền khác nhau.

```mermaid
flowchart TD
    A["Khách tìm qua ngành hoặc bộ sưu tập"] --> B["Chọn mặt hàng và cấu hình hợp lệ"]
    B --> C["Lập dòng giỏ và đơn vị bán"]
    C --> D["Tính giá và quyền ưu đãi theo dòng"]
    D --> E["Khách xác nhận bản tính và điều kiện"]
    E --> F["Phân rã bộ theo cấu thành đã chọn"]
    F --> G["Giữ nguồn chung ở kho đáp ứng"]
    G --> H{"Giữ đủ toàn bộ phần bắt buộc?"}
    H -->|Không| I["Không nhận bán và xử lý phần giữ tạm"]
    H -->|Có| J["Chốt đơn và theo dõi khoản thu"]
    J --> K["Đóng giao theo dòng và thành phần"]
    K --> L["Trả một phần theo lượng và tiền đã chốt"]
```

Sơ đồ không ấn định một thuật toán kỹ thuật. Nó thể hiện các kết quả nghiệp vụ phải nối được: chọn đúng → tính đúng → giữ đúng → thực hiện đúng → bảo toàn căn cứ hậu mãi. Các kết quả thanh toán chưa rõ cần được xác minh theo giao dịch gốc, không được dùng mũi tên trên sơ đồ để mặc định mọi lần thu đều thành công.

## 6. Ví dụ hoàn chỉnh: giỏ có áo lẻ và bộ quà

### 6.1. Dữ kiện của lần mua O-MOC-01

Khách An chọn 1 bộ QUA-DIHOC-M38 và 2 áo AO-COT-DEN-L. Địa chỉ đủ điều kiện nhận từ HN; cửa hàng chọn HN cho toàn bộ giỏ. Khách dùng AO10, đồng ý phí giao 40.000 đồng và chính sách trả từng phần đã nêu. Không có thuế, phụ phí hoặc ưu đãi khác cần cộng thêm trong bài.

| Dòng khách mua | Mặt hàng | Lượng | Giá trước ưu đãi dòng | Giảm AO10 | Tiền hàng thực trả |
|---|---|---:|---:|---:|---:|
| L1 | QUA-DIHOC-M38, cấu thành B1 | 1 bộ | 900.000 | 0 | 900.000 |
| L2 | AO-COT-DEN-L | 2 chiếc | 640.000 | 64.000 | 576.000 |
| **Tổng tiền hàng** | | | **1.540.000** | **64.000** | **1.476.000** |
| Phí giao | Giao từ HN | 1 khoản | 40.000 | 0 | 40.000 |
| **Tổng khách chấp nhận trả** | | | | | **1.516.000 đồng** |

Mỗi áo đen ở L2 có tiền thực trả `320.000 × 90% = 288.000 đồng`. Áo trắng bên trong L1 có phần tiền 270.000 đồng theo giá bộ, không nhận AO10 lần nữa. Nếu giảm thêm 10% của 270.000 đồng vì thấy nó là áo, tổng giỏ đã sai chính sách loại trừ bộ.

### 6.2. Bảng phân rã để giữ và giao

| Dòng gốc / thành phần | Nguồn ở HN | Lượng phải giữ | Khả dụng trước giữ | Khả dụng sau giữ hợp lệ |
|---|---|---:|---:|---:|
| L1 / áo | AO-COT-TR-M | 1 chiếc | 2 | 1 |
| L1 / giày | GIAY-CAN-TR-38 | 1 đôi | 1 | 0 |
| L1 / hộp | HOP-QUA | 1 hộp | 2 | 1 |
| L2 | AO-COT-DEN-L | 2 chiếc | 3 | 1 |

Không có dòng giữ thêm “1 bộ trong kho bộ”. L1 có một lượng bán nhưng được đáp ứng bằng ba nguồn. L2 chỉ giữ hai chiếc đen L, không giữ cả họ sản phẩm P-AO. Nguồn ở HCM không đổi bởi thao tác giữ HN.

Khi giao xong, vật lý HN tương ứng còn: áo trắng M 1, giày trắng 38 là 0, hộp 1 và áo đen L 1. Các giữ của chính đơn được kết thúc cùng việc ghi nhận xuất đúng lượng; không vừa trừ vật lý vừa tiếp tục trừ thêm giữ đã chuyển xong để làm khả dụng âm. Hồ sơ lịch sử vẫn phải cho thấy O-MOC-01 đã dùng những nguồn đó.

### 6.3. Nhật ký đầu-cuối và nhánh trả áo trong bộ

| Mốc | Bằng chứng / hành động | Kết quả phải thể hiện |
|---|---|---|
| E1 | An chọn bộ B1 và hai áo đen L | Giỏ có 2 dòng thương mại; chưa giữ hàng và chưa thu |
| E2 | An xác nhận bản tính Q1 | Tổng 1.516.000 đồng, AO10 chỉ giảm L2, có điều kiện hậu mãi theo phần lượng |
| E3 | Yêu cầu R-MOC-01 giữ đủ từ HN | Bốn dòng nguồn đúng bảng 6.2; đơn được nhận theo chính sách đã công bố |
| E4 | An gửi lại R-MOC-01 cùng nội dung do mất phản hồi | Trả lại O-MOC-01 hoặc tiến độ của nó; không có đơn thứ hai hay giữ thứ hai |
| E5 | Khoản thu P-MOC-01 xác nhận thành công | Đã thu 1.516.000 đồng một lần; chưa suy rằng hàng đã được giao |
| E6 | HN đóng bộ và giao cùng hai áo lẻ | L1 được đối chiếu đúng áo M, giày 38, hộp; L2 đủ hai áo đen L |
| E7 | Khách nhận đủ theo bằng chứng của ca | Giao hoàn tất; lưu lịch sử đơn và nguồn, không xóa cấu thành B1 |
| E8 | Yêu cầu T-MOC-01 trả riêng áo trắng M trong bộ được chấp nhận | Gắn L1/thành phần áo, lượng 1 chiếc; giày và áo lẻ không bị ghi là đã trả |
| E9 | Hàng trả được tiếp nhận và kiểm tra | Theo dõi hàng trắng M trả về; chưa tự tăng khả dụng khi chưa có quyết định đủ điều kiện bán lại |
| E10 | Yêu cầu hoàn F-MOC-01 được duyệt và gửi | Quyền hoàn 270.000 đồng; trạng thái đang hoàn nếu chưa có kết quả thành công |
| E11 | F-MOC-01 xác nhận hoàn thành | Đã hoàn 270.000 đồng một lần; khách thực chi còn 1.246.000 đồng |

Đối chiếu độc lập sau E11: giày trong bộ 630.000 + hai áo đen lẻ 576.000 + phí giao 40.000 = **1.246.000 đồng**. Khoản hoàn không phải 300.000 đồng theo giá lẻ của áo trắng, không phải 288.000 đồng theo áo đen ở L2 và không phải 900.000 đồng của toàn bộ quà.

Nếu F-MOC-01 được thông báo thành công hai lần, tổng đã hoàn vẫn là 270.000 đồng. Nếu khách mở yêu cầu khác cho chính chiếc áo đã được dành cho T-MOC-01, hệ thống phải phát hiện phần lượng đã sử dụng, kể cả khi khoản hoàn đầu chưa kết thúc; đổi mã yêu cầu không làm phát sinh thêm một chiếc được trả.

### 6.4. Sản phẩm BA cần bàn giao từ ví dụ

Bộ mẫu hoàn chỉnh không chỉ là bảng tổng tiền. Bản bàn giao phải nối được: QUA-DIHOC-M38/B1 → L1 → áo trắng M tại HN → T-MOC-01 → 270.000 đồng được hoàn. Chuỗi tương tự của giày vẫn còn nguyên dù áo đã trả; không sửa L1 thành lượng đặt bằng không để mô tả trả một thành phần.

Có bốn quyết định thiết kế cần giải thích:

1. **Một nguồn cho cùng một hàng vật lý:** bán lẻ và bán trong bộ dùng chung GIAY-CAN-TR-38/HN để không cam kết đôi cuối hai lần.
2. **Tách cấu thành khỏi phân loại:** đặt sản phẩm vào trang Quà tặng không làm nó thành thành phần bộ; chỉ bảng B1 quyết định bộ phải giao gì.
3. **Chốt phân bổ tiền cùng điều kiện mua:** hậu mãi có thể tính 270.000 đồng mà không dùng giá hoặc cây danh mục hôm trả hàng.
4. **Tách tiền, lượng và chất lượng hàng trả:** hoàn tiền không tự chứng minh hàng đủ điều kiện bán lại; nhận hàng trả cũng không tự chứng minh tiền đã hoàn thành công.

### 6.5. Những nhánh ngoại lệ độc lập

**Đôi giày cuối bị mua lẻ trước khi nhận bộ:** nếu khách khác đã giữ hợp lệ GIAY-CAN-TR-38/HN, O-MOC-01 không được chốt bộ HN. Có thể đề xuất phương án HCM nếu đủ thành phần, nhưng phải kiểm tra lại điều kiện và có xác nhận phù hợp nếu thay đổi phí hoặc cam kết giao. Không tự lấy giày 39 hoặc áo L để làm đủ bộ M38.

**Hết hộp dù còn áo và giày:** theo cấu thành bắt buộc B1, chưa thể nhận bán bộ. Không coi hộp có giá phân bổ 0 đồng là thành phần tùy chọn. Nếu Mộc chấp nhận giao không hộp, cần một phương án hàng và điều kiện mới được xác nhận, không giả vờ vẫn giao đủ B1.

**Cấu thành B2 xuất hiện trong khi R-MOC-01 đang xử lý:** bản gửi lại đúng R-MOC-01 không được nhận cấu thành mới. Nếu khách chủ động đổi bộ trước khi đơn được chốt, phải có bản tính, kiểm tra nguồn và xác nhận của yêu cầu mới hoặc luồng thay đổi được kiểm soát.

**Thanh toán thành công đến muộn sau khi giữ đã hết:** không lấy tiền thành công làm quyền chiếm lại đôi giày đã hứa cho người khác. Phải ghi khoản đã thu, xác minh khả năng đáp ứng và xử lý nghĩa vụ tiền theo nhánh đã công bố. Không tạo thêm một lần thu hoặc thông báo đã giao chỉ vì nhận thông báo tiền muộn.

## 7. Tiêu chí nghiệm thu của bộ danh mục

### AC1 — Nhiều lối vào vẫn là cùng mặt hàng

**Given** AO-COT-TR-M xuất hiện ở ngành Áo và bộ sưu tập Đi học nhẹ nhàng, **When** khách xem và thêm cùng lựa chọn qua hai lối, **Then** cả hai hành động nối về đúng cùng mặt hàng. Quy tắc cộng hay cập nhật lượng của giỏ phải rõ; không tạo hai nguồn tồn chỉ vì hai trang.

### AC2 — Chỉ cấu hình đã khai báo được bán thành bộ

**Given** danh mục có áo L và giày 39 mua lẻ nhưng chỉ mở QUA-DIHOC-M38, **When** khách chọn bộ, **Then** không tự xuất hiện bộ L39. Không dùng một tổ hợp chưa có cấu thành, giá và chính sách để nhận đơn.

### AC3 — Ưu đãi không xuyên qua phạm vi loại trừ

**Given** giỏ theo bảng 6.1 và mã AO10, **When** tính tiền, **Then** giảm đúng 64.000 đồng cho L2, không giảm thêm phần áo trong L1. Tổng phải trả đúng 1.516.000 đồng theo phí và giả định của ca.

### AC4 — Bộ và mua lẻ tranh cùng đôi cuối

**Given** HN còn một đôi GIAY-CAN-TR-38 khả dụng và không cho bán vượt tồn, **When** yêu cầu bộ và yêu cầu mua lẻ cùng tranh nguồn này, **Then** tổng lượng giữ hợp lệ của hai yêu cầu không vượt một đôi. Luồng thua không được tiếp tục cam kết đôi đó hoặc dùng tồn HCM mà không kiểm tra điều kiện đáp ứng tương ứng.

### AC5 — Thiếu một thành phần thì không nhận đủ bộ

**Given** đủ áo và giày nhưng HOP-QUA/HN không khả dụng, **When** chốt B1 từ HN, **Then** không báo nhận bán thành công B1. Những phần giữ tạm của lần thử thất bại không được treo vô hạn hoặc làm mất nguồn cho giao dịch khác.

### AC6 — Gửi lại không làm tăng cam kết

**Given** R-MOC-01 đã được tiếp nhận với đúng khách và nội dung, **When** yêu cầu đó được gửi lại, **Then** chỉ có một kết quả đặt nghiệp vụ, một nhóm giữ của nó và một khoản thu theo luồng. Cùng mã nhưng sửa bộ hoặc số lượng phải được phát hiện là khác nội dung.

### AC7 — Trả áo không biến thành trả toàn bộ quà

**Given** O-MOC-01 đã giao đủ và T-MOC-01 chỉ được chấp nhận cho áo trắng M của L1, **When** xử lý, **Then** lượng và tiền của đúng thành phần được cập nhật; giày, hộp và hai áo lẻ không bị ghi trả theo. Quyền hoàn của nhánh là 270.000 đồng, không lấy giá áo hiện tại.

### AC8 — Lịch sử danh mục mới không sửa căn cứ đơn cũ

**Given** đơn chốt B1 với phân bổ 270.000/630.000, **When** Mộc đổi cấu thành hoặc chuyển sản phẩm sang ngành khác, **Then** hồ sơ mua và hậu mãi vẫn tra đúng dấu B1 đã chốt. Thay đổi trưng bày không tự tạo hoặc hủy một nghĩa vụ hoàn.

### AC9 — Nhận hàng trả và hoàn tiền có kết quả riêng

**Given** áo đã nhận trả nhưng đang chờ đánh giá bán lại, và khoản hoàn đã gửi nhưng chưa có kết quả cuối, **When** xem tiến độ, **Then** hàng không tự khả dụng trở lại, tiền không tự được ghi đã hoàn. Tin lặp không cộng thêm tồn hoặc hoàn thêm tiền.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả trên giao dịch mẫu | Cách sửa |
|---|---|---|
| Sao chép áo sang từng danh mục để dễ trình bày | Một chiếc được đếm như nhiều nguồn, lịch sử giá/hoàn không nối được | Một sản phẩm gốc và mặt hàng ổn định, các trang giữ quan hệ trưng bày |
| Tạo mọi tổ hợp từ danh sách cỡ và màu | Khách đặt cấu hình bộ chưa được cửa hàng chấp thuận | Khai báo tập biến thể và cấu hình thực sự được bán |
| Ghi đơn vị giày là chiếc trong khi giá là đôi | Giữ, giao hoặc hoàn sai một nửa lượng | Chốt đơn vị bán và đơn vị nguồn, nêu hệ số khi khác nhau |
| Tạo tồn ảo cho bộ rồi không trừ thành phần | Bộ và mua lẻ cùng nhận đôi cuối | Tính khả năng đáp ứng từ nguồn chung, giữ đúng thành phần theo B1 |
| Hộp giá phân bổ 0 nên không cần giữ | Đơn được chấp nhận nhưng không thể đóng đủ cam kết | Tách nghĩa vụ vật lý khỏi giá trị tiền phân bổ |
| Áp AO10 lên mọi thứ có chứa áo | Bộ nhận ưu đãi ngoài chính sách, tiền hoàn khó đối chiếu | Xét phạm vi mặt hàng bán và điều kiện đã công bố, không dựa vào từ khóa |
| Dùng giá lẻ mới để hoàn áo trong bộ cũ | Hoàn vượt hoặc thiếu tiền thực trả của thành phần | Giữ dấu phân bổ tiền và cấu thành tại điểm chốt |
| Trả một áo thì giảm lượng đặt của cả bộ xuống 0 | Mất bằng chứng giày đã giao và quyền hậu mãi còn lại | Giữ lượng đặt gốc, theo dõi trả theo thành phần và phần lượng |
| Cộng lại nguồn ngay khi tạo yêu cầu hoàn | Hàng chưa nhận/kiểm tra đã được hứa cho khách mới | Chỉ tăng lượng đủ bán khi có bằng chứng và quyết định phù hợp |

## Bài thực hành

### Bài 1 — Phân loại, cấu hình và định mức

Mộc muốn thêm áo xanh M và một cấu hình bộ áo xanh M–giày trắng 39. Giá lẻ áo mới 350.000 đồng; giá bộ mới 950.000 đồng; định mức dự kiến là một áo, một đôi giày và một hộp. Trong cùng đợt, nhóm nội dung muốn đưa bộ mới vào cả trang Quà tặng và Đi học nhẹ nhàng.

Hãy lập bảng những bản ghi cần bổ sung hoặc quan hệ cần tạo. Nêu rõ đâu là sản phẩm gốc đã có, đâu là biến thể mới, đâu là cấu hình bộ mới và đâu chỉ là lối trưng bày. Chỉ ra ít nhất ba quy tắc chưa đủ dữ kiện để cho phép mở bán, thay vì tự suy ra chúng từ giá niêm yết.

### Bài 2 — Cùng loại áo nhưng khác căn cứ hoàn

Xét một giao dịch độc lập: khách mua 1 bộ B1 giá 900.000 đồng và 1 áo trắng M mua lẻ giá 300.000 đồng; AO10 chỉ áp áo lẻ; phí giao 30.000 đồng không hoàn trong các nhánh trả sau giao. Phân bổ B1 vẫn là áo 270.000, giày 630.000, hộp 0. Tất cả hàng đã giao đủ và thu đủ, không có khoản giảm hoặc phí nào khác.

Tính tổng đã thu. Xét **hai nhánh độc lập**, không cộng dồn: nhánh A khách trả áo lẻ; nhánh B khách trả áo trong bộ. Tính tiền hoàn và thực chi còn lại của mỗi nhánh. Nêu dữ kiện cần biết để xác định chiếc nào được trả khi cùng hai áo trắng M được giao đến một địa chỉ; không giả định màu và cỡ đủ để xác định dòng nguồn.

### Bài 3 — Đôi cuối của bộ và tin gửi lại

Kho X có 2 áo trắng M, 1 đôi giày trắng 38 và 1 hộp khả dụng; không có kho thay thế trong bài. Bộ B1 bắt buộc đủ ba thành phần và không cho bán vượt tồn. Khách K1 gửi yêu cầu đặt một bộ bằng R1; khách K2 gửi yêu cầu mua lẻ một đôi giày 38 bằng R2. Hai yêu cầu tranh cùng nguồn, chưa yêu cầu nào được giữ trước khi ca bắt đầu. Sau đó K1 gửi lại R1 với nội dung không đổi.

Hãy mô tả hai nhánh hợp lệ tùy yêu cầu thắng quyền giữ; lượng khả dụng còn lại của ba nguồn trong mỗi nhánh sau khi xử lý xong việc giữ/giải phóng; kết quả của lần gửi lại R1; và điều chưa thể kết luận về tiền hoặc giao hàng chỉ từ bằng chứng giữ.

### Bài 4 — Bàn giao bộ cũ khi cấu thành mới và khoản hoàn cùng đang mở

Một giao dịch độc lập O-T4 đã thu đủ và giao đủ: L1 là một bộ K-AO-GIAY cấu thành C1, gồm 1 áo trắng M, 1 đôi giày trắng 38 và 1 hộp; giá bộ 840.000 đồng được chốt phân bổ áo 280.000, giày 560.000, hộp 0. L2 là một áo trắng M mua lẻ giá 300.000 đồng, giảm 10% riêng dòng; phí giao 30.000 đồng không hoàn. Không có thuế, khoản giảm hay phụ phí khác. Chính sách cho phép trả riêng thành phần đủ điều kiện, không tính lại phần khách giữ.

Sau giao hàng, cửa hàng thay cấu hình đang bán thành C2 dùng áo L và giày 39, giá 900.000 đồng. O-T4 vẫn giữ dấu C1. Yêu cầu T1 trả đúng chiếc áo của L1/C1 đã được chấp nhận; khoản hoàn F1 là 280.000 đồng đang xử lý, chưa có bằng chứng hoàn thành. Chiếc áo trả đã vào khu kiểm tra, chưa có quyết định đủ điều kiện bán lại. Khách gửi T2 khác mã nhưng cũng xin trả chính chiếc áo L1/C1 đó; áo lẻ L2 chưa có yêu cầu trả nào.

Hãy bàn giao: (a) bảng nối dòng bán, thành phần, phần lượng và căn cứ tiền; (b) tổng đã thu, tổng đã hoàn thành công, tiền đang dành cho F1 và thu ròng hiện tại; (c) kết quả xét T2 và tiền của một yêu cầu mới hợp lệ trả áo L2 nếu được chấp nhận, không tự coi yêu cầu mới đã được gửi hoặc đã hoàn; (d) thu ròng khi chỉ F1 hoàn tất; (e) ba tiêu chí Given–When–Then cho C2, thông báo F1 lặp và hàng trả chờ kiểm tra. Không dùng giá C2 hoặc giá áo hôm nay để tính lại C1.

<details>
<summary>Gợi ý đối chiếu bốn bài thực hành</summary>

**Bài 1.** Không tạo lại P-AO hoặc P-GIAY chỉ vì có thêm lựa chọn. Bổ sung biến thể áo xanh M vào đúng sản phẩm gốc với mã nguồn và đơn vị chiếc; bổ sung cấu hình bộ mới ở P-QUA với mã riêng, cấu thành trỏ đúng áo mới, giày 39 và hộp. Hai trang Quà tặng/Đi học nhẹ nhàng giữ liên kết đến cấu hình hoặc sản phẩm đúng phạm vi; không nhân tồn.

Những điều phải chốt trước mở bán gồm: phân bổ giá bộ 950.000 đồng cho thành phần và quy tắc trả từng phần; mã ưu đãi nào áp/loại trừ bộ; điều kiện nguồn đủ cùng kho hay được chia kho; cơ chế giữ/nhả và điều kiện thay thế khi thiếu. Không tự lấy tỷ lệ B1 cho bộ mới nếu cửa hàng chưa chọn. Giá 950.000 đồng một mình không chứng minh tiền hoàn của áo, điều kiện dùng AO10 hoặc khả năng đóng bộ.

**Bài 2.** Áo lẻ giảm 30.000 đồng nên tiền hàng là 900.000 + 270.000 = 1.170.000 đồng. Cộng phí giao, tổng đã thu **1.200.000 đồng**. Nhánh A hoàn áo lẻ **270.000 đồng**, thực chi còn **930.000 đồng**, bằng bộ 900.000 + phí 30.000. Nhánh B cũng hoàn **270.000 đồng** theo B1, thực chi còn **930.000 đồng**, nhưng cấu phần còn lại khác: giày bộ 630.000 + áo lẻ 270.000 + phí 30.000.

Hai số tiền tình cờ bằng nhau không khiến hai dòng trở thành một nghĩa vụ. Cần liên kết yêu cầu trả với dòng thương mại, phần thành phần của bộ nếu có, lượng đã giao và lượng còn có thể trả; đối chiếu bằng chứng giao/đóng hàng phù hợp. Nếu chưa đủ để phân biệt, phải xác minh thay vì ghi cả hai áo đã trả hoặc chọn tùy tiện. Trường hợp bộ khác giá hoặc áo lẻ không có AO10 có thể tạo tiền hoàn khác nhau, nên bỏ liên kết chỉ vì ca này có cùng số là sai.

**Bài 3.** Nếu R1 thắng: giữ 1 áo, 1 đôi giày, 1 hộp cho bộ; sau giữ khả dụng còn áo 1, giày 0, hộp 0. R2 không giữ được đôi giày. Gửi lại R1 trả về cùng giao dịch/tiến độ, không giữ thêm.

Nếu R2 thắng: giữ 1 đôi giày cho mua lẻ; R1 không thể được chấp nhận B1. Sau khi các giữ tạm của lần thử R1 đã giải phóng, khả dụng còn áo 2, giày 0, hộp 1. Nếu đang ở giữa quá trình bù, phải hiển thị việc còn mở thay vì tuyên bố ngay số cuối; không để phần áo/hộp bị treo mà vẫn báo ca đã kết thúc. Gửi lại R1 không tự tạo đơn mới hoặc giành lại nguồn giày; nó nối về kết quả/tiến độ yêu cầu ban đầu theo phạm vi chống trùng đã chọn.

Trong cả hai nhánh, chỉ một quyền giữ hợp lệ được gắn với đôi giày. Thứ tự nêu K1 trong đề không chứng minh R1 được xử lý thắng. Chưa có bằng chứng tiền hoặc giao thì không được kết luận đã thu, đã hoàn hay đã giao; người thắng giữ chỉ mới có kết quả về tài nguyên theo điều kiện của ca.

**Bài 4.** Bảng bàn giao tại thời điểm F1 còn đang xử lý:

| Phạm vi | Căn cứ mua đã chốt | Phần lượng hậu mãi hiện tại | Căn cứ tiền |
|---|---|---|---:|
| L1/C1, áo trắng M | 1 chiếc trong bộ 840.000 đồng | 1 chiếc đã dành cho T1; không còn chiếc thứ hai của cùng phạm vi để T2 nhận | 280.000 đồng đang dành cho F1 |
| L1/C1, giày trắng 38 | 1 đôi trong C1, đã giao | Chưa có yêu cầu trả trong dữ kiện | 560.000 đồng theo C1 |
| L1/C1, hộp | 1 hộp phải giao | Không có yêu cầu trả trong nhánh này | 0 đồng tiền bán phân bổ, không có nghĩa là hộp không tồn tại |
| L2, áo trắng M mua lẻ | 1 chiếc, 300.000 đồng giảm 10% | Chưa dùng quyền trả | 270.000 đồng tiền hàng thực trả |
| Phí giao | Một khoản đã thực hiện | Không hoàn theo chính sách bài | 30.000 đồng |

Tổng đã thu là `840.000 + 300.000 × 90% + 30.000 = 1.140.000 đồng`. Tổng hoàn thành công hiện tại là **0 đồng**, tiền đang dành cho F1 là **280.000 đồng**, nên thu ròng theo tiền hoàn đã thành công vẫn là **1.140.000 đồng**. Không trừ F1 khỏi chỉ tiêu đã hoàn trước khi có bằng chứng, nhưng phải dành phần lượng và tiền tương ứng để không chấp nhận nghĩa vụ trùng.

T2 không được tạo thêm quyền trả hoặc khoản hoàn cho chiếc áo đã gắn T1; mã mới không tạo thêm một đơn vị hàng. L2 là phạm vi khác, chưa dùng quyền trả: nếu sau đó có một yêu cầu mới đủ điều kiện và được chấp nhận, tiền hàng được hoàn của riêng áo L2 là **270.000 đồng**. Đây là giá trị có thể xét, không phải một khoản đã hoàn hay quyền của T2 trên L1. Khi **chỉ F1** hoàn thành, tổng hoàn thành công là 280.000 đồng và thu ròng còn **860.000 đồng**, đối chiếu bằng giày C1 560.000 + áo lẻ 270.000 + phí 30.000. Không cộng tiếp một khoản hoàn L2 chưa phát sinh.

Ba tiêu chí nghiệm thu có thể bàn giao:

1. **Given** O-T4 đã chốt C1 và danh mục hiện tại là C2, **When** tra cứu giao hàng hoặc xét trả của O-T4, **Then** vẫn hiện áo M, giày 38 và phân bổ 280.000/560.000 của C1; không thay bằng cấu thành hay giá C2.
2. **Given** F1 đã hoàn thành 280.000 đồng một lần, **When** nhận lại thông báo thành công cùng F1, **Then** tổng hoàn vẫn 280.000 đồng, thu ròng vẫn 860.000 đồng và không khởi tạo khoản hoàn độc lập khác. Khi F1 còn xử lý thì kết quả phải tiếp tục là đang xử lý, không báo đã hoàn.
3. **Given** áo của T1 đã nhận nhưng chưa đạt quyết định bán lại, **When** tổng hợp nguồn khả dụng sau nhận trả hoặc sau hoàn, **Then** không tự cộng áo vào lượng được hứa bán. Việc hoàn thành tiền cũng không thay bằng chứng kiểm tra chất lượng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao thêm một trang “Quà cho bạn” không tự làm tăng số mặt hàng bán được hoặc số lượng tồn của bộ mẫu?
2. Nếu áo, giày và hộp đủ khi cộng cả hai kho, vì sao vẫn có thể không đáp ứng được một bộ bắt buộc đóng từ cùng kho?
3. Hộp có phần tiền phân bổ bằng 0 có thể bị bỏ qua khi giữ và giao bộ không? Vì sao?
4. Vì sao “khách đã nhận một áo trắng M” chưa đủ để chọn căn cứ hoàn khi đơn có cả áo lẻ và áo trong bộ?
5. Tại sao cần giữ đồng thời phiên bản cấu thành, phân bổ tiền và lịch sử phần lượng thay vì chỉ giữ tên bộ và tổng tiền?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Trang là một quan hệ trưng bày.** Nó dẫn đến mặt hàng đã có, không tự tạo lựa chọn mua, cấu thành hay nguồn hàng mới. Nếu muốn bán một bộ mới, cửa hàng phải khai báo mặt hàng và quy tắc riêng thay vì coi thao tác thêm trang là đã hoàn tất nghiệp vụ.
2. **Điều kiện cùng kho giới hạn tập nguồn được phối hợp.** Ví dụ chỉ HN có áo, chỉ HCM có giày và cả hai có hộp thì tổng toàn hệ thống đủ từng loại, nhưng không kho nào đủ cả bộ. Cần kiểm tra tổ hợp nguồn đáp ứng, không lấy tổng theo mã rồi bỏ qua ràng buộc đóng hàng.
3. **Không.** Phân bổ 0 mô tả tiền bán, còn cấu thành B1 mô tả nghĩa vụ vật lý. Hộp vẫn là thành phần bắt buộc với định mức một hộp; thiếu nó thì không được báo đã nhận đủ bộ theo chính sách mẫu.
4. **Màu và cỡ mô tả hàng nhưng chưa xác định dòng mua.** Hai chiếc có thể cùng mã vật lý nhưng thuộc dòng thương mại và điều kiện giá khác nhau. Yêu cầu trả phải nối tới dòng hoặc thành phần cùng phần lượng còn đủ điều kiện, kể cả khi số tiền của hai căn cứ tình cờ bằng nhau.
5. **Ba dấu vết trả lời ba câu hỏi khác nhau:** đã hứa giao gì, phần đó mang bao nhiêu tiền và quyền hậu mãi đã dùng tới đâu. Chỉ tên và tổng không ngăn được lấy cấu thành mới áp đơn cũ, hoàn theo giá hiện tại hoặc hoàn hai lần cùng một áo trong bộ.

</details>

## Checklist nghiệm thu

- [ ] Cây quản trị, bộ sưu tập, bộ lọc và cấu thành bộ được mô tả bằng những quan hệ riêng, không nhân bản nguồn tồn theo trang.
- [ ] Danh sách mặt hàng bán khớp đúng tập biến thể cho phép; không tự sinh bộ từ tổ hợp màu và cỡ chưa duyệt.
- [ ] Áo dùng đơn vị chiếc, giày dùng đơn vị đôi và bộ dùng định mức thành phần rõ ràng.
- [ ] Phân rã đúng một bộ B1 thành áo trắng M, giày trắng 38 và hộp, có phiên bản và nguồn truy vết.
- [ ] Kiểm tra đủ thành phần theo điều kiện cùng kho; bộ và mua lẻ tranh cùng nguồn giày cuối.
- [ ] AO10 giảm đúng phạm vi áo lẻ, không giảm tiếp áo nằm trong bộ đã bị loại trừ.
- [ ] Tổng tiền theo dòng và phí giao bằng tổng khách chấp nhận; phần tiền bộ phân bổ đủ và không được tính lại bằng giá mới.
- [ ] Yêu cầu đặt gửi lại cùng nội dung nối giao dịch gốc; cùng mã khác cấu hình hoặc lượng được phát hiện xung đột.
- [ ] Trả một thành phần chỉ sử dụng đúng phần lượng của nó; tính cả lượng và tiền đang dành cho yêu cầu chưa kết thúc để chặn hoàn chồng.
- [ ] Phân biệt đã nhận trả, đủ điều kiện bán lại, duyệt hoàn và hoàn thành tiền bằng bằng chứng riêng; sự kiện lặp không cộng tác động lần nữa.
- [ ] Khi danh mục hoặc cấu thành hiện tại đổi, hồ sơ mua cũ vẫn tra đúng mặt hàng, B1, phân bổ tiền và phần lượng đã giao/trả.

## 8. Ghi nhớ khi bàn giao danh mục cửa hàng mẫu

Một cây ngành hàng đẹp chỉ hoàn thành phần khám phá. Bộ danh mục có thể dùng để triển khai nghiệp vụ khi mỗi lựa chọn khách mua nối được tới đúng nguồn cần giữ, đúng giá thực trả và đúng quyền hậu mãi của từng phần lượng.

Với áo, giày và bộ quà, câu hỏi quyết định là: “Đây là một lối tìm khác, một biến thể khác, một mặt hàng bán khác hay một cách dùng chung nguồn?” Trả lời rõ câu đó giúp tránh nhân bản tồn, áp ưu đãi vượt phạm vi và hoàn sai khi khách chỉ trả một áo trong bộ.

Khi xem lại ca O-MOC-01, phải đọc được đồng thời hai dòng thương mại, bốn dòng nguồn giữ và một nhánh hoàn 270.000 đồng của đúng thành phần. Không thay một lớp bằng lớp khác và không dùng danh mục hiện tại để xóa dấu cam kết đã chốt.

## Tài liệu tham khảo

1. [Shopify Help Center — Adding variants](https://help.shopify.com/en/manual/products/variants/add-variants). Tra cứu lựa chọn màu/cỡ và thông tin giá, tồn, giao hàng ở cấp biến thể; đối chiếu mức dữ liệu cần có cho áo và giày trong bộ mẫu.
2. [Shopify Help Center — Creating collections and adding products](https://help.shopify.com/en/manual/products/collections/create-collection). Tra cứu quan hệ giữa sản phẩm, biến thể và nguồn đưa vào bộ sưu tập; dùng để phân biệt lối mua sắm với mặt hàng và nguồn đáp ứng.
3. [Shopify Help Center — Eligibility and considerations for using product bundles](https://help.shopify.com/en/manual/products/bundles/eligibility-and-considerations). Tra cứu loại bộ, định danh, tồn và trả hàng theo thành phần. Đây là ví dụ triển khai chính thức để đặt câu hỏi nghiệp vụ; không thay thế chính sách cùng kho, AO10 hay phân bổ B1 đã giả định trong bài.
