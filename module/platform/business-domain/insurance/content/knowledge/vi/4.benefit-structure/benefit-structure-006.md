# Tỷ lệ đồng chi trả và phần chi phí khách hàng tự chịu

> “Bảo hiểm chi trả 80%” chỉ có ý nghĩa khi đã biết 80% của khoản nào, theo phiên bản nào và trước hay sau những bước giới hạn nào. Khi phân tích nghiệp vụ, cần giải thích được từng phần khách hàng tự chịu: ngoài phạm vi, khấu trừ, đồng chi trả, vượt giới hạn và phần chưa đủ căn cứ xét; không gộp chúng thành một số “không được trả”.

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Phân biệt tỷ lệ khách hàng đồng chi trả, tỷ lệ doanh nghiệp bảo hiểm thanh toán, khoản trả cố định, khấu trừ và giới hạn quyền lợi.
- Xác định cơ sở áp dụng tỷ lệ, đơn vị cộng dồn, thứ tự tính và quy tắc làm tròn của một quyền lợi cụ thể.
- Lập bảng đối chiếu từ chi phí yêu cầu đến phần được duyệt và phần khách hàng tự chịu, với lý do cho từng chênh lệch.
- Chọn đúng phiên bản hợp đồng tại ngày xảy ra sự kiện, không dùng ngày tiếp nhận hoặc bổ sung hồ sơ để tự thay tỷ lệ.
- Xử lý tính lại hồ sơ bổ sung, yêu cầu trùng và nhiều hồ sơ cùng dùng một hạn mức mà không trừ lặp hoặc cấp vượt.
- Tách số tiền được duyệt, số tiền đã trả, người nhận và dòng tiền tại cơ sở dịch vụ khỏi nghĩa vụ chia sẻ chi phí.

Bài học dành cho phân tích nghiệp vụ bảo hiểm, sử dụng quyền lợi hoàn trả chi phí điều trị để làm rõ cơ chế. Tất cả sản phẩm, điều khoản, người, ngày và số tiền trong các ca tính toán đều là **giả định học tập**; không phải biểu phí, cam kết bán hàng, tư vấn điều trị hay kết luận giải quyết một hợp đồng thật. Với sản phẩm cụ thể, phải đọc điều khoản, xác nhận phạm vi và thẩm quyền thay vì áp dụng công thức trong bài theo tên gọi.

## 1. Tỷ lệ đồng chi trả là một quy tắc có hướng và có cơ sở

### 1.1. Hai cách nói phần trăm có thể gây nhầm

Giả sử một quyền lợi quy định khách hàng chịu 20% trên cơ sở chi phí xác định sau khấu trừ. Khi đó, trước các giới hạn khác:

```text
Tỷ lệ khách hàng chịu: 20%
Tỷ lệ doanh nghiệp bảo hiểm chịu: 80%
Hai tỷ lệ bổ sung nhau trên cùng một cơ sở tính.
```

Nếu cơ sở là 10 triệu đồng, phần chia theo tỷ lệ là 2 triệu và 8 triệu. Nhưng điều đó không cho phép kết luận khách hàng chỉ trả 20% của toàn bộ hóa đơn. Hóa đơn có thể chứa khoản ngoài phạm vi; còn có khấu trừ, giới hạn quyền lợi hoặc số dư hạn mức không đủ.

Câu “đồng chi trả 80%” không đủ rõ để lập yêu cầu hệ thống. Cần xác nhận đó là 80% do ai chịu. Một tên trường như `coinsurance_rate=80` mà không có hướng và đơn vị là một lỗi đặc tả, không chỉ lỗi hiển thị.

HealthCare.gov giải thích coinsurance trong bối cảnh bảo hiểm sức khỏe Hoa Kỳ là phần trăm chi phí dịch vụ được bảo hiểm mà người tham gia trả, thường sau khấu trừ. Bài này dùng nguồn để minh họa cách định nghĩa hướng tỷ lệ; không coi trình tự đó là quy tắc cho mọi sản phẩm tại Việt Nam. [Nguồn: Coinsurance](https://www.healthcare.gov/glossary/co-insurance/).

### 1.2. Phân biệt các thành phần thường xuất hiện cùng nhau

| Thành phần | Câu hỏi nghiệp vụ | Không nên suy ra |
|---|---|---|
| Chi phí yêu cầu | Khách hàng hoặc cơ sở đề nghị thanh toán bao nhiêu? | Toàn bộ số yêu cầu đã được xác minh và thuộc phạm vi |
| Chi phí hợp lệ để tính | Khoản nào được chấp nhận làm cơ sở theo quyền lợi? | Số hợp lệ này chắc chắn được trả toàn bộ |
| Khấu trừ | Phần nào được trừ theo đơn vị sự kiện, lần khám, kỳ hoặc người? | Mỗi lần nộp chứng từ đều phát sinh khấu trừ mới |
| Đồng chi trả theo tỷ lệ | Ai chịu bao nhiêu phần trăm của cơ sở nào? | Áp phần trăm trực tiếp lên mọi khoản trong hóa đơn |
| Khoản trả cố định theo dịch vụ | Số tiền cố định nào người tham gia phải trả theo điều khoản? | Đây chính là tỷ lệ đồng chi trả hoặc khấu trừ |
| Giới hạn quyền lợi | Trần nào áp cho chi phí, số tiền bảo hiểm trả, số ngày hoặc số lần? | Giới hạn luôn áp ở cùng bước trong công thức |
| Hạn mức dùng chung | Nhiều quyền lợi hoặc hồ sơ đang dùng chung số dư nào? | Mỗi mã hồ sơ được cấp một hạn mức mới |
| Giới hạn chi phí tự chịu, nếu có | Khoản tự chịu nào được cộng, trong kỳ nào và đạt trần thì xử lý ra sao? | Mọi khoản khách hàng trả đều được tính vào trần này |

Từ ngữ trong tài liệu thương mại có thể khác nhau. Phân tích phải bám vào **ý nghĩa điều khoản**, không ép tất cả trường hợp về một bộ từ điển tiếng Anh. Thuật ngữ coinsurance còn có thể được dùng khác trong bảo hiểm tài sản; không mang nguyên cơ chế của một dòng sản phẩm sang dòng khác.

### 1.3. Người trả phí không mặc nhiên là người tự chịu chi phí

Trong ví dụ hợp đồng gia đình:

- **Minh là bên mua**, thực hiện nghĩa vụ liên quan đến giao kết và phí theo thỏa thuận.
- **Lan là người được bảo hiểm**, có chi phí điều trị đang được xét.
- **Thu là người thụ hưởng được chỉ định cho quyền lợi tử vong**, không tự động nhận mọi khoản hoàn trả khác.
- Với quyền lợi chi phí trong ca học tập, **Lan là người nhận tiền hoàn trả**; người khác nhận thay cần căn cứ được xác minh.

“Khách hàng tự chịu” là cách trình bày phần chi phí không do quyền lợi bảo hiểm thanh toán trong phạm vi bài toán. Thực tế ai đã ứng tiền, ai có nghĩa vụ trả cho cơ sở và ai nhận hoàn trả phải được xác định riêng. Một tổ chức thanh toán viện phí thay không tự làm thay đổi tỷ lệ trong hợp đồng.

## 2. Xác định cơ sở áp dụng trước khi bấm phần trăm

### 2.1. Một hóa đơn có nhiều lớp dữ liệu

Khi đọc hồ sơ, cần phân biệt:

1. Tổng số tiền đề nghị hoặc thể hiện trên chứng từ.
2. Khoản đã xác minh đúng người, đúng sự kiện và đúng dịch vụ.
3. Khoản thuộc phạm vi quyền lợi và đủ điều kiện để tính.
4. Cơ sở sau những bước điều chỉnh được hợp đồng quy định.
5. Phần chia theo tỷ lệ.
6. Kết quả sau giới hạn và hạn mức còn khả dụng.

Ví dụ, một hóa đơn 15 triệu có 12 triệu đủ điều kiện làm cơ sở. Nói “bảo hiểm trả 80%” mà lấy `15 × 80%` sẽ đưa 3 triệu chưa được chấp nhận vào phép tính. Cũng không được tự gọi mọi khoản chưa chấp nhận là loại trừ: có khoản chỉ đang chờ chứng cứ, có khoản sai người, có khoản cần đối chiếu lại bảng giá hoặc phạm vi.

| Trạng thái khoản chi | Có đưa vào cơ sở hiện tại? | Cách ghi nhận |
|---|---|---|
| Đã xác minh, thuộc phạm vi và đủ điều kiện | Theo công thức đã được chốt | Giữ nguồn chứng cứ và điều khoản |
| Chưa đủ chứng cứ về liên quan hoặc số tiền | Chưa đưa vào phần đã xác minh | Ghi đang chờ, tài liệu cần bổ sung và phần quyết định bị ảnh hưởng |
| Có căn cứ xác định ngoài phạm vi | Không đưa vào cơ sở của quyền lợi này | Nêu lý do và căn cứ riêng |
| Đã được tính từ chứng từ hoặc yêu cầu trước | Không cộng lại | Liên kết hồ sơ gốc, lịch sử sử dụng và dấu vết nhận lại |
| Thuộc quyền lợi khác | Không tự gộp | Xét đúng quyền lợi và quan hệ hạn mức của nó |

### 2.2. Tỷ lệ có thể phụ thuộc ngữ cảnh

Những chiều thường cần kiểm tra trong tài liệu sản phẩm gồm:

- Quyền lợi và kế hoạch bảo vệ đã tham gia.
- Người được bảo hiểm và thời gian tham gia của người đó.
- Loại dịch vụ, cơ sở cung cấp hoặc phạm vi mạng lưới nếu điều khoản có quy định.
- Địa bàn, nhóm tuổi, điều kiện thẩm định hoặc điều khoản riêng có liên quan.
- Trạng thái một giới hạn cộng dồn theo kỳ, nếu sản phẩm có cơ chế thay đổi tỷ lệ khi đạt ngưỡng.
- Phiên bản điều khoản và xác nhận sửa đổi đã có hiệu lực cho sự kiện.

Đây là danh sách câu hỏi để đọc tài liệu, không phải khẳng định rằng mọi sản phẩm đều dùng các chiều trên. Không tự tăng tỷ lệ khách hàng chịu chỉ vì một hồ sơ có rủi ro cao, thiếu giấy tờ hoặc đến từ kênh bán khác. Phải có quy tắc đã được xác nhận cho chính quyết định đó.

### 2.3. Bộ dữ liệu đặc tả tối thiểu

| Dữ liệu | Ví dụ cách ghi rõ trong sản phẩm giả định |
|---|---|
| Hướng tỷ lệ | `customer_share_rate = 20%` |
| Phạm vi | Quyền lợi MED của Lan, kế hoạch G1 |
| Cơ sở | Chi phí hợp lệ sau khấu trừ theo sự kiện |
| Đơn vị khấu trừ | 1 triệu cho một sự kiện; bổ sung cùng sự kiện không trừ lại |
| Giới hạn sự kiện | Trần số tiền doanh nghiệp bảo hiểm trả, sau bước chia tỷ lệ |
| Hạn mức năm | Tổng số tiền doanh nghiệp bảo hiểm trả cho MED và SURG cùng dùng |
| Hiệu lực | Sự kiện trong phạm vi phiên bản được chấp thuận |
| Làm tròn | Đơn vị tiền và bước làm tròn được quy định rõ |
| Chứng cứ và nguồn | Điều khoản, phiên bản hợp đồng, bản xác minh chi phí |
| Kết quả cần lưu | Cơ sở, khấu trừ, tỷ lệ, số tiền trước trần, giảm do trần, đã trả và phần bổ sung |

Chỉ lưu tỷ lệ mà bỏ cơ sở và bước áp dụng sẽ không đủ để giải thích hoặc tính lại một quyết định.

## 3. Tính tiền và đối chiếu phần khách hàng tự chịu

### 3.1. Công thức cho một cơ chế giả định cụ thể

Để học cách phân rã, giả sử hợp đồng đã quy định chính xác:

- Xác định chi phí hợp lệ của toàn sự kiện trước.
- Trừ khấu trừ theo sự kiện.
- Chia phần còn lại theo tỷ lệ khách hàng chịu.
- Áp giới hạn **số tiền doanh nghiệp bảo hiểm trả** cho sự kiện.
- Áp phần hạn mức dùng chung có thể dành cho sự kiện.
- Không có khoản trả cố định, phối hợp với bên bảo hiểm khác hoặc trần chi phí tự chịu trong công thức này.

Ký hiệu:

```text
C = tổng chi phí thực tế được đối chiếu trong phạm vi ca tính
E = phần chi phí hợp lệ, đã xác minh để tính
D = khấu trừ theo sự kiện
r = tỷ lệ khách hàng chịu, từ 0 đến 1
L = trần tiền bảo hiểm trả cho sự kiện
A = phần hạn mức năm có thể dành cho toàn bộ sự kiện

N = C - E                               # phần không nằm trong cơ sở của ca
d = min(D, E)                           # khấu trừ thực tế trong phần hợp lệ
B = E - d                               # cơ sở chia theo tỷ lệ
K = B × r                               # phần đồng chi trả theo tỷ lệ
I0 = B × (1 - r)                         # tiền bảo hiểm trước giới hạn
I1 = min(I0, L)                         # tiền sau trần sự kiện
P = min(I1, A)                          # tổng quyền lợi có thể duyệt
V = I0 - P                              # phần hụt thêm do trần/hạn mức
U = N + d + K + V                       # phần khách hàng tự chịu trong ca

Đối chiếu: C = P + U
```

Các thành phần `N`, `d`, `K`, `V` có lý do khác nhau. Trong ví dụ, `N` phải được giải thích bằng dữ kiện và căn cứ, không dùng như một cột gom mọi khoản chưa giải quyết. Nếu còn khoản đang chờ xác minh, cần thể hiện riêng phần chưa chốt; chưa được tuyên bố phép chia cuối cùng cho toàn bộ hóa đơn.

Công thức này là **mô hình của điều khoản giả định**, không phải công thức chuẩn bắt buộc. Nếu điều khoản áp giới hạn lên chi phí trước khi chia tỷ lệ, hoặc dùng khấu trừ theo năm thay vì sự kiện, phải mô hình hóa lại đúng cơ chế.

### 3.2. Trần trước hay sau tỷ lệ cho kết quả khác nhau

Giả sử chỉ xét cơ sở sau khấu trừ là 28 triệu, khách hàng chịu 20%, chưa vướng hạn mức năm:

| Cách định nghĩa “giới hạn 20 triệu” | Tiền bảo hiểm theo định nghĩa đó |
|---|---:|
| 20 triệu là trần số tiền bảo hiểm trả sau chia tỷ lệ | `min(28 × 80%, 20) = 20` |
| 20 triệu là trần cơ sở chi phí trước chia tỷ lệ | `min(28, 20) × 80% = 16` |

Không thể giải quyết chênh lệch bằng việc tùy chọn công thức thuận tiện. Cần đọc đối tượng của giới hạn, nguồn điều khoản và các ví dụ có hiệu lực. Một bảng quyền lợi ghi “tối đa 20 triệu” nhưng thiếu cách áp dụng là vấn đề cần làm rõ trước khi tự động tính.

### 3.3. Các biên cần đặc tả

- `E = 0`: không có cơ sở hợp lệ đã được xác nhận; không tạo khoản chia tỷ lệ từ hóa đơn gốc.
- `E ≤ D`: khấu trừ thực tế không vượt `E`; kết quả tiền bảo hiểm không âm.
- `r = 0%`: khách hàng không chịu phần chia theo tỷ lệ, nhưng có thể vẫn chịu khấu trừ, ngoài phạm vi và phần vượt giới hạn.
- `r = 100%`: trong cơ chế đang xét, tiền bảo hiểm trước giới hạn bằng 0; cần kiểm tra đây có thực sự là quy tắc được chấp thuận không.
- `A = 0`: nghĩa vụ theo công thức trước hạn mức có thể dương, nhưng chưa có phần hạn mức được cấp để chi thêm. Cần phân biệt hết hạn mức cuối cùng với đang có khoản giữ chỗ chờ kết quả.
- Dữ liệu nhập `20` vào trường yêu cầu số từ 0 đến 1: lỗi đơn vị, không được tự hiểu thành 20% ở một màn hình và 2.000% ở màn hình khác.
- Có số lẻ: lưu độ chính xác tính toán cần thiết, làm tròn tại bước đã được chốt và bảo toàn tổng các phần, không làm tròn tùy từng giao diện.

## 4. Phần tự chịu không đồng nghĩa với một trần chi tiêu phổ quát

### 4.1. Hai loại “trần” đi ngược hướng

**Trần quyền lợi** hạn chế số mà bên bảo hiểm trả. Khi trần này hết, khách hàng có thể phải chịu thêm theo cơ chế hợp đồng.

**Trần chi phí tự chịu**, nếu sản phẩm có, giới hạn một số khoản mà người tham gia phải chịu trong phạm vi được định nghĩa. Muốn dùng nó phải biết chính xác các khoản được cộng, kỳ cộng, người hay gia đình, dịch vụ và cơ sở nào được xét, cùng cách xử lý sau khi đạt ngưỡng.

HealthCare.gov mô tả trần tự chịu trong các chương trình Hoa Kỳ với phạm vi nhất định; phí bảo hiểm, dịch vụ không được bảo hiểm và một số khoản khác không nằm trong phép cộng đó. Không mang ngưỡng tiền hoặc phạm vi của nguồn này áp sang hợp đồng học tập hay sản phẩm Việt Nam. [Nguồn: Out-of-pocket maximum/limit](https://www.healthcare.gov/glossary/out-of-pocket-maximum-limit/).

Bởi vậy, nếu tài liệu sản phẩm đang xét không quy định trần tự chịu, người phân tích không được tự thêm một trần chỉ vì đã thấy cơ chế đó trong sản phẩm khác.

### 4.2. Phí, đồng chi trả và tiền tại quầy là những lớp khác nhau

Phí bảo hiểm trả để duy trì thỏa thuận không phải khoản đồng chi trả của một hóa đơn. Tiền đặt cọc hoặc tiền tạm ứng cho cơ sở cũng chưa nhất thiết là phần chi phí cuối cùng khách hàng phải chịu.

| Tình huống | Điều vẫn phải giữ riêng |
|---|---|
| Khách hàng trả toàn bộ trước rồi nhận hoàn trả | Phần bảo hiểm duyệt, phần đã hoàn trả và phần khách hàng cuối cùng tự chịu |
| Cơ sở được bảo lãnh thanh toán | Số bảo lãnh, khoản doanh nghiệp trả trực tiếp, phần khách hàng trả và đối soát cuối |
| Có khoản giữ chỗ hạn mức | Phân bổ tạm để tránh cấp vượt, không tự đồng nhất với tiền đã chi |
| Lệnh thanh toán bị lỗi và thử lại | Giữ nguyên nghĩa vụ theo quyết định; không chia lại phần trăm thành khoản quyền lợi mới |
| Một tổ chức ứng viện phí cho Lan | Kiểm tra căn cứ người nhận và quan hệ ứng tiền, không tự đổi người được bảo hiểm |

NAIC khuyến nghị người đọc phân biệt phí, khấu trừ, chi phí tự trả và giới hạn số tiền chương trình thanh toán khi tìm hiểu một quyền lợi sức khỏe. Đây là nguồn hỗ trợ cách đặt câu hỏi, không phải điều khoản của ca giả định trong bài. [Nguồn: Health Insurance](https://content.naic.org/consumer/health-insurance.htm).

## 5. Luồng xét và dữ liệu kiểm soát

```mermaid
flowchart TD
    A["Nhận yêu cầu và liên kết sự kiện"] --> B["Xác định người và quyền lợi áp dụng"]
    B --> C["Chọn phiên bản tại ngày sự kiện"]
    C --> D["Xác minh chi phí và chứng từ đã dùng"]
    D --> E{"Đủ căn cứ tính phần đang xét?"}
    E -->|"Chưa"| F["Yêu cầu bổ sung, giữ rõ phần chưa chốt"]
    F --> D
    E -->|"Có"| G["Tính khấu trừ và cơ sở chia tỷ lệ"]
    G --> H["Chia tỷ lệ rồi áp giới hạn đúng thứ tự"]
    H --> I["Kiểm tra và cấp hạn mức dùng chung"]
    I --> J["Đối chiếu phần tự chịu theo lý do"]
    J --> K["Phê duyệt và xác minh người nhận"]
    K --> L["Thanh toán, đối soát và lưu lịch sử"]
```

### 5.1. Phiên bản quyết định tỷ lệ, không phải màn hình hiện tại

Một thay đổi từ khách hàng chịu 20% xuống 10% có thể áp cho các sự kiện sau ngày hiệu lực đã xác nhận. Không tự lấy 10% để tính lại mọi sự kiện cũ chỉ vì hồ sơ được gửi muộn hoặc được bổ sung sau thay đổi.

Cần lưu tối thiểu mốc sự kiện, phiên bản hợp đồng, quyền lợi, tỷ lệ và điều khoản nguồn tại lần quyết định. Dữ liệu hiện tại của danh mục chỉ giúp tra cứu; không được làm mất lịch sử đã cam kết.

### 5.2. Hồ sơ bổ sung cần tính lũy kế, không chia tiền mới một cách máy móc

Nếu điều khoản gom chi phí theo cùng sự kiện, quy trình tính lại cần xác định:

1. Tổng chi phí hợp lệ sau khi kiểm chứng phần bổ sung.
2. Khấu trừ của sự kiện đã áp thế nào, còn gì phải điều chỉnh.
3. Tổng quyền lợi của sự kiện sau chia tỷ lệ và các giới hạn.
4. Khoản đã duyệt, đã thanh toán và đang được giữ cho **chính sự kiện**.
5. Phần có thể chi thêm, điều chỉnh hoặc cần xử lý theo thẩm quyền.

Không lấy số dư năm đã trừ khoản chi cũ của hồ sơ làm trần tổng mới rồi trừ khoản chi cũ thêm lần nữa. Cũng không được tạo khấu trừ mới cho mỗi lần bổ sung nếu đơn vị khấu trừ vẫn là một sự kiện.

Nếu chi phí được xác minh giảm và dẫn đến tổng quyền lợi mới thấp hơn số đã trả, không phát sinh “lệnh trả âm” tự động. Cần quy trình điều chỉnh, xác minh, phê duyệt và xử lý thu hồi nếu có căn cứ; không tự bù trừ với hồ sơ khác.

### 5.3. Hạn mức dùng chung phải có sổ cùng khóa

Khóa hạn mức trong ca học tập là: hợp đồng + Lan + kỳ bảo hiểm + nhóm quyền lợi dùng chung. Hồ sơ MED và SURG có thể khác mã nhưng vẫn cạnh tranh cùng một số dư.

Khi tính phần có thể dành cho toàn bộ sự kiện A, tách:

- Khoản đã sử dụng và còn ràng buộc từ các sự kiện khác.
- Khoản giữ chỗ hợp lệ từ các sự kiện khác.
- Khoản đã trả hoặc đã phân bổ cho chính A.

Kiểm tra và ghi nhận cấp hạn mức cần nhất quán để hai hồ sơ không cùng sử dụng hết một số dư. Thứ tự ưu tiên, điều kiện giữ chỗ và giải phóng phải được chốt theo sản phẩm, không do thứ tự nhân viên mở màn hình quyết định.

## 6. Ví dụ hoàn chỉnh: 20% không phải toàn bộ phần Lan tự chịu

### 6.1. Điều khoản và chủ thể giả định

Đơn vị tiền trong toàn bộ ca này là **triệu đồng**. Các nhánh ghi “độc lập” không cộng vào nhau.

| Dữ kiện | Quy tắc đã xác nhận của sản phẩm giả định CP-01 |
|---|---|
| Bên mua | Minh |
| Người được bảo hiểm | Lan |
| Người nhận quyền lợi chi phí | Lan; người khác cần căn cứ nhận thay đã xác minh |
| Người thụ hưởng quyền lợi tử vong | Thu; không tự nhận khoản hoàn trả MED |
| Năm bảo hiểm | Từ 01/01/2027 đến hết 31/12/2027 |
| Phiên bản V1 | Khách hàng chịu 20% trên chi phí hợp lệ sau khấu trừ |
| Phiên bản V2 | Khách hàng chịu 10% cho sự kiện từ 01/07/2027; không hồi tố |
| Khấu trừ | 1 cho cùng một sự kiện, không thêm khi bổ sung |
| Giới hạn sự kiện | 30 là trần **tiền bảo hiểm trả**, sau chia tỷ lệ |
| Hạn mức năm dùng chung | 50 cho MED và SURG của Lan; trừ số tiền bảo hiểm đã chi/đang phân bổ theo quy tắc ca |
| Phạm vi khác | Không có đồng chi trả cố định, trần tự chịu hoặc bên bảo hiểm thứ hai |

### 6.2. Lần xét đầu của HS-A

Sự kiện xảy ra ngày **20/06/2027**. Hồ sơ tiếp nhận ngày **15/07/2027**. Các điều kiện phạm vi và chứng cứ để quyết định phần này đã đủ:

- Tổng chi phí đối chiếu: **26**.
- Chi phí đã xác minh hợp lệ: **22**.
- Khoản **4** đã có căn cứ ngoài phạm vi MED trong ca giả định.
- Các sự kiện khác đã được chi **20** từ cùng hạn mức năm.
- Một sự kiện khác HS-B đang được giữ chỗ hợp lệ **5**; chưa có khoản giữ nào khác.

Ngày tiếp nhận sau 01/07 không làm đổi tỷ lệ của sự kiện 20/06. V1 áp dụng: Lan chịu 20%, không phải 10%.

```text
Cơ sở chi phí hợp lệ: E = 22
Khấu trừ thực tế: d = 1
Cơ sở chia tỷ lệ: B = 22 - 1 = 21
Phần Lan đồng chi trả: K = 21 × 20% = 4,2
Tiền bảo hiểm trước giới hạn: I0 = 21 × 80% = 16,8
Sau trần sự kiện: I1 = min(16,8; 30) = 16,8
Phần hạn mức năm có thể dành cho toàn bộ A: A = 50 - 20 - 5 = 25
Quyền lợi được duyệt lần đầu: P = min(16,8; 25) = 16,8
```

| Thành phần | Số tiền | Lý do |
|---|---:|---|
| Bảo hiểm trả | 16,8 | Sau tính tỷ lệ, chưa chạm trần |
| Lan chịu ngoài phạm vi | 4 | Không đưa vào chi phí hợp lệ của MED |
| Lan chịu khấu trừ | 1 | Theo một sự kiện |
| Lan đồng chi trả theo tỷ lệ | 4,2 | 20% của 21, không phải 20% của 26 |
| Lan chịu thêm do giới hạn | 0 | Chưa vướng trần sự kiện hoặc hạn mức năm |
| **Tổng phần Lan tự chịu** | **9,2** | **4 + 1 + 4,2** |

Đối chiếu: **16,8 + 9,2 = 26**. Không gọi cả 9,2 là “20% đồng chi trả”. Sau thanh toán, sổ năm gồm 20 đã chi cho các sự kiện khác, 16,8 đã chi cho A và 5 giữ cho B; còn 8,2 chưa phân bổ.

### 6.3. Bổ sung thật, chưa có biến động hồ sơ khác

Ngày 10/08, chứng từ mới được xác minh thuộc cùng sự kiện A, không trùng chi phí cũ. Tổng chi phí đối chiếu thành **36**, trong đó chi phí hợp lệ cộng dồn thành **32**; ngoài phạm vi vẫn là 4. Giữ nguyên 20 đã chi khác và 5 giữ chỗ B.

```text
Chi phí hợp lệ lũy kế của A = 32
Khấu trừ theo một sự kiện = 1
Cơ sở chia tỷ lệ = 31
Phần Lan đồng chi trả = 31 × 20% = 6,2
Tiền bảo hiểm trước giới hạn = 31 × 80% = 24,8
Sau trần sự kiện 30 = 24,8
Phần hạn mức có thể dành cho toàn bộ A = 50 - 20 - 5 = 25
Tổng quyền lợi A sau bổ sung = min(24,8; 25) = 24,8
Đã trả cho A = 16,8
Khoản được trả thêm = 24,8 - 16,8 = 8
```

Phần Lan tự chịu sau toàn bộ đợt là **4 + 1 + 6,2 = 11,2**. Đối chiếu: **24,8 + 11,2 = 36**. Sổ năm sau chi thêm: **20 + 24,8 + 5 = 49,8**, còn **0,2** khả dụng.

Hai lỗi cần tránh:

- Lấy 10 chi phí mới trừ 1 khấu trừ mới rồi nhân 80%, dẫn tới sai quyền lợi bổ sung.
- Lấy số dư 8,2 sau lần trả đầu làm trần **tổng** quyền lợi A, rồi trừ tiếp 16,8. Cách đó tính lại khoản đã trả cho A thành một khoản tiêu hao hai lần.

### 6.4. Nhánh độc lập: B được tăng giữ chỗ trước khi xét bổ sung A

Quay lại thời điểm ngay sau lần trả đầu cho A, chưa thực hiện mục 6.3. Theo thứ tự phân bổ đã được phê duyệt trong nhánh này, HS-B được tăng giữ chỗ từ **5 lên 9**. Không có biến động khác.

Chi phí sau bổ sung A vẫn là 36, hợp lệ 32. Tiền bảo hiểm trước hạn mức vẫn 24,8, nhưng phần có thể dành cho toàn bộ A chỉ còn:

```text
A = 50 - 20 - 9 = 21
Tổng quyền lợi A có thể duyệt = min(24,8; 30; 21) = 21
Đã chi A = 16,8
Được chi thêm A = 21 - 16,8 = 4,2
Phần hụt so với tiền bảo hiểm trước giới hạn = 24,8 - 21 = 3,8
```

| Phần Lan tự chịu trong nhánh này | Số tiền |
|---|---:|
| Ngoài phạm vi | 4 |
| Khấu trừ | 1 |
| Đồng chi trả theo tỷ lệ | 6,2 |
| Phần chưa được cấp do hạn mức đang bị sử dụng/phân bổ | 3,8 |
| **Tổng tại quyết định hiện tại** | **15** |

Đối chiếu: **21 + 15 = 36**; sổ hạn mức **20 + 21 + 9 = 50**. Không đổi tỷ lệ thành một “tỷ lệ thực tế” để giải thích khoản 15. Cần lưu riêng 3,8 bị ảnh hưởng bởi hạn mức và trạng thái giữ chỗ B.

Nếu sau đó giữ chỗ của B được giải phóng, có thể cần xét lại phần A đang bị giới hạn theo quy tắc sản phẩm. Không tự coi giữ chỗ chưa thanh toán là bằng chứng rằng khoản 3,8 đã bị từ chối cuối cùng, cũng không tự trả phần đó khi chưa được duyệt lại.

### 6.5. Nhánh độc lập: chứng từ chỉ được gửi lại

Nếu đợt ngày 10/08 là cùng hóa đơn đã dùng để xác minh 22, không có chi phí mới, cơ sở vẫn 22 và tổng quyền lợi A vẫn 16,8 theo dữ kiện ban đầu. Không tạo thêm 8 hoặc 4,2 chỉ vì có mã tiếp nhận mới.

Cần đối chiếu người, hợp đồng, sự kiện, số chứng từ và lịch sử đã tính. Mã băm tập tin chỉ hỗ trợ: một hóa đơn có thể được chụp thành tập tin khác, nên khác mã băm không chứng minh chi phí mới.

### 6.6. Từ quyết định đến người nhận và tiền thực chi

Sau khi được duyệt 8 bổ sung ở nhánh 6.3, nếu lệnh chuyển tiền thất bại rồi được gửi lại, tổng quyền lợi A vẫn là 24,8, không thành 32,8. Lần thử lại phải được đối chiếu với cùng nghĩa vụ thanh toán, tránh ghi đã sử dụng hạn mức thêm một lần.

Lan được nhận khoản hoàn trả trong giả định. Việc Minh nộp hồ sơ hoặc Thu được chỉ định cho quyền lợi tử vong không thay thế bước xác minh người nhận MED. Nếu chuyển khoản chưa thành công, phải thể hiện khoản phải trả còn lại, không báo “Lan đã nhận đủ 24,8”.

### 6.7. Những quyết định thiết kế rút ra

1. Lưu tỷ lệ kèm hướng, cơ sở và hiệu lực, thay vì một con số phần trăm không có nghĩa.
2. Tính lại toàn sự kiện để xử lý bổ sung nhưng chỉ tạo khoản phải trả tăng thêm sau đối chiếu phần đã giải quyết.
3. Cấp hạn mức dùng chung có kiểm soát, không tính rời từng hồ sơ bằng số dư cùng được đọc tại một thời điểm.
4. Trình bày ngoài phạm vi, khấu trừ, đồng chi trả và ảnh hưởng giới hạn thành các lý do riêng.
5. Bảo toàn các trạng thái đã duyệt, đã phân bổ, đã trả và còn phải trả; phân biệt nghĩa vụ và số lần thử chuyển tiền.

### 6.8. Bộ tiêu chí nghiệm thu đầu-cuối cho CP-01

Bảng sau là sản phẩm bàn giao để nhóm nghiệp vụ và nhóm triển khai kiểm thử cùng một cách hiểu. Dùng toàn bộ dữ kiện ở mục 6.1–6.2; các hàng nói về bổ sung thật, tăng giữ chỗ và chứng từ gửi lại là **các nhánh độc lập** như đã nêu, không thực hiện nối tiếp cả ba trên cùng sổ. Số tiền tính bằng triệu đồng; việc phê duyệt và thanh toán vẫn theo đúng thẩm quyền.

| Mã | Given — Cho trước | When — Khi | Then — Kết quả và bằng chứng đạt |
|---|---|---|---|
| CP-01-01 | Sự kiện 20/06/2027; V2 chỉ áp dụng từ 01/07 và không hồi tố | Nhận hồ sơ ngày 15/07 hoặc chứng từ bổ sung ngày 10/08 | Chọn V1 với phần khách hàng chịu 20%; lưu ngày sự kiện, phiên bản và căn cứ, không tự dùng 10% theo ngày xử lý |
| CP-01-02 | Lần đầu: tổng chi phí 26, hợp lệ 22, ngoài phạm vi 4; khấu trừ 1; chi khác 20, giữ chỗ B là 5 | Tính và phê duyệt lần đầu | Cơ sở 21; đồng chi trả 4,2; quyền lợi A là 16,8; phần Lan tự chịu 9,2. Có đối chiếu 16,8 + 9,2 = 26 và sổ năm 20 + 16,8 + 5 = 41,8 |
| CP-01-03 | Nhánh bổ sung thật: lần đầu A đã trả 16,8; tổng hợp lệ tăng lên 32; chi khác 20 và giữ chỗ B vẫn 5 | Xác minh chứng từ mới thuộc đúng sự kiện rồi tính lại | Chỉ áp khấu trừ một lần, cơ sở 31; tổng quyền lợi A là 24,8, khoản phải trả tăng thêm 8. Lưu phần Lan chịu 11,2, đối chiếu 24,8 + 11,2 = 36; sổ năm 49,8, khả dụng 0,2 |
| CP-01-04 | Nhánh độc lập: quay về sau lần chi đầu A; B đã được tăng giữ chỗ hợp lệ từ 5 lên 9 trước khi xét bổ sung A | Cấp phần hạn mức còn có thể dành cho A | Tổng A chỉ được duyệt 21, tăng thêm 4,2; phần bị ảnh hưởng bởi hạn mức là 3,8. Sổ 20 + 21 + 9 = 50; giữ rõ đây chưa phải kết luận từ chối cuối cùng cho 3,8 nếu trạng thái B còn có thể thay đổi |
| CP-01-05 | Nhánh gửi lại: chứng từ chỉ là bản đã dùng ở lần đầu, không có chi phí mới | Nhận qua kênh hoặc mã tiếp nhận khác | Liên kết về A, giữ tổng hợp lệ 22 và quyền lợi 16,8; không tạo khoản phải trả, khấu trừ hay tiêu hao hạn mức mới. Lưu kết quả kiểm tra chứng từ, không kết luận chỉ bằng mã băm tập tin |
| CP-01-06 | Lan đã được xác minh là người nhận hoàn trả MED; Minh là bên mua/người nộp, Thu chỉ được chỉ định cho quyền lợi tử vong | Duyệt và chuẩn bị khoản bổ sung MED | Giữ Lan là người nhận trừ khi có căn cứ nhận thay mới đã xác minh; không suy từ người nộp hoặc chỉ định của quyền lợi khác. Nếu chưa rõ căn cứ nhận thay thì treo bước thanh toán liên quan, không tự đổi người nhận |
| CP-01-07 | Nhánh 6.3 đã duyệt thêm 8, lệnh thanh toán lần đầu thất bại | Gửi lại lệnh cho cùng nghĩa vụ và đối soát kết quả | Chỉ hoàn thành một khoản bổ sung 8; tổng A tối đa 24,8 theo quyết định này, không thành 32,8. Không ghi tiêu hao thêm khi chuyển từ đã phân bổ sang đã chi; chỉ thông báo đã nhận tiền sau bằng chứng đối soát thành công |
| CP-01-08 | Nhánh thiếu chứng cứ: chưa xác minh được một phần chi phí bổ sung hoặc quan hệ của chứng từ với A | Tiếp nhận và kiểm tra tài liệu | Ghi rõ khoản đang chờ, tài liệu cần bổ sung và quyết định bị ảnh hưởng; chưa cộng phần đó vào cơ sở đã xác minh. Không gọi nó là ngoài phạm vi hoặc từ chối toàn hồ sơ chỉ vì dữ kiện chưa đủ |
| CP-01-09 | Nhánh 6.4 đang bị giới hạn bởi giữ chỗ B; sau đó B được giải phóng theo quyết định hợp lệ | Xét lại phần A còn bị giới hạn theo quy tắc sản phẩm | Đọc lại đúng sổ và nghĩa vụ hiện tại, trình phê duyệt phần thay đổi trước khi tạo khoản phải trả. Không tự trả ngay 3,8, không trừ lại 16,8 đã chi hai lần và không gộp biến động này vào nhánh 6.3 đã hoàn tất |

Bộ nghiệm thu phải lưu được đầu vào đã xác minh, phiên bản, bảng phân rã phần tự chịu, trạng thái phân bổ và bằng chứng thanh toán. Chỉ thấy một số tiền trên màn hình chưa đủ chứng minh đạt: phải kiểm tra cả tổng quyền lợi, khoản phải trả tăng thêm, người nhận và sổ hạn mức không bị ghi hai lần.

## 7. Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Ghi tỷ lệ 20% nhưng không nói ai chịu | Hai bộ phận tính ngược 20/80 | Đặt hướng rõ trong nguồn, dữ liệu và màn hình |
| Nhân tỷ lệ lên toàn hóa đơn | Chi trả cả phần ngoài phạm vi hoặc chưa xác minh | Xác minh cơ sở riêng, lưu lý do chênh lệch |
| Chỉ biết tên khấu trừ mà không biết đơn vị | Trừ lại khi bổ sung hoặc gom sai nhiều sự kiện | Gắn khấu trừ với người/kỳ/sự kiện đúng điều khoản |
| Áp trần trước tỷ lệ trong khi trần là tiền bảo hiểm trả | Giảm sai quyền lợi | Chỉ rõ đối tượng và bước áp của từng giới hạn |
| Tính phần khách hàng trả bằng tỷ lệ rồi dừng | Bỏ sót ngoài phạm vi và phần vượt hạn mức | Lập bảng phân rã và đối chiếu tổng tiền |
| Dùng tỷ lệ hiện tại cho sự kiện cũ | Áp nhầm quyền lợi sau sửa đổi | Chọn phiên bản theo sự kiện và điều kiện chuyển tiếp |
| Lấy số dư năm sau chi cũ làm trần tổng mới rồi trừ chi cũ tiếp | Tính hụt quyền lợi bổ sung | Tách tiêu hao khác và khoản đã xử lý của chính sự kiện |
| Hai hồ sơ cùng đọc số dư và tự duyệt | Cấp vượt hạn mức dùng chung | Kiểm tra/cấp/phân bổ nhất quán theo đúng khóa |
| Tính cả giữ chỗ và đã chi khi giữ chỗ chuyển thành thanh toán | Tiêu hao hạn mức hai lần | Chuyển trạng thái nghĩa vụ, không cộng bản ghi mới như hai khoản độc lập |
| Đồng nhất người nộp hồ sơ với người nhận tiền | Thanh toán sai chủ thể | Kiểm tra căn cứ nhận theo quyền lợi và giao dịch |
| Mặc định có trần tự chịu như một chương trình nước ngoài | Hứa thêm quyền lợi không được cam kết | Chỉ cấu hình khi điều khoản sản phẩm thực sự có |
| Báo đã trả khi chỉ mới phê duyệt hoặc gửi lệnh | Sai thông báo và đối soát | Duy trì riêng các mốc duyệt, lệnh và tiền thực nhận |

## 8. Bài thực hành

Bốn bài là **các ca độc lập**, không nhập tiền của bài này vào sổ bài khác. Mọi số tiền trong mục này tính bằng triệu đồng, trừ khi có ghi khác.

### Bài 1: Tách phần 20% khỏi toàn bộ phần tự chịu

Một quyền lợi giả định có tổng chi phí đối chiếu 15, trong đó 12 đã xác minh hợp lệ và 3 có căn cứ ngoài phạm vi. Khấu trừ 1/sự kiện, khách hàng chịu 20% sau khấu trừ. Không có giới hạn khác gây giảm quyền lợi, không có đồng chi trả cố định, không có khoản đã trả trước.

Tính cơ sở, phần đồng chi trả, tiền bảo hiểm và tổng phần khách hàng tự chịu. Lập phương trình đối chiếu 15 và giải thích vì sao tổng phần tự chịu không phải 20% × 15.

### Bài 2: Làm rõ hai cách viết giới hạn

Ca độc lập có tổng chi phí 31, hợp lệ 30, ngoài phạm vi 1. Khấu trừ 2/sự kiện; khách hàng chịu 20% sau khấu trừ; chưa vướng hạn mức năm. So sánh hai hợp đồng giả định:

- A: 20 là trần số tiền doanh nghiệp bảo hiểm trả sau chia tỷ lệ.
- B: 20 là trần cơ sở chi phí sau khấu trừ, trước chia tỷ lệ.

Tính số tiền bảo hiểm và tổng phần khách hàng chịu cho mỗi hợp đồng. Nêu thông tin cần hỏi nếu tài liệu chỉ ghi “giới hạn 20” mà không nói A hay B.

### Bài 3: Bổ sung khi hạn mức dùng chung không đủ

Quy tắc giả định: khấu trừ 1/sự kiện, khách hàng chịu 20% sau khấu trừ, giới hạn tiền bảo hiểm trả cho sự kiện 40, hạn mức năm dùng chung 50. Các sự kiện khác đã chi 30 và đang giữ chỗ 2. Không có biến động khác.

- A lần đầu có tổng chi phí 20, hợp lệ 18, ngoài phạm vi 2; đã được tính và trả đúng.
- Bổ sung thật cho cùng sự kiện làm tổng chi phí A thành 30, hợp lệ cộng dồn thành 28, ngoài phạm vi vẫn 2.

Tính số chi lần đầu, tổng quyền lợi A sau bổ sung, khoản chi thêm và các thành phần tự chịu cuối cùng. Kiểm tra cả phương trình hóa đơn và sổ năm. Không tạo khấu trừ lần hai.

### Bài 4: Viết bản ghi quyết định kiểm thử được

Ca độc lập: Lan là người được bảo hiểm và người nhận hoàn trả MED; Minh là bên mua/người nộp; Thu là người thụ hưởng chỉ của quyền lợi tử vong. V1 khách hàng chịu 20%, V2 chịu 10% cho sự kiện từ 01/07/2027, không hồi tố. Sự kiện ngày 20/06, nhận hồ sơ ngày 15/07. Đủ chứng cứ cho chi phí hợp lệ 11; khấu trừ 1/sự kiện; không vướng giới hạn khác. Tiền được duyệt đã thanh toán thành công.

Sau đó, cùng chứng từ được gửi lại qua kênh mới. Hãy ghi quyết định gồm phiên bản, người nhận, số tiền được trả và cách xử lý yêu cầu gửi lại. Viết ba tiêu chí Given–When–Then cho: chọn tỷ lệ, xác định người nhận và chống chi trả lặp. Không suy ra hóa đơn thực tế hoặc phần ngoài phạm vi khi đề không cung cấp.

<details>
<summary>Gợi ý đối chiếu bài thực hành</summary>

**Bài 1**

```text
Cơ sở sau khấu trừ = 12 - 1 = 11
Khách hàng đồng chi trả = 11 × 20% = 2,2
Bảo hiểm trả = 11 × 80% = 8,8
Khách hàng tự chịu = ngoài phạm vi 3 + khấu trừ 1 + đồng chi trả 2,2 = 6,2
Đối chiếu: 8,8 + 6,2 = 15
```

20% chỉ áp lên cơ sở 11. Ngoài phạm vi và khấu trừ có lý do riêng, không phải một phần của khoản 20%.

**Bài 2**

Cơ sở sau khấu trừ của cả hai ca là `30 - 2 = 28`.

| Cách định nghĩa | Bảo hiểm trả | Phần khách hàng chịu và đối chiếu |
|---|---:|---|
| A: trần tiền bảo hiểm sau tỷ lệ | `min(28 × 80%, 20) = 20` | `1 ngoài phạm vi + 2 khấu trừ + 5,6 đồng chi trả + 2,4 giảm do trần = 11`; tổng `20 + 11 = 31` |
| B: trần cơ sở trước tỷ lệ | `min(28, 20) × 80% = 16` | `1 ngoài phạm vi + 2 khấu trừ + 8 vượt cơ sở được tính + 4 đồng chi trả = 15`; tổng `16 + 15 = 31` |

Cần hỏi giới hạn đặt lên đối tượng nào, tại bước nào, theo đơn vị nào, có quan hệ thế nào với khấu trừ và các trần khác; yêu cầu căn cứ điều khoản và xác nhận cách hiểu. Không tự chọn A hoặc B bằng tên trường.

**Bài 3**

```text
Phần hạn mức có thể dành cho toàn bộ A = 50 - 30 - 2 = 18
Lần đầu:
  Cơ sở sau khấu trừ = 18 - 1 = 17
  Tiền bảo hiểm = min(17 × 80%, 40, 18) = 13,6

Sau bổ sung:
  Cơ sở sau khấu trừ = 28 - 1 = 27
  Tiền bảo hiểm trước giới hạn = 27 × 80% = 21,6
  Tổng quyền lợi A = min(21,6; 40; 18) = 18
  Khoản chi thêm = 18 - 13,6 = 4,4
```

Phần khách hàng cuối cùng chịu: ngoài phạm vi 2; khấu trừ 1; đồng chi trả `27 × 20% = 5,4`; giảm do hạn mức `21,6 - 18 = 3,6`. Tổng tự chịu **12**. Đối chiếu hóa đơn: **18 + 12 = 30**. Sổ năm: **30 đã chi khác + 2 giữ chỗ khác + 18 cho A = 50**. Khoản giữ chỗ không tự biến thành tiền đã chi; nếu được giải phóng, xử lý xét lại theo quy tắc sản phẩm.

**Bài 4**

V1 áp dụng vì sự kiện 20/06 và V2 không hồi tố. Cơ sở sau khấu trừ `11 - 1 = 10`; khách hàng đồng chi trả 2, bảo hiểm trả 8. Người nhận là Lan theo giả định MED; Minh nộp và Thu có chỉ định quyền lợi khác không đổi kết quả này. Không biết tổng hóa đơn nên không kết luận được toàn bộ số khách hàng cuối cùng tự chịu; chỉ nêu được khấu trừ và phần chia theo tỷ lệ trong cơ sở đã cho.

Ba tiêu chí tham khảo:

1. **Given** V2 không hồi tố và sự kiện 20/06; **When** hồ sơ nhận ngày 15/07; **Then** sử dụng V1, tỷ lệ khách hàng 20%, tiền bảo hiểm 8 với dữ kiện đã cho.
2. **Given** Lan là người nhận MED đã được xác minh; **When** Minh nộp hồ sơ có thông tin Thu; **Then** không tự đổi người nhận, phải giữ Lan trừ khi có căn cứ mới được xác minh theo quyền lợi.
3. **Given** cùng chứng từ của sự kiện đã được trả 8; **When** tiếp nhận lại qua kênh khác mà không có chi phí mới; **Then** liên kết hồ sơ gốc, không tăng cơ sở, quyền lợi, khoản phải trả hoặc tiêu hao hạn mức. Ghi dấu vết nhận lại.

</details>

## 9. Câu hỏi tự kiểm tra

1. Vì sao “bảo hiểm trả 80%” chưa đủ để xác định tổng số tiền khách hàng tự chịu?
2. Trần số tiền bảo hiểm trả khác trần cơ sở chi phí và trần chi phí tự chịu như thế nào?
3. Khi bổ sung chứng từ cùng sự kiện, cần xác định lại những đại lượng nào để không trừ lặp?
4. Một hồ sơ được duyệt và giữ chỗ nhưng chưa trả tiền ảnh hưởng đến hồ sơ khác ra sao? Có thể coi đó là khoản đã thanh toán không?
5. Khách hàng chịu 0% đồng chi trả có đồng nghĩa không phải chi thêm khoản nào không?
6. Đổi tỷ lệ trong danh mục hôm nay có tự làm thay đổi sự kiện cũ hoặc quyền nhận của người nộp không?

<details>
<summary>Gợi ý trả lời câu hỏi tự kiểm tra</summary>

1. Phải biết cơ sở nào được chia, khấu trừ và thứ tự giới hạn, phạm vi đã xác minh, phiên bản và số dư. Ngoài phạm vi, khấu trừ, phần trăm và phần giảm do trần là các lý do riêng. Chưa đủ chứng cứ thì còn một phần kết quả chưa chốt.
2. Trần tiền bảo hiểm đặt giới hạn lên kết quả doanh nghiệp trả; trần cơ sở giới hạn chi phí được đưa vào một bước tính; trần tự chịu, nếu có, giới hạn những khoản khách hàng chịu trong phạm vi được quy định. Chúng không thay thế nhau và có thể cho số tiền khác dù cùng con số 20.
3. Tổng chi phí hợp lệ lũy kế, đơn vị khấu trừ, phiên bản, cơ sở tỷ lệ, trần sự kiện, phần hạn mức dành cho toàn sự kiện, khoản đã duyệt/đã trả/đang phân bổ cho chính nó. Tính quyền lợi tổng rồi xác định phần tăng thêm sau đối chiếu, không trừ khấu trừ hoặc chi cũ hai lần.
4. Giữ chỗ hợp lệ có thể làm giảm phần khả dụng theo quy tắc phân bổ chung để không duyệt vượt. Nhưng đó không phải tiền thực chi; phải chuyển trạng thái hoặc giải phóng có kiểm soát, và xét lại ảnh hưởng khi dữ liệu thay đổi. Không trừ cả giữ chỗ lẫn khoản chi thay thế nó như hai nghĩa vụ độc lập.
5. Không. Có thể còn khấu trừ, chi phí ngoài phạm vi, vượt giới hạn hoặc phần không thuộc cơ sở. Chỉ phần chia theo tỷ lệ bằng 0 trong phạm vi đã định nghĩa.
6. Không. Cần xét hiệu lực và điều kiện chuyển tiếp của thay đổi đối với ngày sự kiện; quyền nhận tiền được xác định riêng theo quyền lợi, chủ thể và căn cứ của giao dịch. Một thay đổi danh mục không tự đổi cả lịch sử cam kết lẫn người nhận.

</details>

## 10. Checklist rà soát đặc tả đồng chi trả

- [ ] Tên tỷ lệ nói rõ phần do khách hàng hay doanh nghiệp bảo hiểm chịu.
- [ ] Giá trị và đơn vị tỷ lệ thống nhất, kiểm được các biên 0%, 100% và dữ liệu sai.
- [ ] Chi phí yêu cầu, hợp lệ, ngoài phạm vi, đang chờ và đã tính trước được phân biệt.
- [ ] Cơ sở chia phần trăm và thứ tự tính có căn cứ điều khoản.
- [ ] Khấu trừ có đơn vị và lịch sử áp dụng đúng, không phát sinh lại chỉ vì bổ sung.
- [ ] Mỗi trần chỉ rõ đối tượng, kỳ và bước áp dụng.
- [ ] Có quy tắc làm tròn và đối chiếu bảo toàn tổng tiền.
- [ ] Phiên bản quyền lợi được chọn theo sự kiện và điều kiện hiệu lực, không theo màn hình hiện tại.
- [ ] Bên mua, người được bảo hiểm, người thụ hưởng và người nhận được xác định riêng.
- [ ] Tính lại bổ sung tách tiêu hao khác khỏi phần đã xử lý của chính sự kiện.
- [ ] Chứng từ trùng hoặc yêu cầu gửi lại không làm tăng chi phí và khoản phải trả.
- [ ] Hạn mức chung có khóa, sổ phân bổ, thứ tự và cơ chế kiểm tra/cấp nhất quán.
- [ ] Giữ chỗ, duyệt, đã trả và thử thanh toán lại không bị cộng trùng.
- [ ] Mọi phần khách hàng tự chịu được giải thích bằng lý do; không gọi chung là đồng chi trả.
- [ ] Không tự thêm trần tự chịu hoặc cơ chế của một thị trường/sản phẩm khác.
- [ ] Kết quả chưa đủ căn cứ và nhánh cần xét lại được thể hiện riêng, không bị trình bày như quyết định cuối.

## 11. Ghi nhớ

Tỷ lệ đồng chi trả là một bước trong quyết định, không phải toàn bộ phép tính. Mô hình đáng tin cậy nối được người, sự kiện, phiên bản, chi phí hợp lệ, cơ sở phần trăm, từng giới hạn, khoản đã xử lý và người nhận.

Giá trị của bản phân tích nằm ở khả năng giải thích: vì sao khách hàng chịu từng khoản, vì sao bổ sung chỉ được trả thêm một phần và vì sao hồ sơ khác đang ảnh hưởng đến số dư. Một kết quả số đúng ở ca đơn giản chưa đủ nếu hệ thống tính sai ngay khi đổi phiên bản, gửi lại hồ sơ hoặc có hai yêu cầu cùng dùng hạn mức.

## Tài liệu tham khảo

Các trang sau đã được mở đối chiếu ngày 17/12/2026. Nguồn hỗ trợ khái niệm và câu hỏi đọc hợp đồng; không cung cấp điều khoản hoặc số tiền của các ca tự đặt trong bài.

1. [HealthCare.gov — Coinsurance](https://www.healthcare.gov/glossary/co-insurance/): cách định nghĩa hướng phần trăm và minh họa quan hệ với cơ sở chi phí, khấu trừ trong bối cảnh Hoa Kỳ.
2. [HealthCare.gov — Out-of-pocket maximum/limit](https://www.healthcare.gov/glossary/out-of-pocket-maximum-limit/): phân biệt trần tự chịu với phạm vi các khoản được cộng; không áp ngưỡng hay cơ chế thị trường này sang sản phẩm khác.
3. [NAIC — Health Insurance](https://content.naic.org/consumer/health-insurance.htm): các câu hỏi cần tách về phí, khấu trừ, tự trả và giới hạn quyền lợi khi đọc chương trình sức khỏe.
