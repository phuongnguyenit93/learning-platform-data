# Thực hành mô tả một giao dịch mua nhiều sản phẩm từ đầu đến cuối

> Trọng tâm bài học là mô tả giao dịch bằng kết quả của từng dòng hàng, không chỉ kể lại các màn hình khách đã đi qua. Nguyên tắc cốt lõi là nối nhất quán giá đã chốt, lượng giữ, số tiền thu hoặc hoàn và cam kết còn lại với bằng chứng của từng sự kiện.

## Mục tiêu học tập

Sau bài thực hành, người học có thể:

- Dựng hồ sơ một đơn nhiều sản phẩm từ giỏ hàng, chốt giá và giữ tồn đến thanh toán, giao hàng, trả hàng và hoàn tiền.
- Tính và đối soát giá phải trả, phân bổ ưu đãi và số tiền hoàn trên từng dòng, thay vì chỉ dựa vào tổng đơn.
- Phân biệt trạng thái hàng, tiền và quyền lợi khách hàng khi một đơn được giao nhiều lần hoặc chỉ trả một phần.
- Viết tiêu chí nghiệm thu cho tranh mua sản phẩm cuối, gửi lại yêu cầu và kết quả thanh toán chưa rõ.
- Kiểm chứng các bất biến về lượng hàng, tiền và định danh giao dịch bằng một chuỗi sự kiện cụ thể.

## 1. Đề bài và sản phẩm cần bàn giao

Một cửa hàng trực tiếp bán hàng vật lý cho khách lẻ. Khách KH-101 mua nhiều loại sản phẩm trong cùng giỏ, thanh toán một lần, nhận hai đợt giao rồi trả lại một sản phẩm. Một khách khác cũng muốn mua chiếc tai nghe cuối cùng. KH-101 có lúc gửi lại yêu cầu vì chưa thấy phản hồi.

Đây là tình huống giả định dùng để luyện phân tích nghiệp vụ thương mại điện tử, không phải chính sách mặc định của mọi cửa hàng. Không cần viết lại quy trình BA chung hoặc thiết kế kỹ thuật chi tiết. Người học phải mô tả được **kết quả nghiệp vụ quan sát và đối soát được**.

Bộ bàn giao gồm:

| Sản phẩm | Nội dung tối thiểu |
|---|---|
| Bảng giỏ và giá đã chốt | Mã dòng, biến thể, lượng mua, giá, giảm theo sản phẩm, giảm theo giỏ, tiền hàng thực trả |
| Bộ quy tắc của giao dịch | Điểm kiểm tra lại giá, điều kiện dùng mã, chính sách giữ đủ hàng, chống gửi lại và hoàn một phần |
| Bảng theo dõi dòng đơn | Lượng đã mua, đã phân bổ, đã giao, đã nhận trả, lượng còn có thể trả và tiền còn có thể hoàn |
| Nhật ký sự kiện đầu-cuối | Mỗi sự kiện tác động gì đến hàng, tiền, trạng thái và thông báo khách |
| Bộ tiêu chí nghiệm thu | Luồng thành công và các nhánh sản phẩm cuối, gửi lại, giao thiếu, trả một phần, hoàn lặp |

Một mô tả chỉ có “đặt hàng → thanh toán → giao hàng → hoàn tất” chưa đáp ứng đề bài. Phải chỉ ra **cái gì được chốt và bằng chứng nào cho phép chuyển trạng thái**.

## 2. Dữ kiện và chính sách giả định

### 2.1. Giỏ hàng và tồn ban đầu

Mọi giá trong bài dùng đồng Việt Nam, là giá khách nhìn thấy và chấp nhận; không có thành phần thuế phải cộng thêm trong phép tính của tình huống. Đơn vị tiền nhỏ nhất để tính là 1 đồng. Mã biến thể là định danh hàng cụ thể, không phải tên sản phẩm chung.

| Dòng | Biến thể | Sản phẩm | Lượng mua | Giá niêm yết mỗi đơn vị | Giảm theo sản phẩm | Tồn vật lý ban đầu |
|---|---|---|---:|---:|---:|---:|
| L1 | BINH-XANH-500 | Bình giữ nhiệt xanh 500 ml | 2 | 300.000 | 10% tiền của dòng | 5 |
| L2 | TAI-NGHE-DEN | Tai nghe đen | 1 | 600.000 | Không có | 1 |
| L3 | SO-A5-TRON | Sổ A5 bìa trơn | 3 | 100.000 | 20.000 mỗi quyển | 10 |

Tại điểm bắt đầu, chưa có hàng giữ chỗ hoặc phân bổ cho đơn khác. **TAI-NGHE-DEN chỉ còn 1 chiếc** trong phạm vi kho đang dùng cho bài. Số lượng trên trang sản phẩm không tự tạo quyền giữ chiếc đó cho khách.

### 2.2. Quy tắc ưu đãi, tiền và thực hiện đơn

1. Mã giỏ `GIO10` giảm 10% tổng tiền hàng **sau giảm theo sản phẩm**, khi tổng này từ 1.300.000 đồng trở lên. Mức giảm tối đa 200.000 đồng; mọi dòng trong giỏ đều đủ điều kiện. Mã áp dụng cho KH-101 trong ca này và chưa được dùng.
2. Giảm theo sản phẩm được tính trước; sau đó mới tính và phân bổ giảm giỏ theo giá trị đủ điều kiện của từng dòng. Trong dữ kiện chính, các kết quả chia đều chính xác đến 1 đồng, nên không phát sinh phần dư làm tròn.
3. Phí giao ban đầu là 30.000 đồng cho cả đơn, **không nằm trong nền tính giảm giỏ**. Cửa hàng giao hai đợt nhưng không thu thêm phí.
4. Khách phải thấy và chấp nhận giá cuối trước khi hệ thống chấp nhận giao dịch. Một giỏ đang xem không phải cam kết rằng giá và tồn sẽ không đổi.
5. Tại điểm đặt hàng, chính sách là **giữ đủ cả ba dòng hoặc không chấp nhận toàn giỏ**. Nếu một dòng không giữ được, phải giải phóng phần đã giữ của yêu cầu thất bại; không tự bỏ dòng rồi thu tiền cho giỏ khác.
6. Một lần giữ chỗ có hạn hiệu lực 10 phút theo đồng hồ xử lý của hệ thống. Đây là giả định vận hành của bài, không phải thời hạn tiêu chuẩn. Trong luồng thành công, kết quả thanh toán được xử lý khi giữ chỗ vẫn còn hiệu lực.
7. Chỉ khởi tạo thu tiền sau khi đã giữ đủ hàng. Thu tiền thành công phải có bằng chứng của giao dịch thanh toán gốc, không dựa riêng vào trang khách quay lại hoặc việc khách bấm nút.
8. Cùng khách, cùng mã yêu cầu và cùng nội dung chốt giỏ phải quy về một giao dịch nghiệp vụ. Cùng mã nhưng nội dung khác là xung đột, không âm thầm sửa giao dịch gốc.
9. Sau khi đơn đã được chấp nhận, nếu khách được chấp thuận trả một phần, cửa hàng hoàn đúng tiền hàng thực trả đã phân bổ cho lượng được trả. Không tính lại ngưỡng mã của hàng giữ lại, không hoàn phí giao ban đầu trong ca trả này, không tự cấp lại lượt dùng mã.
10. Đơn vị trả hàng phải được tiếp nhận và kiểm tra đủ điều kiện trước khi gửi yêu cầu hoàn. Chỉ hàng kiểm tra đạt điều kiện bán lại mới nhập về tồn khả dụng. “Đã yêu cầu trả”, “đã nhận trả” và “đã hoàn tiền” là ba bằng chứng khác nhau.

Chính sách trả cụ thể được chốt cho bài: KH-101 được phép trả một bình còn nguyên vẹn sau khi đã nhận hàng; hàng được tiếp nhận, kiểm tra đạt và đủ điều kiện bán lại. Các ca sai điều kiện trả cần xử lý theo một nhánh khác, không tự áp số hoàn của luồng này.

### 2.3. Định danh giúp nối toàn bộ câu chuyện

| Đối tượng | Mã dùng trong bài | Ý nghĩa |
|---|---|---|
| Khách | KH-101 | Chủ thể được phép xem và gửi lại yêu cầu của mình |
| Giỏ đã chốt | CART-101, phiên bản 7 | Nội dung khách xác nhận trước khi đặt hàng |
| Yêu cầu đặt hàng | REQ-101 | Nhận diện lần chốt mua, gắn với KH-101 và nội dung phiên bản 7 |
| Hồ sơ giao dịch/đơn | O-101 | Theo dõi duy nhất giao dịch của REQ-101, kể cả lúc đang xử lý |
| Lần thu tiền | PAY-101 | Theo dõi kết quả thu đúng 1.272.000 đồng của O-101 |
| Hai đợt giao | SHIP-101-A, SHIP-101-B | Theo dõi phần hàng thực hiện ở từng đợt |
| Yêu cầu trả và hoàn | RETURN-101, REFUND-101 | Theo dõi trả 1 bình của L1 và hoàn đúng phần tiền tương ứng |

Đây là mã minh họa, không bắt buộc định dạng mã của hệ thống thật. Điều bắt buộc là liên kết nhất quán: kết quả thanh toán, lần giao, hàng trả và tiền hoàn không được trôi sang đơn hoặc dòng khác.

## 3. Bước 1 — Chốt giá ở cấp dòng trước khi theo dõi luồng

### 3.1. Tính giỏ và phân bổ ưu đãi

Không lấy 10% của toàn bộ số tiền gồm phí giao. Cũng không tính giảm giỏ trên tiền niêm yết trước khi trừ giảm theo sản phẩm.

| Dòng | Tiền trước giảm | Giảm sản phẩm | Nền tính giảm giỏ | Giảm giỏ phân bổ | Tiền hàng thực trả | Tiền mỗi đơn vị sau giảm |
|---|---:|---:|---:|---:|---:|---:|
| L1 | 2 × 300.000 = 600.000 | 60.000 | 540.000 | 54.000 | 486.000 | 243.000 |
| L2 | 1 × 600.000 = 600.000 | 0 | 600.000 | 60.000 | 540.000 | 540.000 |
| L3 | 3 × 100.000 = 300.000 | 60.000 | 240.000 | 24.000 | 216.000 | 72.000 |
| **Tổng** | **1.500.000** | **120.000** | **1.380.000** | **138.000** | **1.242.000** | Không cộng cột đơn giá |

Kiểm tra quyền dùng mã: 1.380.000 ≥ 1.300.000, nên giỏ đủ ngưỡng. Mức giảm là 10% × 1.380.000 = 138.000, nhỏ hơn trần 200.000. Tổng ba phần giảm giỏ là 54.000 + 60.000 + 24.000 = 138.000.

**Tổng khách chấp nhận trả:** 1.242.000 tiền hàng + 30.000 phí giao = **1.272.000 đồng**.

Bảng giá đã chốt phải giữ được lượng, giá, ưu đãi từng nguồn và chính sách hoàn áp dụng. Chỉ lưu `total = 1.272.000` sẽ không đủ căn cứ tính hoàn một bình sau này.

### 3.2. Ba quyết định phân tích cần nêu rõ

- **Giảm có thứ tự:** giảm sản phẩm làm thay đổi nền tính của mã giỏ. Đổi thứ tự có thể làm khác số tiền và quyền đủ ngưỡng.
- **Ưu đãi toàn giỏ vẫn phải về từng dòng:** tổng 138.000 là số tiền kiểm soát, còn phần 54.000 của L1 giúp xác định tiền thực trả của hai bình. Không dồn toàn bộ mã vào một dòng tùy tiện khi khách trả hàng.
- **Phí giao là thành phần riêng:** hai đợt giao không tự tạo hai lần phí. Khi trả một bình, không tự chia đôi phí hoặc hoàn lại toàn bộ phí nếu chính sách đã chốt không cho phép.

Nếu dữ kiện khác gây phần dư 1 đồng, cần có quy tắc làm tròn và phân bổ phần dư xác định được; tổng phần phân bổ phải đúng tổng ưu đãi. Không được làm tròn từng dòng tùy ý rồi sửa tổng sau. Bài chính chọn dữ kiện không có phần dư để tập trung kiểm chứng luồng đầu-cuối.

## 4. Bước 2 — Mô tả giữ hàng và chấp nhận đơn

### 4.1. Giỏ hiển thị khác với lượng đã giữ

Sau khi kiểm tra giá và quyền ưu đãi, REQ-101 yêu cầu giữ L1 = 2, L2 = 1, L3 = 3. Trong luồng chính, KH-101 thắng quyền giữ tai nghe cuối; yêu cầu của khách KH-202 đến tranh cùng chiếc không được giữ thêm chiếc thứ hai.

| Biến thể | Tồn vật lý trước giữ | Giữ cho O-101 | Khả dụng cho yêu cầu khác sau giữ |
|---|---:|---:|---:|
| BINH-XANH-500 | 5 | 2 | 3 |
| TAI-NGHE-DEN | 1 | 1 | 0 |
| SO-A5-TRON | 10 | 3 | 7 |

Hai khách có thể cùng nhìn thấy “còn 1” trước khi chốt. Tiêu chí đúng không phải là làm cho mọi màn hình biến mất cùng một lúc, mà là **chỉ một giao dịch có thể giữ và sử dụng đơn vị cuối**. Khi triển khai kiểm thử, không giả định bên được nhắc trước trong đề luôn thắng; ca thành công của O-101 chỉ là một nhánh đã chọn để đi tiếp.

Nếu KH-202 thắng, REQ-101 phải đi theo nhánh thất bại toàn giỏ: không thu tiền theo giỏ ban đầu, giải phóng bình và sổ đã giữ nếu có, thông báo phần không đáp ứng và để khách xác nhận giỏ mới. Không được tiếp tục với L1 và L3 trong im lặng vì đó là một thỏa thuận mua khác.

### 4.2. Tách giữ chỗ, phân bổ cho đơn và xuất kho

Trong mô hình minh họa:

- **Giữ chỗ:** hàng được tạm bảo vệ khi giao dịch đang chờ kết quả thanh toán trong thời hạn cho phép.
- **Phân bổ cho đơn:** sau khi thu thành công và chấp nhận đơn, hàng tiếp tục được dành cho cam kết thực hiện O-101, không còn là giữ chỗ thanh toán sắp hết hạn.
- **Xuất kho:** giảm tồn vật lý khi hàng thực sự được xuất cho đợt giao theo quy tắc của bài.

Công thức theo dõi tại từng thời điểm của bài:

`Khả dụng = Tồn vật lý − Giữ chỗ còn hiệu lực − Đã phân bổ nhưng chưa xuất`.

Ba lượng này phải được định nghĩa sao cho không đếm cùng một đơn vị vừa ở “giữ chỗ” vừa ở “đã phân bổ”. Hệ thống thật có thể dùng tên trường hoặc điểm ghi nhận khác; yêu cầu nghiệp vụ vẫn phải bảo đảm không bán vượt lượng có thể cam kết.

Ví dụ với tai nghe: trước giữ là vật lý 1, giữ 0, phân bổ 0, khả dụng 1. Khi giữ, vật lý 1, giữ 1, phân bổ 0, khả dụng 0. Khi đơn đã được chấp nhận, vật lý 1, giữ 0, phân bổ 1, khả dụng vẫn 0. Khi xuất tai nghe, vật lý 0, giữ 0, phân bổ 0, khả dụng vẫn 0. Không trừ hai lần vì vừa chuyển giữ sang phân bổ vừa xuất hàng.

### 4.3. Kết quả thu tiền và hạn giữ

Sau khi giữ đủ hàng, O-101 ở trạng thái chờ thanh toán; PAY-101 theo dõi lần thu 1.272.000 đồng. Khi có bằng chứng thu thành công **và** phần giữ vẫn hợp lệ, hệ thống ghi nhận kết quả thu một lần, chấp nhận đơn và chuyển hàng sang phân bổ thực hiện.

Nếu chưa rõ kết quả tiền, không ghi thất bại chỉ vì hết thời gian chờ của màn hình. Nếu giữ chỗ hết hạn rồi mới nhận kết quả thu, không tự tái tạo quyền sở hữu chiếc tai nghe đã bán cho người khác. Cần kiểm tra giao dịch và khả năng thực hiện; khi không thể thực hiện đúng cam kết, xử lý bù tiền theo nhánh đã đặc tả và thông báo rõ cho khách. Giữ chỗ hết hạn không phải bằng chứng rằng tiền chưa từng được thu.

## 5. Ví dụ hoàn chỉnh — Nhật ký đầu-cuối của O-101

```mermaid
flowchart TD
    A["KH-101 xác nhận giỏ phiên bản 7"] --> B["Kiểm tra giá và quyền ưu đãi"]
    B --> C["Giữ đủ ba dòng cho REQ-101"]
    C --> D["Theo dõi thu tiền PAY-101"]
    D --> E["Có bằng chứng thu thành công và giữ còn hợp lệ"]
    E --> F["Chấp nhận O-101 và phân bổ hàng"]
    F --> G["Giao bình và sổ đợt A"]
    G --> H["Giao tai nghe đợt B"]
    H --> I["Tiếp nhận và kiểm tra một bình trả"]
    I --> J["Theo dõi hoàn 243.000 đồng"]
    J --> K["Xác nhận hoàn thành và đối soát"]
```

Sơ đồ diễn tả luồng chính đã chọn, không khẳng định mọi giao dịch đều đi qua mọi nút. Tranh mua thất bại, thanh toán chưa rõ và hàng trả không đạt phải có nhánh kết quả riêng như các quy tắc và tiêu chí bên dưới.

| Mốc | Sự kiện/bằng chứng | Hàng | Tiền | Điều khách được biết |
|---|---|---|---|---|
| E1 | Khách chấp nhận CART-101 phiên bản 7 | Chưa giữ | Chưa thu | Ba dòng, tổng 1.272.000 và các điều kiện mua |
| E2 | REQ-101 giữ đủ hàng | Giữ 2 bình, 1 tai nghe, 3 sổ | Chưa thu | Giao dịch đang chờ thanh toán, không phải đã giao |
| E3 | Khởi tạo PAY-101 | Giữ còn hiệu lực | Đang xử lý 1.272.000 | Theo dõi cùng giao dịch, không bấm lại để tạo lần thu độc lập |
| E4 | Nhận bằng chứng PAY-101 thành công | Chuyển giữ sang phân bổ cho O-101 | Đã thu 1.272.000 một lần | Đơn được chấp nhận, dự kiến giao hai đợt |
| E5 | Khách gửi lại REQ-101 cùng nội dung | Không giữ thêm, không tăng phân bổ | Không thu thêm | Trả về O-101 và kết quả hiện có |
| E6 | SHIP-101-A có bằng chứng xuất và giao nhận | Xuất/giao 2 bình và 3 sổ; tai nghe còn chờ đợt B | Không thu thêm | Giao một phần: dòng nào đã giao, dòng nào còn chờ |
| E7 | SHIP-101-B có bằng chứng xuất và giao nhận | Xuất/giao 1 tai nghe | Không đổi tiền | Cả ba dòng đã giao đủ; quyền hậu mãi chưa bị xóa |
| E8 | RETURN-101 được yêu cầu cho 1 bình L1 | Chưa nhập thêm tồn chỉ vì có yêu cầu | Chưa hoàn | Đang xét/tiếp nhận trả, chưa phải tiền đã về |
| E9 | Nhận đúng bình và kiểm tra đạt | Ghi nhận 1 bình đã nhận trả; được nhập lại bán theo chính sách | Xác lập số hoàn 243.000 | Trả được chấp nhận và đang xử lý hoàn |
| E10 | Gửi REFUND-101 | Không nhập tồn lần nữa | 243.000 đang xử lý, giữ ngân sách hoàn để tránh trùng | Đang hoàn, chưa xác nhận hoàn thành |
| E11 | Nhận bằng chứng REFUND-101 thành công | Không đổi lượng | Đã hoàn 243.000 một lần | Xác nhận kết quả hoàn; tổng thực chi còn 1.029.000 |

Các mốc là thứ tự minh họa, không phải timestamp bắt buộc. Trong thực tế sự kiện có thể đến muộn, gửi lại hoặc cần đối chiếu. Hồ sơ phải giữ được liên kết và trạng thái phù hợp, không chỉ thêm một dòng nhật ký rồi áp lại toàn bộ tác động mỗi lần nhận tin.

### 5.1. Bảng dòng sau hai đợt giao

| Dòng | Lượng đã chốt | Đã xuất/giao đợt A | Đã xuất/giao đợt B | Tổng đã giao | Còn phải giao |
|---|---:|---:|---:|---:|---:|
| L1 | 2 | 2 | 0 | 2 | 0 |
| L2 | 1 | 0 | 1 | 1 | 0 |
| L3 | 3 | 3 | 0 | 3 | 0 |

Sau E6, đơn chưa “giao đủ” vì L2 còn thiếu. Sau E7, hàng đã giao đủ nhưng không nên diễn giải “hoàn tất” thành mất mọi quyền đổi trả. Có thể dùng nhãn nghiệp vụ khác nhau, miễn là người học giải thích rõ điều kiện của nhãn và phần nghĩa vụ còn tồn tại.

### 5.2. Đối soát tồn qua xuất và nhận trả

Sau khi đã xuất đủ hai đợt, tồn vật lý còn 3 bình, 0 tai nghe và 7 sổ. Không còn lượng giữ thanh toán hoặc lượng phân bổ chưa xuất cho O-101.

Khi một bình được nhận trả và kiểm tra đủ điều kiện bán lại ở E9, tồn vật lý bán được của bình tăng từ 3 lên 4; khả dụng tăng tương ứng vì bình này không bị giữ/phân bổ cho đơn khác trong dữ kiện bài. Không tăng ở E8, không tăng lần nữa khi hoàn tiền thành công ở E11. Nếu hàng trả cần cách ly để kiểm tra thêm, nó không được tính vào lượng bán được chỉ vì kho đã nhận kiện.

## 6. Bước 4 — Tính trả một phần và đối soát tiền cuối kỳ giao dịch

### 6.1. Tiền hoàn cho một bình

L1 gồm hai bình giống nhau, có cùng giá và cùng phần ưu đãi trong tình huống này:

- Tiền hàng thực trả cả L1: 486.000 đồng.
- Tiền hàng thực trả một bình: 486.000 ÷ 2 = **243.000 đồng**.
- Lượng chấp nhận trả của RETURN-101: 1 bình.
- Tiền hoàn theo chính sách: **243.000 đồng**; không hoàn 300.000 đồng niêm yết và không hoàn thêm phí giao.

Không lấy giá hiện tại của bình trên website. Không tính lại mã GIO10 theo giá trị hàng còn giữ vì chính sách đã chốt không thu hồi ưu đãi của phần giữ lại trong ca này. Nếu nghiệp vụ thực tế chọn chính sách khác, phải thay chính sách và lập phép tính tương ứng trước khi triển khai; không đổi chính sách ngầm lúc hoàn tiền.

### 6.2. Bảng kết quả sau khi hoàn thành E11

| Thành phần | Đã chốt/đã thu ban đầu | Đã hoàn thành hoàn | Giá trị khách còn thực chi |
|---|---:|---:|---:|
| L1 — hai bình, trả một | 486.000 | 243.000 | 243.000 |
| L2 — tai nghe | 540.000 | 0 | 540.000 |
| L3 — ba sổ | 216.000 | 0 | 216.000 |
| Phí giao | 30.000 | 0 | 30.000 |
| **Tổng** | **1.272.000** | **243.000** | **1.029.000** |

Hai cách kiểm tra phải khớp:

1. Theo tiền: 1.272.000 đã thu − 243.000 đã hoàn = **1.029.000**.
2. Theo hàng/phí khách giữ lại: 243.000 + 540.000 + 216.000 + 30.000 = **1.029.000**.

Con số này là tiền khách thực chi của tình huống, không tự đồng nghĩa doanh thu kế toán hoặc tiền đã về tài khoản ngân hàng của cửa hàng.

### 6.3. Quyền còn lại không bị xóa bởi một lần trả

Sau khi xử lý RETURN-101, L1 đã giao 2 và đã nhận trả 1. Theo dữ kiện bài, một bình còn lại có thể tiếp tục được xét trả bằng một yêu cầu riêng nếu còn đủ điều kiện; không đánh dấu cả dòng “đã trả hết”. L2 và L3 không chuyển thành trả/hủy chỉ vì L1 có trả hàng.

Để chặn hai yêu cầu hoàn song song cùng chiếm một phần tiền, có thể mô tả ngân sách nghiệp vụ:

`Tiền hàng còn có thể nhận yêu cầu hoàn = Tiền hàng thực trả − Tiền đã hoàn thành công − Tiền đang được dành cho các yêu cầu hoàn hợp lệ chưa kết thúc`.

Phạm vi và loại khoản tiền phải thống nhất khi áp dụng công thức. Với REFUND-101 đang xử lý, 243.000 này đã nằm trong phần dành cho yêu cầu đang mở, nên không được một yêu cầu khác dùng lại. Nếu yêu cầu hoàn thật sự thất bại, phải xử lý kết thúc/đối soát và giải phóng phần dành theo quy tắc, không chỉ gửi một yêu cầu mới rồi bỏ quên yêu cầu cũ.

Lượng cũng cần kiểm soát tương tự. Một đơn vị không thể đồng thời được dùng cho hai yêu cầu trả khác nhau. Việc một yêu cầu được gửi lại khác với một yêu cầu mới cho bình còn lại; hệ thống phải phân biệt hai trường hợp.

## 7. Tiêu chí nghiệm thu dùng để kiểm chứng bản mô tả

### AC1 — Giá của giỏ chốt khớp phép tính

**Given** giỏ phiên bản 7 có đúng ba dòng và quyền dùng mã như dữ kiện, **When** khách xác nhận mua, **Then** tiền hàng sau giảm là 1.242.000, phí giao 30.000 và tổng phải trả 1.272.000 đồng; tổng phần giảm giỏ của các dòng đúng 138.000. Không cộng phí giao vào nền giảm.

### AC2 — Hai người tranh chiếc cuối

**Given** TAI-NGHE-DEN còn 1 chiếc khả dụng và hai khách chưa có giữ chỗ cùng muốn mua 1 chiếc, **When** hai yêu cầu được xử lý, **Then** tổng lượng giữ/phân bổ hợp lệ cho chiếc này không vượt 1; chỉ một yêu cầu có thể tiến vào nhánh đã giữ đủ hàng. Yêu cầu thua không bị thu tiền cho giỏ ban đầu và không tự trở thành đơn mua ít dòng hơn.

### AC3 — Gửi lại cùng giao dịch không tăng nghĩa vụ hoặc tiền

**Given** REQ-101 đã được tiếp nhận cho KH-101 và nội dung chốt giỏ phiên bản 7, **When** KH-101 gửi lại cùng mã và cùng nội dung, **Then** trả hồ sơ O-101/kết quả hiện có, không tạo thêm đơn nghiệp vụ, không giữ thêm 2 bình/1 tai nghe/3 sổ và không khởi tạo thêm lần thu độc lập. Nếu đang xử lý, kết quả phải thể hiện đang xử lý, không bịa thành công.

### AC4 — Cùng mã nhưng khác nội dung là xung đột

**Given** REQ-101 đã gắn với lượng L1 = 2, **When** một yêu cầu dùng lại REQ-101 nhưng đổi L1 thành 3, **Then** hệ thống không âm thầm sửa O-101 hoặc coi đây là gửi lại hợp lệ. Khách nhận thông tin xung đột và cần xác nhận một yêu cầu mới nếu muốn mua giỏ khác.

### AC5 — Thanh toán chưa rõ không phải tự động chưa thu

**Given** đã gửi PAY-101 nhưng chưa có bằng chứng kết quả đáng tin cậy, **When** khách tải lại hoặc hết thời gian chờ của giao diện, **Then** hệ thống tiếp tục tra cứu/đối soát cùng PAY-101, không tự tạo thêm lần thu chỉ vì màn hình không trả kết quả. Nếu giữ chỗ hết hạn, kết quả tiền và khả năng thực hiện được xử lý bằng nhánh ngoại lệ riêng.

### AC6 — Giao đợt A không hoàn tất mọi dòng

**Given** đã thu 1.272.000 và phân bổ đủ hàng, **When** SHIP-101-A giao 2 bình cùng 3 sổ, **Then** L1/L3 được ghi đúng lượng giao, L2 vẫn còn phải giao 1, đơn thể hiện giao một phần. Không thu thêm phí, không ghi tai nghe đã giao theo trạng thái của kiện khác.

### AC7 — Hoàn một bình không làm sai hàng giữ lại

**Given** khách đã nhận đủ và một bình L1 được nhận trả đạt điều kiện, **When** lập REFUND-101, **Then** số hoàn là 243.000, không tính lại mã cho phần còn giữ, không hoàn phí giao, không sửa trạng thái trả của L2/L3. Chưa có bằng chứng hoàn thành thì chưa báo “đã hoàn tiền”.

### AC8 — Hoàn lặp và trả bình còn lại là hai ca khác nhau

**Given** REFUND-101 đang xử lý hoặc đã thành công cho một bình, **When** cùng yêu cầu được gửi lại, **Then** không dành thêm ngân sách và không hoàn thêm 243.000 lần nữa. **When** khách tạo yêu cầu mới cho bình còn lại, **Then** xét lượng/tiền còn lại và điều kiện trả, không chặn chỉ vì L1 đã có một lần hoàn.

### AC9 — Sự kiện hàng trả gửi lại không tăng kho lần nữa

**Given** đã nhận và kiểm tra đúng một bình thuộc RETURN-101, **When** cùng bằng chứng tiếp nhận hàng được gửi lại, **Then** lượng đã nhận trả vẫn là 1, tồn tăng đúng 1 lần; kết quả tiền không tự thay đổi chỉ vì sự kiện kho được gửi lại.

## Lỗi thường gặp và cách sửa

| Cách mô tả sai | Hệ quả | Sửa ngay trên hồ sơ giao dịch |
|---|---|---|
| Chỉ ghi tổng 1.272.000, không giữ phần tiền của L1/L2/L3 | Không giải thích được hoàn 1 bình là bao nhiêu | Lưu bảng giá đã chốt và phân bổ đủ từng dòng; kiểm tổng phần phân bổ |
| Đánh dấu đặt hàng thành công trước khi biết giữ đủ tai nghe | Hai khách cùng được hứa chiếc cuối | Gắn chấp nhận đơn với điều kiện giữ đủ và kết quả tiền theo chính sách |
| Ghi “timeout = thất bại”, cho khách thanh toán mới | Có thể thu hai lần khi kết quả cũ đến muộn | Tiếp tục theo giao dịch gốc và nêu nhánh đối soát/bù khi cần |
| Mỗi lần nhận sự kiện thanh toán đều cộng tiền | Tiền đã thu vượt thực tế | Gắn sự kiện với giao dịch gốc; áp tác động nghiệp vụ một lần |
| Sau giao đợt A, đặt toàn đơn thành đã giao | Tai nghe còn thiếu nhưng hệ thống mất nghĩa vụ giao | Theo dõi lượng từng dòng và từng đợt; tổng hợp đơn từ kết quả có bằng chứng |
| Hoàn theo giá niêm yết 300.000 | Hoàn vượt 57.000 so với tiền hàng thực trả của bình | Hoàn theo giá trị đã phân bổ 243.000 và đúng chính sách phí |
| Nhập lại kho khi khách mới bấm yêu cầu trả | Bán hàng chưa hề nhận hoặc không bán lại được | Tách yêu cầu, nhận thực tế, kiểm tra và nhập bán được |
| Cấm mọi hoàn tiếp theo khi dòng đã từng hoàn | Khóa sai quyền trả bình thứ hai | Kiểm lượng/tiền còn lại, phân biệt gửi lại và yêu cầu mới |

## Bài thực hành

Ba bài đầu là **các nhánh độc lập bắt đầu từ đơn đã thu và giao đủ 1.272.000 đồng, chưa có lần trả/hoàn nào**, trừ khi đề nói khác. Bài 4 có một bộ dữ kiện độc lập riêng. Không cộng dồn số hoàn giữa các bài hoặc cộng vào kết quả trả một bình ở luồng mẫu.

### Bài 1 — Khách trả hai quyển sổ

Khách được nhận trả 2 trong 3 quyển của L3, hàng đều kiểm tra đạt. Chính sách ưu đãi và phí giao giữ nguyên như đề chính. Hãy tính số hoàn, tiền khách còn thực chi và lượng sổ khách giữ. Nêu hai bằng chứng khác nhau cần có để xác nhận “đã nhận trả” và “đã hoàn tiền”.

### Bài 2 — Một dòng không thể giao sau khi đã thu

Nhánh này bắt đầu từ **sau thu và chấp nhận đơn, trước khi xuất hàng**. Cửa hàng phát hiện tai nghe bị hỏng nên không thể giao L2. Khách đồng ý hủy riêng L2 và vẫn nhận L1/L3. Theo chính sách bổ sung riêng của nhánh này, cửa hàng không tính lại mã của phần giữ lại, hoàn đủ tiền hàng thực trả của L2 và vẫn thu đúng phí giao 30.000 để thực hiện các dòng còn lại. Hãy lập kết quả tiền, lượng còn phải giao và tiêu chí không áp nhầm chính sách “giữ đủ hoặc không” của thời điểm chốt ban đầu vào việc xử lý sự cố sau đó.

### Bài 3 — Thu tiền đến muộn khi giữ chỗ đã hết

Nhánh này bắt đầu ở một lần thử khác, không phải O-101 đã thành công: đã giữ đủ rồi gửi lần thu, hết hạn giữ khi kết quả còn chưa rõ; hàng được giải phóng, tai nghe sau đó được giao dịch khác giữ hợp lệ. Kết quả đối soát xác nhận lần thu của khách đầu **đã thành công 1.272.000 đồng**, nhưng không thể thực hiện đủ đơn theo chính sách toàn giỏ. Chính sách xử lý lỗi của nhánh là không nhận đơn thiếu dòng và hoàn toàn bộ khoản đã thu. Hãy viết trạng thái trước/sau đối soát, số hoàn cần theo dõi, thông báo khách và các tác động không được làm lặp nếu kết quả thanh toán đến hai lần.

### Bài 4 — Dựng bản đối soát có hàng chờ giao và tiền chờ hoàn

Một đơn độc lập O-204 đã chấp nhận và thu thành công **614.000 đồng**. Bản giá đã chốt gồm L-A: 2 hộp × 200.000 đồng, giảm theo sản phẩm 40.000 đồng, giảm giỏ phân bổ 36.000 đồng, tiền hàng thực trả 324.000 đồng; L-B: 1 đèn giá 300.000 đồng, không giảm sản phẩm, giảm giỏ phân bổ 30.000 đồng, tiền hàng thực trả 270.000 đồng. Phí giao 20.000 đồng không được hoàn trong tình huống này; không tính lại ưu đãi sau trả. Trước giao, cả hai dòng đã được phân bổ đủ hàng.

Chuỗi bằng chứng: (a) giao đủ 2 hộp L-A; (b) nhận trả đúng 1 hộp, kiểm tra đạt và nhập lại bán được một lần; (c) khởi tạo hoàn R-204 trị giá 162.000 đồng cho hộp đó nhưng chưa có kết quả cuối; (d) nhận lại đúng bằng chứng giao và nhận trả cũ. Đèn L-B vẫn chưa xuất/giao. Chưa có phát sinh tiền hoặc hàng nào khác. Khoản hoàn đang xử lý phải giữ ngân sách của đúng đơn vị trả; một đơn vị không được dùng đồng thời cho hai yêu cầu trả.

Hãy lập bảng cho từng dòng gồm: lượng đã chốt, đã giao, đã nhận trả, còn phải giao, tiền đã hoàn thành và tiền đang dành cho hoàn. Tính tiền thu ròng hiện tại; phần tiền hàng L-A chưa bị chiếm bởi hoàn thành công hoặc hoàn đang xử lý; kết quả sau khi R-204 được xác nhận thành công. Viết ba tiêu chí nghiệm thu chứng minh sự kiện lặp không làm tăng kho/tiền, hoàn xong không đóng nhầm nghĩa vụ giao L-B và yêu cầu mới không dùng lại hộp đã trả.

<details>
<summary>Gợi ý đối chiếu các bài tập</summary>

**Bài 1:** Mỗi sổ thực trả 72.000, nên hoàn 2 × 72.000 = **144.000 đồng**. Tiền thực chi sau hoàn thành là 1.272.000 − 144.000 = **1.128.000 đồng**. Khách giữ 1 sổ; L3 đã giao 3 và đã nhận trả 2, không sửa lịch sử thành chỉ giao 1. Bằng chứng kho xác nhận đã nhận/kiểm tra đúng 2 sổ; bằng chứng của lần hoàn xác nhận 144.000 đã hoàn thành. Một bằng chứng không thay thế bằng chứng kia.

**Bài 2:** Hoàn L2 là **540.000 đồng**, tiền khách còn thực chi sau hoàn thành là **732.000 đồng** = 486.000 L1 + 216.000 L3 + 30.000 phí giao. L1 còn phải giao 2, L3 còn phải giao 3, L2 không còn nghĩa vụ giao vì đã được hủy theo thỏa thuận. Không báo toàn bộ O-101 chưa từng tồn tại, không giải phóng nhầm hàng của L1/L3, không hoàn giá niêm yết 600.000. Quy tắc toàn giỏ ở bước chốt đã hoàn tất với bằng chứng giữ đủ tại thời điểm đó; sự cố mới cần quy tắc xử lý sau chấp nhận và đồng ý rõ của khách, không phải âm thầm sửa giỏ trước khi thu.

**Bài 3:** Trước đối soát, tiền là **chưa rõ kết quả**, không phải mặc định chưa thu; hồ sơ chưa được đóng. Sau đối soát xác nhận đã thu, không chiếm lại tai nghe đã dành cho giao dịch khác và không báo nhận đơn đủ hàng. Theo chính sách nhánh, ghi không thể thực hiện toàn giỏ và theo dõi hoàn **1.272.000 đồng**; trong khi hoàn đang xử lý vẫn ghi đã thu 1.272.000, hoàn đang xử lý 1.272.000, chưa xác nhận đã hoàn thành. Sau có bằng chứng hoàn thành, thực chi của giao dịch thất bại là 0. Thông báo rõ đơn không được thực hiện, khoản đã thu và tiến độ hoàn; không hứa tiền đã về khi chưa có bằng chứng. Kết quả thu gửi lại không cộng thêm tiền, không tạo đơn mới, không giữ thêm hàng và không mở khoản hoàn độc lập thứ hai cho cùng khoản phải hoàn.

**Bài 4:** Bản đối soát sau bước (d):

| Dòng | Đã chốt | Đã giao | Đã nhận trả | Còn phải giao | Hoàn thành công | Dành cho hoàn đang xử lý |
|---|---:|---:|---:|---:|---:|---:|
| L-A | 2 | 2 | 1 | 0 | 0 | 162.000 |
| L-B | 1 | 0 | 0 | 1 | 0 | 0 |

Tiền thu ròng hiện tại là **614.000 đồng** vì chưa có hoàn thành công; không trừ 162.000 đang xử lý vào cột này. Phần tiền hàng L-A chưa bị chiếm là `324.000 − 0 − 162.000 = 162.000 đồng`, tương ứng hộp còn lại, nhưng quyền trả hộp đó vẫn phải được xét theo chính sách. Không dùng phần tiền này để hoàn lần nữa cho hộp đã trả. Khi R-204 thành công, tổng hoàn thành công là 162.000, phần đang xử lý của R-204 trở về 0 và tiền thu ròng là **452.000 đồng** = 162.000 hộp còn giữ + 270.000 đèn còn phải giao + 20.000 phí. Chỉ chuyển cùng một nghĩa vụ từ đang hoàn sang đã hoàn, không cộng thêm một nghĩa vụ nữa.

Ba tiêu chí mẫu:

1. **Given** đã áp dụng bằng chứng giao 2 hộp và nhận trả 1 hộp, **When** đúng bằng chứng đó đến lại, **Then** lượng đã giao vẫn 2, đã nhận trả vẫn 1 và kho chỉ nhập tăng 1 hộp một lần; không tạo thêm khoản hoàn.
2. **Given** R-204 đang xử lý và L-B chưa giao, **When** nhận kết quả R-204 thành công, **Then** ghi hoàn 162.000 một lần, giữ L-B còn phải giao 1 và không báo đơn đã hoàn tất mọi nghĩa vụ. Kết quả hoàn gửi lại không trừ thêm tiền.
3. **Given** một hộp L-A đã nằm trong yêu cầu trả R-204, **When** có yêu cầu mới cho chính hộp ấy, **Then** không dành thêm lượng hoặc ngân sách; nếu yêu cầu cho hộp còn lại thì xét đúng phần lượng và tiền còn lại thay vì chặn toàn bộ dòng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một bảng tổng tiền đúng chưa đủ chứng minh hồ sơ giao dịch đầu-cuối đúng?
2. Điểm khác nhau về bằng chứng giữa “đã tiếp nhận yêu cầu”, “đã giữ đủ hàng” và “đã chấp nhận đơn” là gì?
3. Vì sao chuyển giữ chỗ sang phân bổ cho cùng đơn không được làm giảm khả dụng lần thứ hai?
4. Sau khi đã giao đủ, vì sao vẫn cần theo dõi nghĩa vụ hậu mãi riêng với trạng thái giao hàng?
5. Vì sao kết quả hoàn thành công không phải là bằng chứng rằng hàng trả đã đủ điều kiện bán lại?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Tổng đúng có thể che sai ở từng dòng hoặc từng thời điểm.** Một dòng bị hoàn thừa và dòng khác bị thiếu có thể bù nhau ở tổng; hồ sơ còn phải chứng minh lượng, ưu đãi, tiền và nghĩa vụ theo đúng định danh, bằng chứng và thời điểm.
2. **Tiếp nhận chứng minh hệ thống đã nhận ý định; giữ đủ chứng minh tài nguyên được bảo vệ theo quy tắc; chấp nhận đơn chứng minh điều kiện cam kết đã đạt.** Trong bài, điều kiện cuối còn cần thu thành công khi giữ còn hợp lệ. Ba thông báo không thay thế nhau, vì thiếu một điều kiện có thể dẫn sang nhánh ngoại lệ.
3. **Đó là chuyển loại của cùng một lượng đã dành, không phải dành thêm hàng.** Giữ giảm bao nhiêu thì phân bổ tăng đúng bấy nhiêu; nếu hai cột cùng giữ lượng cũ sẽ đếm đôi, làm sai khả dụng và ảnh hưởng giao dịch khác.
4. **Giao đủ chỉ kết thúc phần đáp ứng hàng theo bằng chứng hiện có.** Quyền xét trả, nghĩa vụ nhận trả và tiền hoàn có thể phát sinh hoặc còn mở sau đó; gộp thành một nhãn đóng duy nhất dễ bỏ rơi quyền lợi hợp lệ của khách.
5. **Bằng chứng hoàn thuộc chiều tiền, còn khả năng bán lại thuộc kiểm nhận hàng và chính sách tồn.** Hàng có thể hỏng hoặc còn cách ly dù đã hoàn cho khách. Chỉ bằng chứng kiểm tra đủ điều kiện mới cho phép tăng khả dụng; sự kiện tiền không tự nhập kho.

</details>

## Checklist nghiệm thu

- [ ] Mỗi sự kiện thu, giao, trả và hoàn nối được về đúng đơn, dòng hoặc phần lượng liên quan.
- [ ] Bảng chốt giá lưu đủ giảm sản phẩm, giảm giỏ và phí riêng; tổng phân bổ khớp tổng phải trả.
- [ ] Điều kiện dùng mã được kiểm tra theo đúng nền tính và thứ tự, không cộng phí ngoài phạm vi vào ưu đãi.
- [ ] Nhánh tranh đơn vị cuối không cho tổng giữ/phân bổ hợp lệ vượt lượng khả dụng.
- [ ] Chuyển giữ sang phân bổ rồi xuất hàng không trừ hoặc giải phóng cùng một lượng hai lần.
- [ ] Yêu cầu gửi lại cùng mã/nội dung trả giao dịch cũ; cùng mã khác nội dung có kết quả xung đột rõ ràng.
- [ ] Sự kiện giao một phần chỉ đổi lượng của đúng dòng/kiện; phần còn phải giao vẫn được theo dõi.
- [ ] Trả một phần dùng giá và ưu đãi đã chốt, giữ đúng chính sách phí và quyền của phần khách còn giữ.
- [ ] Khoản hoàn đang xử lý giữ ngân sách, nhưng không bị ghi nhầm thành hoàn thành công hoặc trừ tiền thu ròng sớm.
- [ ] Hàng nhận trả chỉ tăng khả dụng khi đạt điều kiện; bằng chứng gửi lại không tăng lượng hoặc tiền lần nữa.
- [ ] Hồ sơ chưa đóng khi còn giao thiếu, tiền chưa rõ hoặc hoàn đang xử lý; việc bàn giao ngoại lệ có trạng thái và đầu mối rõ.

## 8. Cách tự rà soát bộ bàn giao

Bắt đầu từ từng dòng và đi hết vòng đời, không đọc riêng từng bảng như những tài liệu không liên quan:

1. Chọn L1: từ 2 bình ở giỏ, giữ 2, phân bổ 2, giao 2, nhận trả 1 đến hoàn 243.000; mọi bước phải có định danh và bằng chứng tương ứng.
2. Chọn L2: từ chiếc cuối, kiểm tra yêu cầu thua không giữ thêm được, đến giao đợt B; không có bước nào “đã giao” chỉ nhờ thanh toán thành công.
3. Chọn L3: kiểm ba quyển có cùng giá thực trả 72.000 và không bị tác động bởi việc trả một bình.
4. Cộng lại các dòng cùng phí; kiểm tiền đã thu trừ tiền đã hoàn bằng đúng 1.029.000 của luồng mẫu. Tách tiền đang xử lý khỏi tiền đã hoàn thành.
5. Phát lại lần lượt REQ-101, kết quả PAY-101, sự kiện nhận trả và kết quả REFUND-101; số đơn, hàng và tiền không thay đổi lần hai.
6. Đổi một điều kiện thành thất bại, như không giữ được tai nghe hoặc bình trả không đạt; bản mô tả phải chỉ ra nhánh kết quả, không tiếp tục dùng kết luận của luồng thành công.

Một hồ sơ đầu-cuối tốt không cần nhiều nhãn trạng thái đẹp. Nó cần trả lời nhất quán: **khách còn giữ gì, cửa hàng còn nợ hàng hay tiền gì, bằng chứng nào đã có và điều gì vẫn đang chờ**. Đó là cơ sở để chuyển một câu chuyện mua hàng thành quy tắc nghiệp vụ và tiêu chí nghiệm thu kiểm chứng được.

## Tài liệu tham khảo

1. [Shopify Help Center — How order statuses work](https://help.shopify.com/en/manual/fulfillment/managing-orders/order-status). Đối chiếu cách tách trạng thái đơn, thanh toán, thực hiện và trả hàng; dùng để rà chỗ bản mô tả đang lấy một nhãn thay cho nhiều chiều nghiệp vụ, không coi tên trạng thái của sản phẩm là chuẩn bắt buộc.
2. [Shopify Help Center — Refunding orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/refunding-orders). Tra cứu hoàn một phần, phí giao và lựa chọn nhập lại tồn để đặt câu hỏi về phạm vi tiền, hàng và quyền xử lý; chính sách tính số hoàn của bài vẫn là bộ giả định đã chốt riêng.
3. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests). Tham khảo cơ chế nhận diện lần gửi lại và xử lý tham số không khớp; dùng làm ví dụ chính thức cho yêu cầu tác động một lần, không suy rằng chỉ thêm khóa của cổng thanh toán là đã chống trùng toàn bộ đơn và kho.
