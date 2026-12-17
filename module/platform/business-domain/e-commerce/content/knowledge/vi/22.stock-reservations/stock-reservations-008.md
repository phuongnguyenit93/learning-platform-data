# Xử lý giữ được một phần khi giỏ có nhiều sản phẩm

> **Trọng tâm bài học:** Chuyển kết quả giữ được một phần thành phương án mua có tập hàng, quyền nguồn và tổng tiền rõ ràng để khách quyết định. **Nguyên tắc cốt lõi:** Chỉ chấp nhận đúng phương án khách đã đồng ý khi quyền còn hợp lệ; không dùng phần giữ được để âm thầm cắt giỏ, trừ mã hoặc thu tiền theo điều kiện cũ.

## Mục tiêu học tập

- Phân biệt kết quả giữ nguồn, phương án mua, xác nhận của khách và cam kết đơn hàng theo từng phần số lượng.
- Thiết kế phương án một phần đáp ứng đơn vị bán, nhóm phụ thuộc và hiệu lực quyền nguồn.
- Tính lại giá, điều kiện ưu đãi và phí trước xác nhận; đối chiếu tiền hoàn theo bản đã chấp nhận.
- Đặc tả kết quả cho hết hạn, đổi phương án, phản hồi chưa rõ và các yêu cầu gửi lại.
- Viết tiêu chí nghiệm thu riêng cho số đơn, lượng giữ, lượt mã và giao dịch tiền khi nhiều người tranh hàng cuối.

## 1. Bài toán: giữ được vài món chưa có nghĩa đã nhận được đơn

Một khách xác nhận giỏ gồm hai áo, một bình và hai cuốn sổ. Nguồn hàng có thể giữ đủ áo, không còn bình và chỉ giữ được một cuốn sổ. Nếu hệ thống chỉ trả về “có hàng” hoặc “hết hàng”, khách không biết món nào còn, đội vận hành không biết phần đã giữ cần được bảo vệ đến đâu, còn đội thanh toán không biết số tiền nào được phép thu.

Bài toán không dừng ở việc báo thiếu một sản phẩm. Cần quyết định đồng thời:

- Phần đã giữ là quyền tạm để khách lựa chọn hay đã trở thành nghĩa vụ của một đơn được chấp nhận?
- Khách muốn mua đủ cả giỏ, chấp nhận mua một phần, thay món hay chờ nguồn bổ sung?
- Được phép giữ một phần số lượng trong cùng dòng hay chỉ bỏ nguyên dòng?
- Khi bỏ phần thiếu, giá, điều kiện khuyến mãi, quà tặng và phí giao còn đúng không?
- Nếu khách chưa quyết định mà quyền giữ hết hiệu lực, ai được nhận phần hàng đó?
- Gửi lại yêu cầu do mất mạng có được tạo thêm quyền giữ, thêm lượt dùng mã hoặc thêm lần thu không?

Trong bài này, **giữ được một phần** là kết quả cấp quyền nguồn hàng cho một tập nhu cầu của giỏ tại một thời điểm. Kết quả đó **không tự tạo sự đồng ý mua ít hơn**, không tự đổi điều kiện tài chính và không chứng minh thanh toán đã thành công.

Các số tiền và chính sách dưới đây là dữ kiện mô phỏng để phân tích nghiệp vụ, không phải quy tắc mặc định của mọi nhà bán. Cần chốt chính sách với bên kinh doanh trước khi viết tiêu chí nghiệm thu.

## 2. Tách năm đối tượng thường bị gọi chung là “giỏ giữ một phần”

### 2.1. Giỏ yêu cầu, kết quả giữ, đề xuất mua, xác nhận và đơn

| Đối tượng | Trả lời câu hỏi nào? | Điều không được suy ra |
| :--- | :--- | :--- |
| Phiên bản giỏ khách yêu cầu | Khách đang muốn mua mã hàng, biến thể, số lượng và dịch vụ nào? | Không chứng minh nguồn đã dành hàng |
| Kết quả giữ nguồn | Những phần nhu cầu nào có quyền giữ còn hiệu lực? | Không chứng minh khách đồng ý bỏ phần thiếu |
| Phương án mua một phần | Nếu khách chọn tập hàng này, giá và điều kiện sẽ là gì? | Không phải đơn đã được chấp nhận |
| Xác nhận của khách | Khách chấp nhận chính xác phương án, tổng tiền và điều kiện nào? | Không bảo đảm quyền giữ chưa thay đổi tại lúc xử lý |
| Đơn được chấp nhận | Nhà bán đã chốt cam kết nào trên phạm vi nào? | Không đồng nghĩa mọi khoản thu, giao và hoàn đã xong |

Khách có thể sửa giỏ trong một tab khác sau khi phương án một phần đã được hiển thị. Vì vậy, phương án phải gắn với **phiên bản giỏ nguồn** và **phiên bản phương án**, không chỉ gắn tài khoản hoặc mã giỏ dùng lâu dài.

Khi khách xác nhận phương án v2 dựa trên giỏ v7, cần biết hệ thống đang xác nhận v2/v7 hay âm thầm lấy giỏ v8 mới nhất. Lấy v8 mà vẫn dùng số tiền của v2 là một lỗi hợp đồng, kể cả khi các con số tình cờ bằng nhau.

### 2.2. Giữ một phần khác giao một phần

Giữ một phần xảy ra trước hoặc trong quá trình chốt phạm vi hàng có thể cam kết. Giao một phần xảy ra khi đã có nghĩa vụ giao nhưng việc thực hiện được chia thành nhiều lần.

Ví dụ:

- Khách yêu cầu ba món nhưng chỉ đồng ý mua hai món còn hàng: phạm vi đơn được chấp nhận có hai món. Món bị loại không phải “còn phải giao”.
- Nhà bán chấp nhận đủ ba món và hứa giao món thứ ba vào đợt sau: đơn có nghĩa vụ cho cả ba; đây là mô hình hàng chờ hoặc nguồn tương lai có điều kiện.
- Nhà bán chấp nhận đủ ba món có nguồn nhưng chia hai kiện: không có thiếu hàng ở phạm vi cam kết chỉ vì kiện đầu chưa chứa đủ ba món.

Không chuyển từ tình huống thứ nhất sang thứ hai bằng cách để dòng thiếu ở trạng thái “đang xử lý”. Trạng thái đó sẽ khiến khách và kho hiểu nhầm rằng nhà bán vẫn còn nghĩa vụ giao món đã bị loại.

### 2.3. Một dòng có thể có nhiều phần nhu cầu

Dòng áo A số lượng 3 có thể giữ được 2 tại kho Bắc và thiếu 1. Cần trả kết quả ở mức đủ nhỏ để biểu diễn điều đó:

```text
Dòng L1: áo A, số lượng yêu cầu 3
  Phần D1: 2 chiếc, có quyền nguồn tại kho Bắc
  Phần D2: 1 chiếc, chưa có quyền nguồn
```

`D1` và `D2` là phần số lượng phục vụ phân tích, không bắt buộc mỗi chiếc phải có số sê-ri riêng. Với hàng đồng nhất, có thể quản lý bằng số lượng và quan hệ chứng từ miễn không dùng lại cùng quyền cho hai nghĩa vụ.

Các biến thể khác màu, kích cỡ hoặc tình trạng không được bù cho nhau bằng cách cộng tổng ở mã sản phẩm cha. Ba áo cỡ M không giải quyết được nhu cầu một áo cỡ L nếu khách chưa chọn đổi.

## 3. Chốt chính sách giỏ trước khi thiết kế luồng giữ

### 3.1. Những chính sách độc lập cần quyết định

| Trục chính sách | Lựa chọn minh họa | Câu hỏi cần chốt |
| :--- | :--- | :--- |
| Phạm vi thành công | Đủ cả giỏ hoặc cho phép mua một phần | Có được trình phương án một phần không? |
| Đơn vị lựa chọn | Theo nguyên dòng hoặc theo phần số lượng | Dòng yêu cầu 3 có được mua 2 không? |
| Giữ trong khi hỏi khách | Giữ phần đã có đến hạn hoặc giải phóng ngay | Khách có bao lâu để lựa chọn? |
| Chốt phương án | Chờ khách xác nhận hoặc áp dụng chỉ dẫn trước còn hiệu lực | Bằng chứng đồng ý nằm ở đâu? |
| Phần thiếu | Loại khỏi lần mua, tìm nguồn khác, thay món, nhận chờ | Mỗi nhánh cần cam kết mới nào? |
| Nguồn hàng | Một kho, nhiều kho, cho chia dòng hay không | Tổng tồn có tạo được phương án giao hợp lệ không? |
| Ưu đãi | Tính lại trước xác nhận hoặc có chính sách bảo lưu được công bố | Quyền ưu đãi có còn khi giỏ thay đổi không? |
| Thanh toán | Chỉ khởi tạo sau chấp nhận hoặc có quyền thu trước | Tiền đã thu nhưng không chấp nhận đơn được xử lý thế nào? |

Không nên dùng một cờ duy nhất `allow_partial=true` thay toàn bộ hợp đồng. Cờ này không cho biết phần nào được bỏ, có cho mua ít hơn trong dòng không, khách có được xem lại giá không hoặc hàng được giữ đến đâu.

### 3.2. Chính sách nền của ví dụ chính

Bài chọn mô hình sau để phân tích một cách nhất quán:

1. Giỏ mong muốn đủ hàng, nhưng nếu thiếu thì được **đề xuất** mua một phần.
2. Khách phải xác nhận lại tập hàng, số lượng và tổng tiền mới; không có đồng ý trước cho tự bỏ món.
3. Có thể giảm số lượng trong dòng nếu không vi phạm đơn vị bán hoặc quan hệ phụ thuộc.
4. Phần đã giữ được bảo vệ tạm trong thời hạn ghi trên phương án. Thời gian hiển thị là thông tin cho khách; quyền cuối phải đối chiếu tại nguồn có thẩm quyền.
5. Phần thiếu không vào đơn, không bị thu tiền và không tạo nghĩa vụ giao, trừ khi khách đi qua một luồng nhận chờ riêng đã được công bố.
6. Trước khi chấp nhận phương án, tính lại giá, ưu đãi và phí theo tập hàng chọn. Sau chấp nhận, giữ bản chụp cam kết; tách kho hoặc trả hàng không tự chạy lại giá bán hiện tại.
7. Một lần xác nhận mua có một danh tính nghiệp vụ. Truyền lại cùng nội dung chỉ khôi phục kết quả hoặc tiến độ đã có.

Nếu doanh nghiệp chọn “không đủ cả giỏ thì không mua”, kết quả một phần chỉ là trạng thái trung gian cần giải phóng, không phải lời mời thu tiền cho phần đã giữ.

## 4. Mô hình số lượng: thiếu ở đâu và phần nào đang được bảo vệ?

### 4.1. Không trộn bốn đại lượng số lượng

Với một dòng của **cùng phiên bản giỏ**, cần phân biệt:

- `Q_yeu_cau`: số lượng khách đã yêu cầu.
- `Q_giu_hieu_luc`: số lượng có quyền giữ hợp lệ tại thời điểm đối chiếu.
- `Q_chon`: số lượng trong phương án khách đang cân nhắc.
- `Q_chap_nhan`: số lượng đã trở thành cam kết của đơn, nếu việc chấp nhận đã hoàn thành.

Ở giai đoạn đánh giá nguồn cho mô hình chỉ bán hàng có sẵn, có thể kiểm tra:

```text
0 <= Q_giu_hieu_luc <= Q_yeu_cau
Q_thieu = Q_yeu_cau - Q_giu_hieu_luc
```

Đó là phương trình cho một lần đánh giá, không phải sự thật cố định của cả hành trình. Quyền có thể hết hạn, bị thay nguồn theo quy trình hoặc chuyển sang loại quyền của đơn. Không giữ nguyên con số từ màn hình cũ rồi gọi nó là “đang giữ”.

Khi chấp nhận phương án trong mô hình chỉ nhận hàng đã có quyền:

```text
0 <= Q_chon <= Q_yeu_cau
Q_chon phải có đủ quyền nguồn hợp lệ ở điểm chốt
Q_chap_nhan = Q_chon của đúng phương án được chấp nhận
```

Với đơn vị bán theo hộp 6, `Q_chon = 5` có thể không hợp lệ dù có 5 chiếc. Với bộ gồm hai cấu phần bắt buộc, quyền riêng từng mã có thể có nhưng chưa tạo được một bộ bán được.

### 4.2. Tách giữ cấp nhu cầu và phân bổ xuống nguồn

Một quyền nhu cầu giữ 2 áo có thể được phân xuống hai kho, mỗi kho 1. Nếu hai dòng phân bổ là chi tiết của cùng quyền, không cộng thành giữ 4 áo.

| Cấp ghi nhận | Lượng | Ý nghĩa |
| :--- | ---: | :--- |
| Quyền H-A của phần nhu cầu D-A | 2 | Tổng quyền của lần mua với dòng áo |
| Phân bổ H-A/K1 | 1 | Một phần quyền được bảo vệ bởi kho K1 |
| Phân bổ H-A/K2 | 1 | Phần còn lại do kho K2 bảo vệ |

Tổng phân bổ con bằng 2 và không vượt quyền cha. Quy tắc tồn phải nói rõ cha chỉ tổng hợp hay trực tiếp làm giảm khả dụng. Không trừ cùng một nghĩa vụ ở cả hai cấp.

### 4.3. Hàng được giữ nhưng không nằm trong phương án cuối

Nếu đã giữ 3 áo nhưng khách chọn mua 2, phần thừa 1 phải có quyết định giải phóng. Tuy nhiên, “đã yêu cầu giải phóng” và “nguồn xác nhận đã giải phóng” không phải một mốc.

Trong thời gian kết quả chưa rõ:

- Không hiển thị phần thừa là hàng của đơn mới.
- Không giả định nó đã tự do để bán cho người khác.
- Không gửi một yêu cầu giải phóng mới bằng danh tính khác chỉ vì phản hồi cũ bị mất.
- Có trạng thái vận hành để theo dõi phần quyền chưa kết thúc và tránh giữ vô thời hạn.

## 5. Đánh giá phần giữ phải xét cả quan hệ giữa các sản phẩm

### 5.1. Nhóm “đủ cùng nhau”

Một bộ máy và phụ kiện bắt buộc, cặp trái/phải, bộ quà nhiều cấu phần hoặc gói dịch vụ gắn sản phẩm có thể có điều kiện đi cùng. Cần khai báo nhóm phụ thuộc và quy tắc đạt, thay vì xử lý từng dòng hoàn toàn độc lập.

Ví dụ bộ K gồm 1 A và 1 B. Khách yêu cầu 3 bộ, nguồn giữ được A × 3 và B × 1. Khả năng tạo bộ đầy đủ chỉ là 1, không phải “giữ được 4 trong 6 sản phẩm nên nhận hai phần ba đơn”. Nếu khách chọn 1 bộ thì phương án chỉ dùng A × 1 và B × 1; A × 2 còn lại phải được xử lý đúng chính sách giữ tạm hoặc giải phóng.

Nếu A cũng bán lẻ, không tự chuyển A × 2 thành hàng bán lẻ. Đó là một đề xuất mua khác với đơn vị bán, giá và quyền ưu đãi có thể khác.

### 5.2. Điều kiện tài chính không phải điều kiện nguồn

Một giỏ có đủ hàng được giữ vẫn có thể không đủ lượt dùng mã. Ngược lại, có một lượt mã đang giữ không chứng minh đã giữ đủ hàng. Phương án cuối phải có đủ các bằng chứng cần thiết của **cùng lần mua và cùng phạm vi**.

Các tình huống cần phân tích riêng:

- Bỏ một dòng làm giỏ xuống dưới mức tối thiểu của mã giảm giá.
- Số lượng còn mua giảm khiến mất giá bậc thang.
- Quà tặng còn hàng nhưng điều kiện nhận quà đã mất.
- Hàng chính còn nhưng quà hết; nhà bán có cho nhận không quà với sự đồng ý mới không?
- Một combo dùng chung cấu phần với sản phẩm lẻ; hai yêu cầu giữ không được chiếm hai lần cùng chiếc cuối.
- Tách thêm kho làm tăng chi phí thực hiện, nhưng không mặc nhiên cho phép tăng phí khách đã chấp nhận.

### 5.3. Tập lựa chọn và thứ tự ưu tiên

Nếu khách cho phép mua một phần, cần định nghĩa cách tạo đề xuất: ưu tiên món khách đánh dấu bắt buộc, ưu tiên đủ số lượng một dòng, giảm số kiện hay ưu tiên thời gian giao? Các mục tiêu có thể xung đột.

Không để thứ tự phản hồi từ các kho tự trở thành chính sách ưu tiên. Kho nhanh nhất trả về chưa chắc tạo được tập hàng phù hợp nhu cầu hoặc phí tốt nhất. Khi có nhiều phương án hợp lệ, thông tin cho khách cần giải thích khác biệt có ý nghĩa, không trưng bày chi tiết kỹ thuật của nguồn.

## 6. Luồng quyết định từ kết quả giữ một phần đến chấp nhận hoặc dừng

### 6.1. Các cửa nghiệp vụ

```mermaid
flowchart TD
    A["Nhận danh tính xác nhận và phiên bản giỏ"] --> B{"Đã có tác động hoặc quyết định?"}
    B -- Có --> C["Trả kết quả gốc hoặc đối chiếu thao tác cũ"]
    B -- Chưa --> D["Kiểm tra quyền và lấy quyền nguồn"]
    D --> E{"Kết quả theo dòng và nhóm phụ thuộc"}
    E -- Đủ --> F["Đi tiếp luồng chấp nhận đầy đủ"]
    E -- Không có quyền --> G["Dừng và theo dõi nghĩa vụ kết thúc"]
    E -- Một phần --> H{"Chính sách cho đề xuất mua bớt?"}
    H -- Không --> G
    H -- Có --> I["Lập phương án mới với hàng và tổng tiền"]
    I --> J{"Lựa chọn của khách"}
    J -- Từ chối hoặc hết hạn --> G
    J -- Xác nhận đúng phương án --> K{"Quyền và điều kiện còn hợp lệ tại điểm chốt?"}
    K -- Có --> L["Chấp nhận đúng tập chọn và chuyển quyền không trùng"]
    K -- Không --> M["Báo phương án không còn hiệu lực"]
    M --> N["Đề xuất mới chỉ khi chính sách cho phép"]
```

Không phải mọi lần khách bấm xác nhận đều được chấp nhận. Giữa lúc đọc và lúc chốt có thể có hết hạn hoặc một quyết định có thẩm quyền làm thay đổi nguồn. Kết quả cần nói rõ đã nhận quyết định nào, thay vì báo chung “có lỗi, thử lại”.

### 6.2. Quyết định tại điểm chốt

| Điều kiện quan sát được | Kết quả nghiệp vụ | Tác động cần bảo vệ |
| :--- | :--- | :--- |
| Cùng danh tính, cùng dữ kiện và đã có quyết định | Trả quyết định gốc cùng tình hình hiện tại phù hợp | Không thêm giữ, đơn, lượt mã, tiền |
| Cùng danh tính nhưng nội dung phương án khác | Xung đột nội dung | Không sửa quyền và đơn gốc |
| Phương án đúng, quyền và giá còn đáp ứng hợp đồng | Chấp nhận đúng phương án | Chuyển hoặc liên kết quyền, không giữ chồng |
| Quyền hàng hết trước khi xác nhận có hiệu lực | Phương án không còn đủ điều kiện | Không tự phục hồi quyền cũ |
| Giá hoặc điều kiện bắt buộc thay đổi ngoài phạm vi đồng ý | Yêu cầu xác nhận phương án mới | Không thu theo tổng tiền chưa được chấp thuận |
| Nguồn chưa cho biết kết quả của thao tác trước | Đang đối chiếu | Không coi chưa rõ là thất bại chắc chắn |
| Khách từ chối mua một phần | Không chấp nhận phần hàng đó | Giải phóng đúng quyền tạm và xử lý tiền nếu có |

Nếu nguồn hỗ trợ hết hạn quyền, điểm phân xử phải có một quyết định nhất quán giữa chấp nhận và hết hạn. Không lấy giờ trên thiết bị khách làm bằng chứng thắng cuộc, cũng không để hai tác vụ cùng coi mình đã thắng với cùng số lượng.

### 6.3. Cửa kết thúc không bỏ quên nghĩa vụ phụ

Một lần mua bị dừng có thể còn quyền chờ giải phóng hoặc khoản tiền chờ hoàn. Có thể kết thúc quyết định tạo đơn trong khi tiếp tục theo dõi các nghĩa vụ đó. Không cần giữ giao diện khách ở trạng thái “đang đặt hàng” mãi; cũng không được xóa hồ sơ chỉ vì đơn chưa được tạo.

## 7. Ví dụ hoàn chỉnh: thiếu bình và một cuốn sổ

### 7.1. Dữ kiện giỏ v7

Khách có lần xác nhận mua PI-228, giỏ v7 gồm:

| Dòng | Hàng | Số lượng | Đơn giá | Tiền hàng |
| :--- | :--- | ---: | ---: | ---: |
| L1 | Áo A, đúng màu và cỡ đã chọn | 2 | 300.000 | 600.000 |
| L2 | Bình B | 1 | 200.000 | 200.000 |
| L3 | Sổ C | 2 | 100.000 | 200.000 |
| Tổng |  | 5 |  | 1.000.000 |

Chính sách giả định:

- Mã TEN giảm 10% tiền hàng khi tiền hàng đủ điều kiện từ 800.000 đồng, tối đa 100.000 đồng.
- Cả ba loại hàng đều đủ điều kiện; không có giảm khác; giá trong ví dụ không tách thêm thuế.
- Phí giao thu khách là 30.000 đồng cho các phương án trong ca này.
- Chưa có tiền được thu khi bắt đầu lấy quyền nguồn.
- Chỉ chấp nhận hàng có quyền nguồn hợp lệ; phần thiếu không chuyển thành hàng chờ.
- Khách chưa đồng ý tự bỏ món hoặc tăng số tiền trên mỗi món so với phương án đã xem.

Báo giá trước kiểm tra quyền nguồn là:

```text
Tiền hàng:                       1.000.000
Giảm TEN:                        -100.000
Phí giao:                          30.000
Tổng dự kiến nếu mua đủ:           930.000 đồng
```

Dòng “dự kiến nếu mua đủ” không được hiển thị thành “đơn đã được nhận”.

### 7.2. Kết quả giữ tại nguồn

| Dòng | Yêu cầu | Giữ hiệu lực | Thiếu | Bằng chứng |
| :--- | ---: | ---: | ---: | :--- |
| L1 | 2 | 2 | 0 | H-A, đúng nhu cầu PI-228/v7/L1 |
| L2 | 1 | 0 | 1 | Kết quả không cấp quyền, không có H-B |
| L3 | 2 | 1 | 1 | H-C, một cuốn thuộc PI-228/v7/L3 |

H-A và H-C là quyền tạm đến hạn đã công bố. Không tạo quyền giữ giả cho phần thiếu để làm đủ bảng. Hệ thống biết đang giữ ba đơn vị của năm đơn vị yêu cầu, nhưng không thể dùng tỷ lệ 3/5 để tính 60% tổng tiền giỏ.

### 7.3. Phương án P1 cho phần có hàng

Phương án P1 chỉ gồm L1 × 2 và L3 × 1:

```text
Áo A:                       2 x 300.000 = 600.000
Sổ C:                       1 x 100.000 = 100.000
Tiền hàng:                                700.000
Giảm TEN:                                       0
Phí giao:                                  30.000
Tổng phải trả của P1:                      730.000 đồng
```

TEN không còn đủ điều kiện vì 700.000 nhỏ hơn 800.000. Khách mua bớt hàng trị giá 300.000 đồng trước giảm, nhưng tổng giảm từ 930.000 xuống 730.000, tức chỉ giảm 200.000 đồng. Lý do là quyền giảm 100.000 của giỏ đầy đủ không còn.

Thông điệp cho khách cần trình bày đủ:

- Đang có thể mua hai áo và một sổ; bình và một sổ không nằm trong phương án.
- Tổng mới là 730.000 đồng, có 30.000 phí giao.
- Mã TEN không áp dụng cho phương án này vì chưa đủ mức 800.000 tiền hàng.
- Phần hàng hiện được giữ đến mốc nào và sau mốc đó phải kiểm tra lại.
- Có thể đồng ý P1, không mua hoặc quay lại sửa giỏ. Quay lại sửa giỏ không đồng nghĩa được giữ nguyên mọi quyền của P1 vô thời hạn.

Một nút “Tiếp tục” đứng cạnh 730.000 mà không hiển thị tập hàng mới không đủ để chứng minh khách đã đồng ý bỏ bình và một sổ.

### 7.4. Chấp nhận P1 và dựng hồ sơ đơn

Khách xác nhận P1 đúng phiên bản, quyền H-A/H-C vẫn hợp lệ, và cửa chấp nhận thành công. Nhà bán tạo O-228 với:

| Phạm vi | Hồ sơ được chấp nhận |
| :--- | :--- |
| Nguồn nhu cầu | PI-228, giỏ v7, phương án P1 và bằng chứng khách xác nhận P1 |
| Dòng mua | Áo A × 2; sổ C × 1 |
| Phần bị loại | Bình B × 1 và sổ C × 1, không có nghĩa vụ giao trong O-228 |
| Quyền hàng | H-A × 2 và H-C × 1 được chuyển/liên kết sang cam kết O-228 theo mô hình đã chọn |
| Tiền | Hàng 700.000, giảm 0, phí 30.000, tổng 730.000 |
| Ưu đãi | Không có lượt TEN được tiêu dùng cho O-228 |
| Thanh toán | Khởi tạo cho đúng nghĩa vụ 730.000; chỉ đánh dấu đã thu khi có bằng chứng thành công |

Nếu trước đó có giữ một lượt TEN theo giỏ đầy đủ thì phải kết thúc quyền giữ đó theo chính sách, không để mã bị trừ dù đơn không dùng mã. Trong ca chính không giả định đã giữ mã để tránh phát sinh một tác động chưa có dữ kiện.

Gửi lại xác nhận P1 sau mất phản hồi trả O-228 hoặc tiến độ của chính quyết định đó; không tạo O-229 và không giữ thêm ba đơn vị hàng.

### 7.5. Sau chấp nhận: tách giao và trả một phần

Giả sử O-228 thu thành công 730.000, giao áo ở lần S1 và sổ ở lần S2. Hai lần giao không nhân đôi phí 30.000 đã chốt. Khách trả một áo đủ điều kiện; chính sách ca cho hoàn tiền thực trả của áo, không hoàn phí giao, không phát sinh điều chỉnh khác.

```text
Đã thu:                              730.000
Hoàn một áo:                         300.000
Thu ròng sau hoàn thành công:         430.000
Hàng khách giữ: áo 300.000 + sổ 100.000 = 400.000
Phí không hoàn:                       30.000
Đối chiếu:                   400.000 + 30.000 = 430.000
```

Không lấy báo giá 930.000 ban đầu làm tổng đơn đã thu. Không chia 100.000 giảm của giỏ v7 cho áo trả, vì O-228 chưa từng chấp nhận quyền giảm đó. Hàng trả nhập bán lại được hay không là quyết định kho riêng, không tự khôi phục quyền giữ tạm H-A đã dùng khi chấp nhận và xuất hàng.

### 7.6. Bản bàn giao và lý do thiết kế

Đầu ra hoàn chỉnh của ca chính phải nối được từ giỏ yêu cầu đến O-228 và lần hoàn, thay vì chỉ ghi một nhãn “giữ một phần”:

| Phạm vi nghiệm thu | Bằng chứng và kết quả cuối cần dựng lại |
| :--- | :--- |
| Nhu cầu ban đầu | PI-228/v7 yêu cầu L1 × 2, L2 × 1, L3 × 2; báo giá mua đủ là 930.000 |
| Quyền nguồn và phần thiếu | H-A bao phủ hai áo, H-C bao phủ một sổ; không có quyền cho bình và sổ còn thiếu; không cộng cha và con thành quyền mới |
| Lựa chọn được chấp nhận | P1 có hai áo và một sổ, tổng 730.000; lưu bằng chứng khách xác nhận đúng phiên bản và kết quả kiểm tra quyền tại điểm chốt |
| Đơn và ưu đãi | Chỉ một O-228 cho lần chấp nhận; hai phần bị loại không thành nghĩa vụ giao; giảm TEN bằng 0, không tiêu dùng lượt mã cho đơn |
| Thực hiện và hậu mãi | S1 giao áo, S2 giao sổ; phí toàn đơn vẫn 30.000; một áo được trả không làm sống lại H-A hoặc sửa lượng giao lịch sử |
| Tiền sau hoàn | Thu thành công 730.000, hoàn thành công 300.000, thu ròng 430.000; phát lại cùng bằng chứng không làm tăng các tổng |

Bốn lựa chọn thiết kế giữ cho hồ sơ giải thích được:

1. **Tách giỏ v7 khỏi P1:** khách ban đầu muốn năm đơn vị nhưng chỉ chấp nhận mua ba. Nếu sửa đè giỏ nguồn thành P1 thì mất lý do không có bình và không chứng minh được khách đã đồng ý bỏ món.
2. **Tính lại trước khi chấp nhận, giữ bản chụp sau chấp nhận:** TEN mất điều kiện ở mức 700.000 nên giá áo chốt là 300.000 một chiếc. Cách này giải thích cả tổng 730.000 lẫn hoàn 300.000, không chia một khoản giảm 100.000 chưa từng được áp cho đơn.
3. **Chuyển quyền theo đúng phần chọn:** H-A/H-C bảo vệ ba đơn vị, không phải hai lần ba đơn vị khi chuyển sang đơn. Phần không được chọn và quyền ưu đãi không dùng phải có kết quả kết thúc riêng để tránh giữ mồ côi.
4. **Tách quyết định mua khỏi thu và hoàn:** chấp nhận P1 chưa chứng minh đã thu, còn gửi lệnh hoàn chưa chứng minh đã trả tiền. Theo dõi đúng trạng thái và giao dịch gốc giúp ngăn trả tiền hoặc cấp hàng lần hai khi thông báo lặp.

**Nhánh ngoại lệ của chính điểm chốt:** nếu khách xác nhận P1 nhưng H-C đã hết hiệu lực và sổ được cấp hợp lệ cho người khác, không chấp nhận P1 thiếu sổ rồi vẫn báo thành công. Trả kết quả phương án không còn đủ điều kiện; nếu chính sách cho phép thì dựng P2 chỉ gồm áo, tổng 630.000, xin đồng ý mới và kiểm tra lại H-A. P2 là lựa chọn thay thế trước chấp nhận, không cộng vào ca O-228 đã chốt P1. Nếu có khoản thu đến muộn, xử lý theo mục 9.3 chứ không lấy lại sổ của người khác.

## 8. Các nhánh thay đổi lựa chọn phải giữ được nghĩa gốc

Các nhánh 8.1–8.3 dưới đây thay thế quyết định chấp nhận ở mục 7.4, xảy ra khi khách còn đang lựa chọn. Chúng không cộng dồn vào ca O-228 đã chốt P1. Nếu đơn đã được chấp nhận, thay đổi phải đi qua luồng sửa hoặc hủy đơn riêng, không quay lại ghi đè phương án trước đơn.

### 8.1. Khách chỉ muốn áo

Khách từ P1 chọn bỏ luôn sổ. Đây là phương án P2, không phải gửi lại P1. P2 có áo A × 2, tiền hàng 600.000, không giảm TEN, phí 30.000, tổng 630.000 theo chính sách ca.

H-C không được dùng cho O-228 nếu O-228 được tạo từ P2. Cần xử lý giải phóng H-C và lưu bằng chứng chấp nhận P2. Nếu sau đó nhận phản hồi cũ của P1, không được ghi đè đơn P2 thành áo cộng sổ.

### 8.2. Khách muốn đợi đủ cả giỏ

Trong mô hình nền, P1 không nhận chờ. Nếu nhà bán muốn cung cấp lựa chọn đợi bình và sổ, cần một phương án khác nêu nguồn dự kiến, thời gian, quyền hủy, cách giữ phần sẵn và điều kiện tiền/ưu đãi. Đừng đổi nhãn phần thiếu thành “giữ chỗ” khi chưa có quyền nguồn.

Nếu phần sẵn được giải phóng trong lúc khách quyết định đợi, phải nói rõ lần quay lại sẽ đánh giá lại. Không hứa “vẫn còn áo của anh/chị” chỉ vì trước đó H-A từng tồn tại.

### 8.3. Thay bình bằng sản phẩm khác

Đổi bình B sang B2 làm thay mã hàng, giá hoặc thuộc tính. Cần đánh giá quyền nguồn B2 và tính lại phương án. Không dùng sự đồng ý mua B làm đồng ý mua B2 chỉ vì cùng nhóm hàng hoặc giá thấp hơn.

Nếu ưu đãi đã dựa trên tập hàng mới, kết quả đủ hàng của P1 không thay thế kiểm tra cho phương án đổi món. Tránh giải phóng toàn bộ quyền cũ quá sớm trước khi biết quyền mới, nhưng cũng không âm thầm nhân đôi giữ hàng vô hạn. Cần giới hạn, thời hạn và quy tắc chuyển quyền rõ ràng.

### 8.4. Đã hết hạn nhưng khách đang mở trang

Trang có thể còn hiển thị P1 sau khi H-A/H-C hết hiệu lực. Khi khách xác nhận:

- Đọc lại quyết định hiệu lực của quyền, không chỉ kiểm tra nút có được bấm hay không.
- Nếu không còn quyền, trả kết quả P1 đã hết điều kiện.
- Muốn thử lấy hàng lại phải là hành động được chính sách cho phép, có kết quả mới và được phân biệt với việc phát lại quyết định cũ.
- Nếu cấu phần giá hoặc tập hàng thay đổi, xin xác nhận phương án mới thay vì dùng đồng ý đã hết hiệu lực.

Hết hạn một bản phản hồi hoặc một khóa lưu ngắn hạn không tự tạo ý định mua mới. Lịch sử cần đủ để nhận ra một yêu cầu cũ đang quay lại.

## 9. Cạnh tranh, gửi lại và tiền đến muộn

### 9.1. Hai khách cùng cần phần hàng cuối

P1 giữ một sổ C cho khách X. Khách Y cũng đang thấy còn một sổ ở màn hình danh mục. Quyết định cấp quyền phải bảo đảm tổng quyền có hiệu lực trên cùng nguồn không vượt phần có thể cấp. Không dùng số tồn trên hai ảnh chụp để cấp cả hai.

Nếu X không mua bình nên đang xem phương án một phần, điều đó không tự làm H-C của X mất hiệu lực. Quyền chỉ đổi theo điều kiện hết hạn, giải phóng hoặc chuyển quyền đã định nghĩa. Ngược lại, X không được giữ H-C mãi chỉ vì chưa bấm từ chối.

### 9.2. Một lần mua qua nhiều lần truyền

Cần nhận diện ít nhất:

| Dữ liệu | Vai trò |
| :--- | :--- |
| Danh tính lần xác nhận mua | Nối các lần truyền của cùng một ý định |
| Phiên bản giỏ và phương án | Chỉ ra nội dung khách đã chấp nhận |
| Dấu nhận diện tác động giữ | Ngăn cùng phần nhu cầu được giữ lần nữa |
| Danh tính quyết định chấp nhận | Ngăn tạo thêm đơn từ lần phát lại |
| Danh tính nghĩa vụ tiền và giao dịch | Phân biệt một lần thu được báo lặp với hai khoản thu thật |
| Quyền xem kết quả | Không để biết khóa là xem được đơn người khác |

Cùng khóa nhưng P1 khác P2 phải có kết quả xung đột hoặc đi qua luồng sửa hợp lệ. Không xử lý như gửi lại giống hệt. Khác khóa nhưng vẫn là cùng ý định đang phục hồi cũng không nên tự động trở thành lần mua thứ hai mà không có bằng chứng khách chủ động mua thêm.

Danh tính PI-228 của hành trình mua khác danh tính thao tác xác nhận một phương án. Trước chấp nhận cuối, hành trình có thể có P1 rồi P2; xác nhận P2 cần thao tác và bằng chứng gắn P2, không tái dùng khóa xác nhận P1 với nội dung khác. Dù có nhiều phương án hoặc nhiều thao tác phục hồi, cùng hành trình vẫn chỉ có một quyết định chấp nhận cuối có hiệu lực; không để hai tab đồng thời chốt hai đơn từ P1 và P2.

### 9.3. Tiền được ghi nhận sau khi phương án đã dừng

Một mô hình khác có thể khởi tạo thanh toán trước khi chấp nhận đơn. Khi đó cần phân biệt quyền thu chưa thực hiện, giao dịch đang xử lý và khoản thu thành công.

Nếu đã xác minh thu thành công 730.000 nhưng P1 hết quyền nguồn trước chấp nhận và nguồn đã cấp hợp lệ cho người khác:

1. Ghi nhận tiền thật đã thu và liên kết đúng PI-228/P1.
2. Không phục hồi H-A/H-C bằng cách giành lại quyền của người khác.
3. Theo chính sách, tìm phương án mới cần khách đồng ý hoặc lập nghĩa vụ hoàn phần tiền phải hoàn.
4. Nếu chọn không nhận đơn và hoàn toàn bộ, nghĩa vụ là 730.000 trong ca này; lệnh đang chờ không phải tiền đã hoàn thành công.
5. Thông báo thu lặp không tăng số đã thu; thông báo hoàn lặp không làm tổng hoàn vượt 730.000.

Nếu chỉ mới có ủy quyền chưa thu, thao tác cần thiết có thể là hủy quyền thu, không phải tạo hoàn một khoản chưa thu. Trường “đã khởi tạo thanh toán” không đủ để chọn nhánh.

### 9.4. Quyền được một nguồn xác nhận, nguồn khác chưa trả kết quả

Giỏ nhiều sản phẩm có thể đang giữ được A, chưa biết kết quả B và bị từ chối C. Chưa biết B không đồng nghĩa không giữ B. Nếu đề xuất bỏ B ngay rồi tạo một lần giữ mới, có thể làm B bị giữ hai lần hoặc bị giữ mồ côi.

Cần phân biệt kết quả đã xác định và kết quả đang đối chiếu. Chính sách có thể cho khách chọn bỏ phần chưa rõ, nhưng nghĩa vụ kết thúc tác động cũ vẫn phải được theo dõi. Không dùng giao diện sạch để che một quyền nguồn chưa biết còn hiệu lực hay không.

## 10. Dữ liệu bàn giao và trải nghiệm cần thể hiện

### 10.1. Hợp đồng kết quả một phần

Một kết quả đủ để đội sản phẩm và kiểm thử làm việc cần có:

- Danh tính lần mua, chủ thể, kênh và phiên bản giỏ đã đánh giá.
- Danh sách dòng với biến thể, đơn vị bán, lượng yêu cầu, lượng có quyền, lượng thiếu và lý do phù hợp để hiển thị.
- Tham chiếu quyền, nguồn và phạm vi phần số lượng; phân biệt tổng hợp cha với phân bổ con.
- Trạng thái kết quả từng nguồn: thành công, từ chối, chưa rõ hoặc đang kết thúc.
- Phiên bản phương án, dòng được chọn, các phụ thuộc phải đi cùng.
- Tiền hàng, giảm, quà, phí, tổng, tiền tệ và điều kiện chưa thỏa.
- Mốc hiệu lực và hành động được phép; không dùng đồng hồ khách làm quyền quyết định.
- Bằng chứng khách đồng ý hoặc từ chối, quyết định cuối và liên kết đơn nếu đã có.
- Các nghĩa vụ chưa đóng: giải phóng, kết thúc lượt mã, hủy quyền thu hoặc hoàn tiền.

Không cần đưa toàn bộ thông tin kho nội bộ cho khách. Khách cần biết món nào mua được và điều kiện, còn vận hành cần truy được vì sao và nguồn nào chịu trách nhiệm. Cùng một hồ sơ có thể có nhiều bản hiển thị với quyền xem khác nhau.

### 10.2. Minh họa đầu ra nghiệp vụ cho P1

```json
{
  "purchaseIntent": "PI-228",
  "cartVersion": 7,
  "proposal": "P1",
  "decision": "AWAITING_BUYER_CHOICE",
  "requested": {"L1": 2, "L2": 1, "L3": 2},
  "selected": {"L1": 2, "L3": 1},
  "uncovered": {"L2": 1, "L3": 1},
  "stockRights": [
    {"right": "H-A", "line": "L1", "quantity": 2, "state": "ACTIVE"},
    {"right": "H-C", "line": "L3", "quantity": 1, "state": "ACTIVE"}
  ],
  "money": {
    "currency": "VND",
    "merchandise": 700000,
    "discount": 0,
    "shipping": 30000,
    "payable": 730000
  },
  "benefitDecision": "TEN_BELOW_800000_THRESHOLD",
  "missingItemsBecomeBackorder": false,
  "buyerConfirmationRequired": true,
  "order": null
}
```

Đây là mẫu hợp đồng phân tích, không phải yêu cầu dùng đúng tên trường trên mọi nền tảng. Trong sản phẩm thật còn phải có thông tin hiệu lực quyền và phương án, quyền truy cập, phiên bản chính sách và liên kết bằng chứng. Không được dùng mẫu này để bỏ kiểm tra tại điểm chốt.

### 10.3. Thông báo đúng mức chắc chắn

Nên dùng “Có thể mua hai áo và một sổ với tổng 730.000; cần bạn xác nhận” khi đang chờ lựa chọn. Chỉ dùng “Đã nhận đơn O-228” sau quyết định chấp nhận.

Nếu khách từ chối phương án nhưng quyền giải phóng chưa được xác nhận, có thể báo đã ghi nhận không mua, đồng thời vận hành tiếp tục đối chiếu quyền. Không nhất thiết buộc khách chờ thao tác kỹ thuật, nhưng hệ thống không được báo đã hoàn tiền khi mới tạo nghĩa vụ.

Thông báo gửi thất bại không được làm đảo ngược quyền hàng hoặc quyết định chấp nhận. Trạng thái gửi tin là một vòng đời riêng.

## 11. Tiêu chí nghiệm thu theo các ranh giới quyết định

| Mã | Cho trước | Khi | Thì |
| :--- | :--- | :--- | :--- |
| AC-01 | Giỏ v7 có năm đơn vị, nguồn chỉ cấp H-A × 2 và H-C × 1 | Tổng hợp kết quả | Nêu đúng lượng giữ/thiếu từng dòng, không báo đã nhận đủ giỏ |
| AC-02 | Khách không có chỉ dẫn trước cho bỏ món | Có kết quả một phần | Không tạo đơn phần hàng còn lại trước xác nhận mới |
| AC-03 | Phần hàng chọn trị giá 700.000 | Đánh giá TEN từ 800.000 | Giảm bằng 0, tổng gồm phí là 730.000 và có lý do hiển thị |
| AC-04 | P1 đang hiệu lực và khách xác nhận đúng P1/v7 | Cửa chấp nhận thành công | Đơn chỉ gồm A × 2, C × 1; phần thiếu không thành nghĩa vụ giao |
| AC-05 | Xác nhận P1 đã tạo O-228 nhưng phản hồi mất | Nhận lại cùng yêu cầu | Trả kết quả gốc, không thêm đơn, giữ, lượt mã hoặc nghĩa vụ thu |
| AC-06 | P1 và P2 có cùng danh tính xác nhận nhưng tập hàng khác | Nhận P2 như bản gửi lại P1 | Trả xung đột, không sửa ngầm đơn hoặc quyền gốc |
| AC-07 | Quyền P1 hết trước điểm chốt | Khách xác nhận trang cũ | Không chấp nhận bằng quyền hết hạn và không hồi sinh quyền trái chính sách |
| AC-08 | Khách từ chối phương án | Dừng lần mua | Kết thúc đúng quyền tạm; phần đang đối chiếu được theo dõi, không mất dấu |
| AC-09 | Bộ bán gồm 1 A và 1 B, đang giữ A × 3 và B × 1 | Đề xuất mua bộ | Chỉ đề xuất tối đa một bộ hoàn chỉnh nếu không có nguồn khác hợp lệ |
| AC-10 | Quyền cha giữ 2 được phân bổ con 1 + 1 | Tính lượng giữ | Tổng quyền vẫn là 2, không trừ tồn 4 |
| AC-11 | Khách chọn bỏ sổ khỏi P1 | Chấp nhận P2 chỉ có áo | Không dùng H-C cho đơn áo; có kết quả kết thúc phần giữ thừa |
| AC-12 | Hai khách tranh sổ cuối | Cấp quyền cùng lúc | Tổng quyền hợp lệ không vượt nguồn, bên không thắng không được hứa hàng |
| AC-13 | Nguồn B chưa trả kết quả giữ | Xử lý giỏ một phần | Không đổi “chưa rõ” thành “không giữ” rồi tạo tác động trùng |
| AC-14 | O-228 đã thu 730.000 và tách hai lần giao | Tạo lần giao thứ hai | Không tự tăng phí 30.000 đã chốt |
| AC-15 | Một áo của O-228 đủ điều kiện trả | Hoàn thành công và nhận lại thông báo | Tổng hoàn vẫn 300.000, thu ròng 430.000; không áp giảm giả từ báo giá cũ |
| AC-16 | Tiền đến sau khi dừng, nguồn đã thuộc người khác | Đối chiếu tiền và hàng | Không cướp lại quyền; theo dõi nghĩa vụ tiền và chỉ báo hoàn thành khi có bằng chứng |

Nghiệm thu phải đọc riêng sổ quyền nguồn, quyền ưu đãi, quyết định đơn và giao dịch tiền. Chỉ đếm một mã đơn không phát hiện được trường hợp giữ thừa hoặc trừ mã hai lần.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Cách sửa cụ thể |
| :--- | :--- | :--- |
| Tự bỏ dòng thiếu rồi tạo đơn | Khách mua tập hàng chưa đồng ý | Trình phương án có phiên bản và xác nhận lại |
| Giữ được ba trong năm đơn vị nên thu 60% tổng | Sai giá vì đơn giá và ưu đãi khác nhau | Tính trên tập dòng, số lượng và điều kiện được chọn |
| Mỗi dòng thành công là coi cả giỏ có thể chốt độc lập | Bán bộ thiếu cấu phần hoặc quà không đủ điều kiện | Khai báo nhóm đi cùng và đánh giá toàn phương án |
| Giữ cả quyền cha lẫn con như hai nghĩa vụ | Khả dụng giảm gấp đôi | Chốt mô hình cha/con và phương trình bảo toàn |
| Mã đã áp ở giỏ ban đầu nên luôn giữ nguyên | Thu sai hoặc tiêu dùng lượt mã không dùng | Tính lại trước xác nhận, lưu bản chụp sau chấp nhận |
| Chỉ gửi tên món bị thiếu, không gửi lượng | Không diễn tả được dòng 3 chỉ có 2 | Báo yêu cầu, có quyền và thiếu theo phần số lượng |
| Hết hạn trên trang nhưng nguồn chưa xác nhận kết thúc là đã tự do | Cấp lại hàng đang thuộc một quyền khác | Phân biệt thời gian hiển thị và quyết định nguồn |
| Khách đổi phương án vẫn dùng lại cùng nội dung xác nhận cũ | Phản hồi cũ ghi đè lựa chọn mới | Gắn phiên bản và xử lý xung đột nội dung |
| Không có phản hồi giữ thì coi thất bại | Giữ mồ côi hoặc giữ trùng khi thử lại | Đối chiếu thao tác cũ theo danh tính nghiệp vụ |
| Tiền thu thành công thì ép nhận đơn dù thiếu nguồn | Bán vượt quyền hoặc giành hàng người khác | Tách tiền và hàng, xử lý phương án mới hoặc nghĩa vụ hoàn |
| Tách giao tự tăng phí đã chấp nhận | Phát sinh khoản khách chưa đồng ý | Giữ cam kết phí; thay đổi phải có căn cứ và đồng ý phù hợp |
| Hoàn một món làm sống lại giữ tạm cũ | Tồn và quyền bị ghi tăng giả | Ghi nhận hàng trả theo kiểm tra kho; quyền gốc giữ lịch sử |

## Bài thực hành

### Bài 1. Mua bớt nhưng mất điều kiện mã

Giỏ Q1 gồm L1 × 2, giá 250.000 mỗi chiếc; L2 × 1, giá 300.000; L3 × 2, giá 50.000 mỗi chiếc. Mã giảm 10% khi tiền hàng từ 700.000, tối đa 100.000; phí giao 20.000. Nguồn giữ được L1 × 1, L2 × 1 và L3 × 2. Khách chưa đồng ý bỏ món.

Yêu cầu: tính báo giá mua đủ và phương án phần có hàng; chỉ ra lượng thiếu, điều cần thông báo và những tác động chưa được thực hiện trước xác nhận. Giải thích vì sao không lấy tổng cũ trừ giá một chiếc L1 để ra tổng mới.

<details>
<summary>Tự đối chiếu bài 1</summary>

Tiền hàng đầy đủ bằng 500.000 + 300.000 + 100.000 = 900.000; giảm 90.000; tổng gồm phí 830.000. Phần giữ được trị giá 250.000 + 300.000 + 100.000 = 650.000, dưới 700.000 nên giảm 0; tổng 670.000.

Thiếu một chiếc L1. Tổng giảm từ 830.000 xuống 670.000, tức 160.000, không phải 250.000 vì mất 90.000 giảm giá. Cần thông báo tập hàng, số lượng và lý do mất mã, tổng 670.000, hiệu lực giữ và lựa chọn của khách. Chưa được coi có đơn cho phần còn lại hoặc thu 670.000 chỉ vì nguồn đã giữ được. Nếu chưa có đồng ý, một phần nguồn được giữ chỉ hỗ trợ phương án lựa chọn.

</details>

### Bài 2. Giữ nhiều cấu phần nhưng chỉ bán được một bộ

Bộ KIT gồm 1 A và 1 B, không bán lẻ trong ca này. Khách yêu cầu 3 KIT. Nguồn giữ A × 3 và B × 1; không có nguồn thay hoặc hàng chờ. Chính sách cho mua ít bộ hơn nếu khách xác nhận; quyền giữ tạm chỉ bảo vệ trong thời gian lựa chọn.

Yêu cầu: xác định phương án tối đa; mô tả xử lý quyền A thừa nếu khách mua một KIT hoặc không mua; nêu hai ca nghiệm thu ngăn đếm kép và thiếu bộ. Có được diễn giải kết quả là “đã giữ 4 sản phẩm, đủ nhận 2 KIT” không?

<details>
<summary>Tự đối chiếu bài 2</summary>

Chỉ tạo được 1 KIT vì B giới hạn còn 1. Bốn cấu phần không đồng nghĩa hai bộ: phải đủ tỷ lệ A/B = 1/1. Nếu khách xác nhận 1 KIT, cam kết dùng A × 1 và B × 1; A × 2 còn lại phải có kết quả giải phóng hoặc tiếp tục giữ theo một lựa chọn hợp lệ được công bố, không tự vào đơn.

Nếu khách không mua thì kết thúc A × 3 và B × 1; phần chưa biết kết quả kết thúc phải được theo dõi. Ca thứ nhất: có quyền KIT cha và hai phân bổ A/B thì kiểm chứng một bộ dùng đúng hai cấu phần, không trừ lại cùng quyền hai lần. Ca thứ hai: chỉ có B × 1 thì xác nhận 2 KIT phải bị chặn; không tạo đơn hai bộ chỉ vì tổng số cấu phần bằng 4.

</details>

### Bài 3. Phần mua vẫn đủ mã và có hoàn một áo

Giỏ Q3 gồm hai áo giá 300.000 mỗi chiếc, một bình giá 200.000 và một sổ giá 100.000. Mã giảm 10% tiền hàng từ 800.000, tối đa 100.000; phí giao 30.000. Nguồn giữ đủ hai áo và bình nhưng không có sổ. Khách xem lại và xác nhận phương án chỉ gồm áo và bình; quyền nguồn còn hiệu lực.

Nhà bán chấp nhận phương án, thu thành công đúng tổng, rồi giao hai lần. Sau đó khách trả một áo. Chính sách ca: giữ phân bổ giảm lúc chốt, chia theo giá trị dòng và số lượng, không thu hồi thêm ưu đãi khi trả, không hoàn phí giao. Một thông báo hoàn bị gửi lặp.

Yêu cầu: tính tổng đơn và phân bổ giảm; tính tiền hoàn một áo, thu ròng; chỉ ra tác động của thông báo lặp và của sổ bị loại. Nếu tạo thêm quyền giữ khi chuyển từ phương án sang đơn thì cần kiểm tra gì?

<details>
<summary>Tự đối chiếu bài 3</summary>

Giỏ đủ có tiền hàng 900.000 và giảm 90.000, nhưng đó không phải bản đã chấp nhận. Phương án được chốt có tiền hàng 800.000, giảm 80.000 và phí 30.000, tổng 750.000. Giảm của dòng áo là 60.000, bình 20.000; mỗi áo thực trả 270.000 và bình 180.000.

Trả một áo được hoàn 270.000; thu ròng 750.000 − 270.000 = 480.000. Đối chiếu bằng áo còn giữ 270.000 + bình 180.000 + phí 30.000. Thông báo lặp không tạo hoàn lần hai. Sổ không có trong đơn, không bị thu, không còn nghĩa vụ giao hoặc quyền trả của đơn này.

Khi chuyển quyền tạm sang cam kết, kiểm tra số quyền hiệu lực cuối vẫn chỉ bao phủ hai áo và một bình. Nếu hệ thống tạo đối tượng quyền mới thì quyền cũ phải kết thúc/chuyển đúng quan hệ; không được vừa trừ quyền tạm vừa trừ quyền đơn cho cùng ba đơn vị. Hai lần giao cũng không tạo thêm phí ngoài 30.000 đã chốt.

</details>

### Bài 4. Tiền đến sau khi phần giữ đã hết

Phương án Q4 có tổng 730.000, chưa được chấp nhận thành đơn. Mô hình thanh toán của ca này cho phép thu trước khi chấp nhận cuối. Quyền giữ hết hiệu lực có quyết định xác nhận; nguồn sau đó đã cấp hợp lệ cho người khác. Một khoản thu 730.000 thành công được đối chiếu muộn. Nhà bán quyết định không nhận đơn và hoàn toàn bộ. Lệnh hoàn đang chờ; thông báo thu thành công được gửi lại hai lần. Nhân viên muốn tạo lệnh hoàn mới vì khách hỏi chưa thấy tiền.

Yêu cầu: lập kết quả nghiệp vụ về đơn, hàng và tiền; tính đã thu/đã hoàn thực tế/nghĩa vụ hoàn; nêu cách xử lý đề nghị nhân viên và ba tiêu chí Given–When–Then.

<details>
<summary>Tự đối chiếu bài 4</summary>

Không có đơn được chấp nhận; không hồi sinh quyền giữ hoặc lấy lại hàng của người đang có quyền. Đã thu thực tế 730.000; đã hoàn thực tế 0 khi lệnh mới đang chờ; nghĩa vụ phải trả khách 730.000 và toàn bộ số đó đang được lệnh hiện hữu xử lý. Hai thông báo lặp không tăng đã thu lên 2.190.000.

Không tạo lệnh hoàn độc lập chỉ vì khách chưa nhận được tiền. Cần tra kết quả lệnh cũ; nếu chưa rõ thì tiếp tục đối chiếu, nếu thất bại cuối cùng được xác minh thì xử lý lần thử thay thế theo cùng nghĩa vụ và hạn mức. Khi hoàn thành công, tổng hoàn là 730.000 và thu ròng bằng 0.

- Cho trước quyền cũ đã kết thúc và hàng đã cấp cho người khác, khi nhận khoản thu muộn, thì không khôi phục quyền cũ và không chấp nhận đơn trái nguồn.
- Cho trước đã ghi nhận một khoản thu 730.000, khi nhận lại cùng bằng chứng giao dịch, thì tổng thu vẫn 730.000 và không tạo thêm nghĩa vụ hoàn.
- Cho trước lệnh hoàn đang chờ cho toàn bộ nghĩa vụ, khi nhân viên yêu cầu thử hoàn lại, thì chặn tác động trùng và trả tiến độ đối chiếu; chỉ ghi hoàn thành khi có bằng chứng thành công.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao kết quả giữ được ba trong năm đơn vị không đủ để tạo đơn hoặc thu 60% báo giá cũ?
2. Một bộ có quyền cha và phân bổ con phải được đối chiếu thế nào để không làm giảm khả dụng hai lần?
3. Khách đổi từ P1 sang P2 trước chấp nhận khác gì phát lại xác nhận P1 sau khi phản hồi bị mất?
4. Vì sao phần hàng bị loại khỏi phương án không mặc nhiên trở thành hàng chờ hoặc nghĩa vụ giao sau?
5. Khi nguồn chưa trả kết quả giải phóng, vì sao không báo phần quyền đó đã tự do để cấp tiếp?
6. Vì sao áo trả của O-228 hoàn 300.000, còn áo trả ở bài thực hành 3 hoàn 270.000 dù cùng giá niêm yết 300.000?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Quyền nguồn chỉ cho biết phần hàng đang được bảo vệ, chưa có đồng ý mua bớt của khách. Giá theo từng dòng và điều kiện mã/phí có thể đổi; phải lập phương án có số tiền cụ thể rồi xác nhận, không dùng tỷ lệ số đơn vị làm tỷ lệ tiền.
2. Xác định quyền cha là tổng hợp hay trực tiếp chiếm nguồn; trong mô hình cha/con của bài, các phân bổ chỉ chia cùng quyền xuống nguồn. Tổng con bằng phần quyền cha được bao phủ, không cộng cha và con thành hai nghĩa vụ.
3. P2 thay tập hàng hoặc điều kiện, cần bằng chứng xác nhận gắn P2 và không được tái dùng khóa P1 với nội dung khác. Phát lại P1 giữ nguyên dữ kiện để tìm quyết định gốc, không tạo thêm đơn hoặc giữ; cả hành trình vẫn phải có một quyết định chấp nhận cuối có hiệu lực.
4. Ca nền chỉ nhận phần có quyền và được khách chọn. Nhận chờ cần phương án riêng về nguồn tương lai, thời gian, tiền và quyền hủy; giữ dòng thiếu như “đang xử lý” sẽ tạo lời hứa chưa được chấp thuận.
5. Mất phản hồi không chứng minh giải phóng thất bại hoặc thành công. Cấp tiếp khi quyền cũ có thể còn hiệu lực gây bán vượt nguồn; cần đối chiếu thao tác cũ và theo dõi phần chưa rõ đến kết quả có căn cứ.
6. O-228 chốt phần hàng 700.000, không đủ mức TEN nên áo thực trả 300.000. Bài 3 là ca độc lập chốt 800.000, đủ giảm 10% và phân bổ 30.000 cho mỗi áo nên thực trả 270.000. Tiền hoàn dùng bản chụp đã chấp nhận, không lấy giá niêm yết hoặc báo giá của ca khác.

</details>

## Checklist nghiệm thu

- [ ] Tách được phiên bản giỏ, kết quả giữ, phương án, xác nhận và quyết định đơn; mỗi đối tượng có bằng chứng riêng.
- [ ] Báo đủ lượng yêu cầu, giữ hiệu lực, thiếu và chọn theo đúng dòng/biến thể; không dùng tổng sản phẩm cha bù biến thể.
- [ ] Kiểm tra đơn vị bán và nhóm phụ thuộc trước khi đề xuất mua một phần; không nhận bộ thiếu cấu phần.
- [ ] Quyền cha và phân bổ con không chiếm nguồn hai lần; tổng quyền đúng phần nhu cầu và nguồn đủ điều kiện.
- [ ] Phương án trình rõ món bị loại, tổng mới, mã/quà/phí thay đổi, hiệu lực và hành động khách được chọn.
- [ ] Chứng minh khách đồng ý đúng phương án, không dùng nút chung hoặc đồng ý mua đủ giỏ để suy ra mua bớt.
- [ ] Kiểm tra quyền và điều kiện tại điểm chốt; hết hạn hoặc tranh hàng cuối chỉ có một kết quả cấp quyền hợp lệ.
- [ ] Phát lại cùng xác nhận không thêm đơn, giữ, lượt mã hoặc tiền; cùng khóa đổi nội dung có kết quả xung đột rõ ràng.
- [ ] Phần bị loại không còn nghĩa vụ giao giả; quyền thừa và quyền ưu đãi không dùng được theo dõi đến kết quả kết thúc.
- [ ] Phân biệt từ chối, thất bại và chưa rõ ở từng nguồn; không tạo tác động thay thế khi thao tác cũ chưa được đối chiếu.
- [ ] Tách thu thực tế, nghĩa vụ hoàn và lệnh hoàn đang chờ; tiền muộn không giành lại nguồn của người khác.
- [ ] Đối chiếu O-228 thu 730.000, hoàn 300.000, ròng 430.000; tách giao không nhân phí và nhận trả không hồi sinh giữ cũ.

## 12. Bản bàn giao để quyết định một giỏ một phần có an toàn không

Một bản phân tích tốt phải trả lời được bằng bằng chứng, không chỉ bằng nhãn “partial”:

1. Khách ban đầu yêu cầu gì, đang xem phương án nào và đã đồng ý chính xác điều gì?
2. Mỗi phần số lượng có quyền ở nguồn nào, còn hiệu lực tại điểm chốt không và có thuộc một nhóm phải đi cùng không?
3. Giá, mã, quà và phí của tập hàng được chọn là gì; điều kiện thay đổi đã được trình lại chưa?
4. Phần bị loại có còn giữ nguồn, trừ mã, tiền đang xử lý hoặc nghĩa vụ giao giả nào không?
5. Cùng yêu cầu gửi lại và phản hồi muộn có giữ nguyên đúng một quyết định, đúng lượng quyền và đúng số tiền không?
6. Khi khách không mua hoặc nguồn không còn, nghĩa vụ giải phóng và tiền được theo dõi đến kết quả nào?
7. Sau chấp nhận, tách giao và trả một phần có truy về đúng bản chụp giá cùng quyền gốc mà không viết lại lịch sử không?

**Giữ một phần là đầu vào của một quyết định về phạm vi mua, không phải sự cho phép cắt giỏ âm thầm.** Chỉ khi nối được lựa chọn của khách, quyền nguồn, điều kiện tài chính và quyết định chấp nhận thì phần giữ được mới trở thành một đơn có thể giải thích và nghiệm thu.

## Tài liệu tham khảo

1. [Shopify Storefront API — CartWarning](https://shopify.dev/docs/api/storefront/latest/objects/CartWarning): Tra cấu trúc cảnh báo có mã, thông điệp và đối tượng bị ảnh hưởng khi thay đổi giỏ; dùng để đối chiếu cách báo phần dòng cần khách xem lại, không xem cảnh báo là bằng chứng giữ nguồn hoặc đồng ý mua bớt.
2. [commercetools — Carts API](https://docs.commercetools.com/api/projects/carts): Tra phiên bản giỏ, dòng hàng, giá/giảm và thao tác tính lại để rà hợp đồng phương án; cần phân biệt dữ liệu ý định mua với cam kết đơn theo mô hình của nhà bán.
3. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds): Tra hủy khoản chưa thu, hoàn từng phần và trạng thái hoàn; dùng đối chiếu nhánh tiền muộn, không suy chính sách giữ hàng hay áp mã từ nhà cung cấp thanh toán.
