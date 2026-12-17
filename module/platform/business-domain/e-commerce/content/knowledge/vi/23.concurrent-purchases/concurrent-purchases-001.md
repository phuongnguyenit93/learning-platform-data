# Phân tích hai khách cùng mua sản phẩm cuối cùng

> **Trọng tâm bài học:** Phân xử hai nhu cầu trên cùng đơn vị hàng cuối, truy vết quyền giữ, cam kết bán và tiền của từng người mua. **Nguyên tắc cốt lõi:** Chỉ hứa trong phần nguồn đã được bảo vệ; ảnh chụp còn hàng, bản gửi lại hay khoản thu đến muộn không được tạo thêm quyền trên cùng chiếc.

## Mục tiêu học tập

- Xác định bể nguồn, biến thể, đơn vị và điều kiện khiến hai lần mua thực sự tranh cùng phần hàng.
- Thiết kế cửa cấp quyền và cửa chấp nhận bán để các quyền độc lập không chồng lấn trên sản phẩm cuối.
- Đối chiếu riêng đơn, giữ tồn, lượt ưu đãi, thu và hoàn khi có hai khách và bản truyền lặp.
- Phân tích các nhánh hết hạn, mất phản hồi, khoản thu muộn và hủy trước xuất mà không viết lại lịch sử.
- Viết tiêu chí nghiệm thu chứng minh cả kết quả khách thấy lẫn các bất biến hàng, tiền và quyền lợi.

## 1. Hai màn hình cùng báo còn hàng không tạo ra hai sản phẩm

Lúc mở trang chi tiết, An và Bình đều thấy “Còn 1”. Cả hai thêm hàng vào giỏ, chọn địa chỉ rồi bấm đặt. Nếu chỉ nghiệm thu rằng mỗi khách nhận một mã đơn khác nhau, hệ thống có thể trông hoạt động bình thường trong khi cửa hàng đã hứa giao hai chiếc dù chỉ có một chiếc đủ điều kiện bán.

Bài toán cần phân tích không phải là tìm xem ai nhấp chuột nhanh hơn. Cần xác định **tại thời điểm nào, trên nguồn hàng nào, một lần mua có quyền chiếm phần số lượng cuối; bằng chứng nào xác nhận quyền đó; người không lấy được quyền sẽ nhận kết quả gì; các tác động tiền và ưu đãi được giải quyết ra sao**.

Ba khẳng định thường bị nhầm là một:

- **Có thể giới thiệu:** dữ liệu hiển thị cho biết sản phẩm có khả năng bán theo một ảnh chụp đã biết.
- **Đã bảo vệ hàng:** một quyền có hiệu lực đang dành số lượng cho đúng nhu cầu mua, làm nhu cầu khác không được sử dụng phần đó.
- **Đã chấp nhận bán:** cửa hàng đã chốt cam kết theo chính sách của kênh, cùng giá, số lượng và điều kiện thanh toán cụ thể.

Một cửa hàng có thể giữ hàng trước khi thanh toán, còn cửa hàng khác kiểm tra và chấp nhận ở bước khác. Không lấy một lựa chọn làm mặc định cho mọi doanh nghiệp. Dù chọn cách nào, đặc tả vẫn phải chỉ ra cửa quyết định có thẩm quyền và không cho hai cam kết cùng sử dụng một quyền hàng.

Phạm vi của bài là hàng vật lý có giới hạn, không cho bán âm và không nhận chờ bổ sung trong ca chính. “Sản phẩm cuối” được hiểu là **một đơn vị đủ điều kiện cho cả hai khách trong cùng bể nguồn**, không đơn thuần là số 1 ở đầu sản phẩm. Hàng đặt trước, hàng số hoặc kho riêng theo kênh cần chính sách khác, được tách ở các tình huống biên.

## 2. Chốt đúng phạm vi của chữ “cuối”

### 2.1. Một tên sản phẩm chưa đủ để xác định nguồn tranh chấp

Hai khách chỉ thực sự tranh cùng phần hàng nếu các nhu cầu của họ cùng có thể sử dụng một nguồn hữu hạn. Cần ghi ít nhất mã biến thể, đơn vị tính, nguồn cấp, tình trạng đủ điều kiện và thời điểm hiệu lực.

| Câu hỏi phân tích | Vì sao làm thay đổi kết luận? | Ví dụ |
| :--- | :--- | :--- |
| Có cùng biến thể bán không? | Hai màu hoặc kích thước có thể có sổ tồn khác nhau | Bình xanh và bình đỏ không mặc nhiên tranh cùng một chiếc |
| Một đơn vị bán tương ứng bao nhiêu đơn vị kho? | Bán hộp và bán lẻ có thể dùng chung cấu phần | Một hộp 6 chiếc cạnh tranh với 6 lượt mua lẻ |
| Kho được chọn là nguồn thật hay tên đại diện? | Hai kho ảo có thể cùng trỏ một kho vật lý | Website và sàn cùng sử dụng BT-500 ở kho A |
| Hàng có đủ chất lượng và quyền bán không? | Hàng cách ly không phải nguồn cho lời hứa mới | Có 2 chiếc vật lý nhưng 1 chiếc chờ kiểm tra |
| Có phần đã dành cho kênh hoặc khách khác không? | Tổng vật lý lớn hơn lượng được phép nhận đơn | Chiếc cuối của website không phải chiếc cuối toàn công ty |
| Cả hai địa chỉ có được phục vụ từ nguồn đó không? | Một phương án đủ lượng chưa chắc giao được | Kho A không giao pin đến vùng của Bình |
| Có cho mượn hạn mức hoặc đổi kho không? | Chính sách quyết định có nguồn thay hợp lệ không | Kênh đại lý có thể không được lấy phần riêng của website |

Nếu An và Bình chọn hai kho thật độc lập, mỗi kho có một chiếc đủ bán, việc cả hai cùng thành công không phải bán vượt tồn. Ngược lại, hai kênh có số đếm riêng bằng 1 nhưng cùng lấy một chiếc ở kho A vẫn cần một ranh giới bảo vệ chung hoặc cơ chế phân chia quyền không chồng lấn.

### 2.2. Tách vật lý, đủ bán, giữ chỗ và khả dụng

Trong mô hình ca chính, dùng các đại lượng sau cho `BT-500 / kho A / hàng đạt`:

| Ký hiệu | Ý nghĩa | Đầu ca |
| :--- | :--- | ---: |
| P | Số lượng vật lý trong kho | 1 |
| N | Phần vật lý không đủ điều kiện bán | 0 |
| G | Phần vật lý đủ điều kiện, G = P − N | 1 |
| R | Tổng quyền giữ hiệu lực trên phần đủ điều kiện, chưa xuất | 0 |
| A | Khả dụng cho nhu cầu mới, A = G − R | 1 |

Phân bổ kho hoặc lô dưới một quyền đã giữ là chi tiết của quyền đó, không phải một khoản trừ thêm. Nếu quyền tạm được chuyển thành quyền theo đơn, phải chốt cách thay thế hoặc tiếp nối để cùng một chiếc không bị tính hai lần trong R.

Công thức trên chỉ áp dụng khi G còn bao gồm lượng đã giữ. Nếu nguồn đầu vào là số ròng đã trừ giữ chỗ, không trừ R thêm lần nữa. Trước khi phân tích cạnh tranh, BA phải thống nhất hợp đồng số liệu với bên cung cấp nguồn; “cùng dùng phép trừ” không có nghĩa cùng dùng một ý nghĩa.

## 3. Tách các đối tượng để không chữa sai vấn đề

### 3.1. Danh tính lần mua khác danh tính khách và lần truyền

An có thể bấm lại vì chưa thấy phản hồi. Bình có thể mở hai tab. Mỗi lần truyền không phải một nhu cầu mới. Ngược lại, cùng một khách thật sự muốn mua thêm lần nữa thì đó là nhu cầu khác, phải kiểm tra nguồn hiện tại.

| Đối tượng | Câu hỏi mà nó trả lời | Điều không được suy ra |
| :--- | :--- | :--- |
| Lần xác nhận mua `PI-A` | An đã xác nhận mua bộ dữ kiện nào? | Không phải mọi lần gửi HTTP đều là một PI mới |
| Bản xác nhận `QA-v1` | Số lượng, giá, địa chỉ, ưu đãi nào được khách đồng ý? | Không được đổi nội dung dưới cùng danh tính rồi coi là gửi lại |
| Quyền giữ `H-A` | Nhu cầu nào đang có quyền trên lượng hàng nào? | Không chứng minh đã thu tiền hoặc đã xuất hàng |
| Quyết định chấp nhận `AC-A` | Cửa hàng đã nhận cam kết bán nào? | Không thay thế kết quả giao dịch tiền |
| Đơn đã chấp nhận `O-A` | Hồ sơ cam kết và thực hiện của lần mua đó là gì? | Số lượng mã đơn không tự chứng minh số tác động tồn |
| Khoản thu `PAY-A` | Có bao nhiêu tiền đã thực sự thu cho lần mua? | Trang quay lại thành công chưa chắc là bằng chứng thu |
| Nghĩa vụ hoàn `OB-B` | Cửa hàng còn phải trả lại bao nhiêu tiền, vì lý do gì? | Nghĩa vụ không đồng nghĩa tiền đã đến khách |
| Lần thử hoàn `RF-B-1` | Một lần thực hiện nghĩa vụ hoàn có kết quả gì? | Thất bại một lần thử không xóa nghĩa vụ |

### 3.2. Bốn trục trạng thái cần cùng tồn tại

Một yêu cầu có thể không được chấp nhận bán nhưng đã có tiền thu. Một đơn đã nhận có thể chưa xuất hàng. Sau khi trả một phần, lịch sử từng giao đủ không biến mất.

Không nên tạo một nhãn “thất bại” duy nhất rồi dùng nó cho đơn, quyền giữ, khoản thu và khoản hoàn. Tối thiểu phải phân biệt:

1. Kết quả lần xác nhận: đang xử lý, đã chấp nhận, bị từ chối hoặc chưa xác định.
2. Quyền hàng: chưa cấp, đang giữ, đã chuyển sang đơn, đã nhả, đã dùng để xuất.
3. Tiền: chưa khởi tạo, đang chờ, được phép thu, đã thu, hoàn đang xử lý hoặc đã hoàn.
4. Công việc vận hành: chờ chuẩn bị, đã xuất, đang giao, đã giao, nhận trả và kiểm tra.

Các trục phối hợp bằng điều kiện nghiệp vụ. Không dùng trạng thái một trục để tự điền sự thật của trục khác.

## 4. Chọn cửa phân xử và lời hứa cho người mua

### 4.1. Ba mô hình thường gặp

| Mô hình | Cửa tạo quyền hàng | Cửa chấp nhận bán | Điều cần nói rõ với khách |
| :--- | :--- | :--- | :--- |
| Giữ khi vào bước thanh toán | Nguồn xác nhận quyền tạm, có hạn | Sau khi đủ tiền và quyền còn hợp lệ theo chính sách | Giỏ không giữ hàng; bước thanh toán có hạn bảo vệ |
| Kiểm tra và chốt tại đặt hàng | Nguồn cấp quyền gắn với quyết định chấp nhận | Ngay cửa quyết định cuối, có thể trước thanh toán với COD | Bấm nút chỉ là yêu cầu; kết quả xác nhận mới là cam kết |
| Tiếp nhận rồi xác nhận sau | Giai đoạn tiếp nhận chưa bảo đảm; quyền có thể được cấp khi xử lý | Lúc cửa hàng chính thức xác nhận | Mã tiếp nhận không phải lời hứa chắc chắn có hàng |

Ca chính chọn mô hình thứ nhất. Cả hai được xem ảnh chụp và lập yêu cầu; chỉ người có quyền tạm còn hiệu lực cùng điều kiện tiền phù hợp mới được chấp nhận bán. Hạn giữ là **giả định của bài**, không phải thời hạn chuẩn bắt buộc của thương mại điện tử.

### 4.2. Nguồn có thẩm quyền phải đưa ra một kết quả có hiệu lực

Đặc tả cần yêu cầu rằng kiểm tra lượng và quyết định cấp quyền không thể bị hai yêu cầu cạnh tranh diễn giải thành hai lần cấp thành công cho cùng phần hàng. Đây là điều kiện nghiệp vụ cần bảo đảm, không phải yêu cầu BA tự chọn một công nghệ khóa cụ thể.

Có thể phát biểu đầu ra mong muốn:

- Mỗi quyết định cấp thành công chỉ ra nguồn, lượng, chủ thể nhu cầu, phiên bản và hạn hiệu lực.
- Tổng quyền hiệu lực cùng chiếm một phần nguồn không vượt lượng được bảo vệ cho bán.
- Kết quả không đủ hàng chỉ ra phạm vi thất bại, không giả tạo quyền bằng một ảnh chụp cũ.
- Khi phản hồi bị mất, có đường tra cứu đúng quyết định thay vì tự tạo một nhu cầu độc lập mới.
- Chuyển từ giữ tạm sang đơn và công việc hết hạn có cùng quy tắc phân xử; không vừa chấp nhận theo quyền đó vừa giải phóng nó cho người khác.

Không có yêu cầu mặc định rằng An thắng vì trang của An mở trước, vì đồng hồ An sớm hơn hoặc vì khách VIP. Nếu doanh nghiệp muốn ưu tiên, phải công bố điều kiện, cửa áp dụng và bằng chứng. Chính sách ưu tiên cũng không làm tăng số hàng.

### 4.3. Năm kết quả không nên gộp

| Kết quả đối với người mua | Ý nghĩa | Hành động phù hợp |
| :--- | :--- | :--- |
| Được giữ | Có quyền tạm được nguồn xác nhận | Cho tiếp tục theo hạn và điều kiện đã nêu |
| Không lấy được hàng | Nguồn xác nhận không cấp cho nhu cầu này | Không nhận bán chắc chắn; đề xuất lựa chọn khác |
| Đang xử lý | Chưa có kết quả cuối được công bố | Tra cứu cùng danh tính, không hứa thất bại hay thành công |
| Chưa xác định | Có khả năng tác động đã xảy ra nhưng thiếu bằng chứng kết luận | Giữ hồ sơ đối chiếu, tránh thực hiện thêm tác động độc lập |
| Đã được nhận bán | Cửa chấp nhận đã chốt đủ điều kiện | Lưu đơn và bản cam kết; tiếp tục vòng đời thực hiện |

“Không nhận được phản hồi” không thuộc nhóm “không lấy được hàng”. Đây là khác biệt quan trọng nhất khi thử cạnh tranh kèm mạng chập chờn.

## 5. Bất biến dùng để kiểm tra mọi nhánh

### 5.1. Bảo toàn quyền hàng

Với một chiếc đủ bán trong cùng bể, ở một thời điểm không được có hai quyền độc lập đều cho phép dùng toàn chiếc đó. Trong ca không bán âm:

```text
G = 1
R_An + R_Binh + R_cac_nhu_cau_khac <= 1
A = G - R >= 0
```

Không chỉ kiểm tra số dư cuối. Nếu hệ thống từng cấp hai quyền rồi hủy một quyền sau đó, số dư cuối có thể trở về đúng nhưng đã tồn tại một lời hứa hoặc một khoản thu không được bảo vệ. Nhật ký quyết định phải chứng minh không có khoảng hiệu lực chồng lấn sai.

Khi nguồn mất thực tế do hỏng hoặc kiểm kê, có thể phát hiện lượng đã cam kết lớn hơn phần còn đủ bán. Không ép A về số đẹp để che vấn đề. Chặn cấp mới trên phạm vi ảnh hưởng, giữ nghĩa vụ đã nhận và mở xử lý thiếu bảo đảm. Đó là ngoại lệ nguồn, không phải giấy phép tiếp tục nhận bán vượt mức.

### 5.2. Bảo toàn tác động của một lần mua

```text
Cùng PI + cùng bản xác nhận:
- Không tạo thêm đơn đã chấp nhận.
- Không cấp thêm quyền giữ độc lập cho cùng phần nhu cầu.
- Không trừ lượt ưu đãi lần nữa.
- Không khởi tạo thêm khoản thu độc lập chỉ vì bản truyền lặp.
```

Mỗi sổ phải kiểm riêng. Một mã đơn nhưng hai quyền giữ vẫn là lỗi. Một quyền giữ nhưng mã giảm bị trừ hai lượt cũng là lỗi.

Cùng khách không tự động nghĩa là cùng lần mua: hai nhu cầu thật khác nhau phải tranh nguồn theo điều kiện hiện tại, ngay cả khi nội dung giỏ giống nhau. Ngược lại, hai mã PI khác nhau do một lỗi giao diện tạo ra cũng không đủ để chứng minh khách đã chủ động đồng ý mua hai lần; cần chính sách và bằng chứng xác nhận phù hợp.

### 5.3. Bảo toàn tiền và nghĩa vụ

Với mỗi nguồn thu thành công:

```text
Tổng hoàn thành công + hoàn đang giữ hạn mức <= khoản thu gốc đủ điều kiện hoàn
Thu ròng thực tế = thu thành công - hoàn thành công
```

Trong ca này không có tranh chấp thu hồi hay điều chỉnh nguồn tiền khác. Vế phải là tổng gốc làm trần, chưa trừ lại các khoản hoàn ở vế trái. Nếu tính dư địa cho lệnh mới thì lấy trần đó trừ hoàn thành công và hoàn đang giữ hạn mức; không so tổng đã hoàn với một số ròng đã trừ cùng khoản hoàn lần nữa.

Giới hạn tiền theo khoản thu không thay cho quyền hoàn nghiệp vụ. Bên bị từ chối bán nhưng đã bị thu có nghĩa vụ hoàn theo nguyên nhân đó; bên được giao rồi trả một phần có quyền hoàn theo lượng và phân bổ đã chốt.

Hoàn đang chờ không phải tiền đã hoàn. Gửi lại việc thực hiện cùng nghĩa vụ không được tạo thêm tổng tiền hoàn. Các trạng thái chưa rõ phải giữ hạn mức phù hợp để không cấp hai lệnh cùng tiêu dùng một quyền tiền.

### 5.4. Tồn, ưu đãi và tiền không tự hoàn tác cùng nhau

- Nhả quyền chưa xuất không làm tăng P vì hàng chưa rời kho.
- Hủy đơn sau khi đã xuất không được dùng luồng nhả giữ để tạo thêm tồn bán.
- Hoàn tiền không xác nhận hàng đã quay về, càng không xác nhận hàng trả đạt chất lượng.
- Trả lại lượt mã phụ thuộc chính sách và trạng thái quyền ưu đãi; không suy từ khoản hoàn thành công.
- Thu tiền muộn không tước quyền hàng đã cấp hợp lệ cho khách khác.

Đây là các bất biến liên miền cần có trong tiêu chí nghiệm thu, không phải những chi tiết chỉ bộ phận kỹ thuật quan tâm.

## 6. Luồng quyết định cho hai yêu cầu cạnh tranh

### 6.1. Trước khi tranh hàng

BA cần xác định bản xác nhận nào khách đã đồng ý, giá nào còn hiệu lực và sự kiện nào tạo danh tính lần mua. Nếu giá hoặc điều kiện ưu đãi đổi trước khi chấp nhận, không âm thầm dùng một tổng tiền mới dưới sự đồng ý cũ.

Trình tự tham chiếu của ca chính:

1. Ghi nhận `PI` và bản xác nhận đã đồng ý; kiểm tra quyền chủ thể và dữ kiện bắt buộc.
2. Nhận diện bản gửi lại trước khi yêu cầu thêm tác động mới.
3. Xin quyền hàng từ nguồn theo đầy đủ dòng và phạm vi.
4. Xin quyền ưu đãi theo chính sách, không chỉ tính một giá giảm trên màn hình.
5. Nếu không đủ một điều kiện bắt buộc, giải quyết các quyền đã cấp theo chính sách bù có bằng chứng.
6. Nếu đủ và quyền còn hiệu lực, thực hiện luồng thanh toán được chấp thuận.
7. Cửa chấp nhận chốt phiên bản và điều kiện cuối; chuyển quyền hàng/ưu đãi theo cùng lần mua.
8. Trả hoặc cho tra cứu kết quả nhất quán; gửi thông báo phản ánh đúng sự thật đã chốt.

Đây là luồng minh họa. Doanh nghiệp có thể đổi thứ tự, nhưng phải phân tích phần đã xảy ra khi bước sau thất bại. Không chọn thứ tự bằng cảm giác rồi bỏ qua nghĩa vụ bù.

### 6.2. Khi cùng tới cửa nguồn

Có thể mô tả bằng bảng quyết định thay vì khẳng định “hệ thống xử lý tuần tự” chung chung:

| Tình trạng tại cửa quyết định | Kết quả An | Kết quả Bình | Điều phải được chứng minh |
| :--- | :--- | :--- | :--- |
| An được cấp trước và quyền hiệu lực | Được giữ 1 | Không được cấp cùng chiếc | Có đúng một quyền thắng, A = 0 |
| Bình được cấp trước và quyền hiệu lực | Không được cấp cùng chiếc | Được giữ 1 | Không ưu tiên ngầm theo tên khách |
| Một bản là gửi lại của quyết định đã cấp | Phát lại quyền của cùng nhu cầu | Xử lý nhu cầu còn lại theo nguồn | Bản lặp không thành người tranh thứ ba |
| Phản hồi cấp cho An bị mất | Chưa biết từ phía An | Không được lấy quyền đã cấp cho An | Đối chiếu được `PI-A → H-A`, không suy cấp thất bại |
| Quyền An hết hạn có hiệu lực trước cấp cho Bình | Quyền cũ không còn dùng để nhận bán | Có thể được cấp theo nguồn hiện tại | Không có khoảng hiệu lực chồng lấn |
| Quyền đã chuyển sang đơn trước công việc hết hạn cũ | Giữ quyền theo đơn | Không được cấp cùng chiếc | Công việc cũ không nhả quyền mới |

Kết quả thắng không nhất thiết phải cùng một người trong mọi lần chạy kiểm thử nếu chính sách không yêu cầu thứ tự đó. Điều bắt buộc là không quá một người có quyền hiệu lực trên cùng chiếc và kết quả của từng người giải thích được bằng bằng chứng.

### 6.3. Sơ đồ cửa quyết định và các nhánh phải bảo vệ

Sơ đồ dùng mô hình giữ trước thanh toán của ca chính. Nút phân xử nhận mọi nhu cầu tranh cùng nguồn; nhánh gửi lại phải trở về quyết định đã có trước khi xin thêm tác động. Mỗi người vẫn có hồ sơ riêng khi kết quả hàng và tiền khác nhau.

```mermaid
flowchart TD
    A["Nhận lần xác nhận mua và phiên dữ kiện"] --> B{"Phân loại danh tính và dữ kiện"}
    B -- "Đã có, cùng dữ kiện" --> C["Tra quyết định gốc, không tạo thêm tác động"]
    B -- "Đã có, dữ kiện khác" --> P["Báo không khớp, không sửa quyền ngầm"]
    B -- "Nhu cầu mới hợp lệ" --> D["Xác định cùng bể nguồn và điều kiện bán"]
    D --> E{"Nguồn cấp được quyền cuối không chồng lấn?"}
    E -- "Không" --> F["Không nhận bán, tách xử lý tiền nếu phát sinh"]
    E -- "Có" --> G["Giữ quyền hàng theo nguồn, phiên bản và hạn"]
    G --> H["Kiểm tra quyền ưu đãi và bằng chứng tiền"]
    H --> I{"Cửa chấp nhận còn đủ điều kiện?"}
    I -- "Có" --> J["Chốt đơn và tiếp nối quyền, không trừ chồng"]
    I -- "Không" --> F
    I -- "Chưa rõ" --> K["Đối chiếu, chặn tác động độc lập đang tranh"]
    F --> L{"Đã có khoản thu thành công?"}
    L -- "Có" --> M["Một nghĩa vụ hoàn và hạn mức theo nguồn thu"]
    L -- "Không" --> N["Kết quả không nhận bán, không tạo hoàn giả"]
    C --> O["Trả kết quả có căn cứ và tình hình hiện tại tách biệt"]
    P --> O
    J --> O
    K --> O
    M --> O
    N --> O
```

Điểm kiểm chứng là E và I phải có kết quả có thẩm quyền, không phải chỉ có một màn hình đi qua các hộp. Tác vụ hết hạn không được nhả quyền đã tiếp nối ở J; hoàn tiền ở M không tự tăng tồn.

## 7. Ví dụ hoàn chỉnh: An thắng quyền hàng, Bình có khoản thu đến muộn

### 7.1. Dữ kiện đầu vào và chính sách ca

Toàn bộ dữ kiện dưới đây là giả định học tập, không dùng thông tin cá nhân thật.

- `BT-500`: một bình đủ bán ở kho A, không có nguồn thay, không cho đặt trước hay nợ hàng.
- `AT-M`: mười áo đủ bán cùng kho; không có người mua khác trong ca.
- An xác nhận `PI-A / QA-v1`: 2 áo, giá 300.000 đồng/áo; 1 bình, giá 200.000 đồng; giảm cấp đơn 80.000 đồng; phí giao 30.000 đồng.
- Điều kiện mã của An được thỏa ở bản đầy đủ. Phân bổ giảm đã chốt: dòng áo 60.000 đồng, dòng bình 20.000 đồng. Mỗi áo thực trả 270.000 đồng, bình thực trả 180.000 đồng.
- Tổng của An là `600.000 + 200.000 − 80.000 + 30.000 = 750.000 đồng`.
- Bình xác nhận `PI-B / QB-v1`: 1 bình giá 200.000 đồng, phí giao 20.000 đồng, không mã, tổng 220.000 đồng.
- Quyền giữ tạm có hạn 10 phút tính từ lúc nguồn cấp theo đồng hồ của nguồn. Không gia hạn trong ca. Đây là giả định chính sách, không phải thời hạn của cổng thanh toán.
- Chấp nhận bán trả trước cần quyền hàng còn hiệu lực, quyền ưu đãi phù hợp nếu có và bằng chứng đã thu tiền theo bản xác nhận.
- Ca không chấp nhận đơn một phần. Không giữ được bình thì không tự nhận riêng áo của An, không đổi tổng và thu tiền mà thiếu sự đồng ý.
- Khi không chấp nhận bán mà đã thu, phải xử lý hoàn về nguồn phù hợp. Không tự chuyển khoản thu sang một lần mua khác.

Giỏ, quyền hàng, ưu đãi và tiền của hai người là hai hồ sơ độc lập. Tổng 750.000 của An và 220.000 của Bình không phải hai lần thu cho cùng một đơn.

### 7.2. Trình tự bằng chứng của ca chính

| Mốc | Bằng chứng được xác nhận | Hệ quả hàng | Hệ quả cam kết và tiền |
| :--- | :--- | :--- | :--- |
| M0 | Cả hai đọc ảnh chụp BT-500 khả dụng 1 | Chưa có quyền nào | Chưa ai được nhận bán chỉ vì nhìn thấy số 1 |
| M1 | Nguồn nhận hai nhu cầu khác nhau; cấp `H-A` cho bình và `H-A-APPAREL` cho hai áo của PI-A | Bình R = 1, A = 0; áo R = 2, A = 8 | An được giữ đủ phương án, chưa mặc nhiên đã có đơn được chấp nhận |
| M2 | PI-B nhận kết quả không cấp bình vì nguồn đã được bảo vệ | Không tạo H-B; không trừ thêm bình | PI-B không được chấp nhận bán |
| M3 | `V-A` dành đúng một lượt mã cho PI-A | Không đổi số lượng vật lý | Quyền ưu đãi gắn QA-v1, chưa tính thêm lượt vì bản gửi lại |
| M4 | Khoản `PAY-A` thành công 750.000; cả hai quyền hàng và V-A còn phù hợp | Chưa xuất, P bình vẫn 1 | Đủ điều kiện vào cửa chấp nhận |
| M5 | `AC-A` chấp nhận O-A theo QA-v1; hai quyền hàng chuyển sang quyền theo đơn | Bình vẫn chỉ bị chiếm 1, hai áo vẫn chỉ bị chiếm 2, không trừ chồng | O-A giữ nguyên tổng gốc 750.000 và phân bổ |
| M6 | An gửi lại cùng PI-A/QA-v1 vì mất phản hồi M5 | Không giữ thêm bình hoặc áo | Trả lại O-A; không thu lại, không trừ mã lại |
| M7 | Nhận bằng chứng `PAY-B` đã thu 220.000 từ luồng thanh toán cũ của PI-B | Không cấp quyền của An cho Bình | Ghi tiền thật; mở nghĩa vụ OB-B = 220.000; không tạo đơn đã nhận |
| M8 | `RF-B-1` đang xử lý hoàn nghĩa vụ OB-B | Không đổi tồn | Chưa báo Bình đã nhận lại tiền; giữ hạn mức hoàn 220.000 |
| M9 | RF-B-1 thành công; thông báo thành công bị gửi lặp | Không đổi tồn | Tổng hoàn Bình vẫn 220.000; thu ròng hồ sơ Bình bằng 0 |
| M10 | O-A được xuất theo hai kiện, dùng đúng quyền hàng | Bình P = 0, R = 0, A = 0 | Giữ lịch sử O-A và tiền đã thu; việc giao không tạo khoản thu mới |

M7 là nhánh ngoại lệ có chủ ý. Luồng bình thường nên ngăn khởi tạo thu khi không có điều kiện cần. Tuy vậy, một phiên thanh toán đã tồn tại hoặc kết quả đến muộn vẫn có thể đưa tiền thật vào hồ sơ. Nghiệm thu cần xử lý được sự thật đó thay vì trả lời “không thể xảy ra”.

### 7.3. Sổ lượng cho sản phẩm cuối

| Sau mốc | P bình | G bình | Quyền hiệu lực thuộc An | Quyền hiệu lực thuộc Bình | A bình |
| :--- | ---: | ---: | ---: | ---: | ---: |
| M0 | 1 | 1 | 0 | 0 | 1 |
| M1 | 1 | 1 | 1 | 0 | 0 |
| M2 | 1 | 1 | 1 | 0 | 0 |
| M5 | 1 | 1 | 1 | 0 | 0 |
| M6 | 1 | 1 | 1 | 0 | 0 |
| M7–M9 | 1 | 1 | 1 | 0 | 0 |
| M10 | 0 | 0 | 0 | 0 | 0 |

H-A chuyển loại ở M5 không làm tổng quyền bình thành 2. Sau M10, quyền đã được dùng để xuất là lịch sử, không tiếp tục nằm trong R hiện tại. Không được vừa giữ R = 1 vừa giảm G xuống 0 rồi báo tồn âm giả.

Sổ áo tương tự: ban đầu P = 10, R = 0, A = 10; khi giữ hai áo thì R = 2, A = 8; khi xuất cả hai thì P = 8, R = 0, A = 8. Tách làm hai kiện không tự giữ lại hai áo lần nữa.

### 7.4. Bàn giao kết quả cho từng người

| Người xem | Điều được khẳng định | Điều chưa được khẳng định hoặc không được tiết lộ |
| :--- | :--- | :--- |
| An trước M5 | Đang có quyền giữ theo hạn được nguồn xác nhận | Chưa nói đơn đã được nhận bán nếu cửa chấp nhận chưa chốt |
| An sau M5 | O-A đã được chấp nhận, tổng gốc 750.000 | Không nói mọi kiện đã giao hoặc mọi nghĩa vụ tương lai đã xong |
| Bình sau M2 | Không lấy được sản phẩm trong lần xác nhận này | Không nêu tên, địa chỉ hoặc chi tiết đơn An |
| Bình sau M7–M8 | Đã ghi nhận khoản thu 220.000 và đang xử lý hoàn do không nhận bán | Không dùng “đã hoàn tiền” khi mới gửi lệnh |
| Bình sau M9 | Khoản hoàn 220.000 đã thành công theo nguồn xác nhận | Không hứa thời điểm ngân hàng hiển thị nếu chưa có căn cứ |
| Nhân viên vận hành | Quyền hàng, phiên bản, quyết định và công việc cần xử lý | Không được tự nhận bán cho Bình chỉ để màn hình hết cảnh báo |

Có thể nói với Bình “Sản phẩm vừa hết trong quá trình xác nhận”. Câu này không che giấu trạng thái tiền: nếu đã thu, cùng hồ sơ phải có thông tin thu/hoàn chính xác theo bằng chứng.

### 7.5. Hậu mãi của người thắng không được làm lại cuộc tranh hàng

Sau khi nhận đủ, An trả một áo đủ điều kiện. Chính sách ca giữ phân bổ đã chốt, không xét lại điều kiện mã cho phần giữ và không hoàn phí giao. Quyền hoàn là 270.000 đồng, không phải 300.000 đồng.

```text
Thu O-A                         750.000
Hoàn một áo                     270.000
Thu ròng sau hoàn thành công     480.000
Phần An giữ: áo 270.000 + bình 180.000 + phí 30.000 = 480.000
```

Việc trả áo không tạo một chiếc bình mới. Nếu áo trả đạt chất lượng, số áo đủ bán có thể tăng theo chứng từ kiểm tra/nhập lại; nếu áo trả hỏng, tiền hoàn theo chính sách vẫn có thể đúng nhưng áo không được bán lại.

Hai khoản hoàn `270.000 cho An` và `220.000 cho Bình` có nguồn thu, lý do và quyền khác nhau. Không đối trừ chúng trên một con số cấp sản phẩm hay gộp chúng vào cùng nghĩa vụ.

### 7.6. Bản bàn giao và lý do chọn thiết kế

Bộ đầu ra của ca phải đủ để người khác kiểm lại mà không đoán từ lời kể:

| Phạm vi bàn giao | Kết quả chốt của ca | Bằng chứng nghiệm thu |
| :--- | :--- | :--- |
| Hai lần xác nhận | PI-A/QA-v1 được nhận bán thành O-A; PI-B/QB-v1 không được nhận bán | AC-A, kết quả từ chối của PI-B, quan hệ bản truyền lặp với quyết định gốc |
| Bình cuối | H-A bảo vệ 1 đến lúc được dùng để xuất; không tồn tại H-B hiệu lực trên cùng chiếc | Sổ M0–M10, nguồn BT-500/kho A và các khoảng hiệu lực |
| Hai áo và ưu đãi An | H-A-APPAREL bảo vệ 2, V-A dùng đúng một lượt; giảm áo/bình 60.000/20.000 | Quyền nguồn, QA-v1, phân bổ và chứng từ xuất của hai kiện |
| Tiền Bình | PAY-B thu 220.000; OB-B hoàn 220.000, RF-B-1 thành công; ròng 0 | Một nguồn thu, một nghĩa vụ, kết quả lần thử cùng tham chiếu qua bản tin lặp |
| Hậu mãi An | Thu 750.000, hoàn một áo 270.000, ròng 480.000 | Dòng và lượng trả, phân bổ gốc, nghĩa vụ và giao dịch hoàn riêng của An |
| Hàng trả | Áo chỉ vào nguồn bán lại sau chứng từ nhận và chất lượng đạt; bình không tự xuất hiện lại | Nguồn nhận trả, kết quả chất lượng và biến động vật lý riêng với tiền |

Bốn lựa chọn thiết kế cần giải thích khi bàn giao:

1. **Bảo vệ chung tại bể nguồn:** An và Bình dùng cùng chiếc dù nhìn qua hai màn hình, nên phải đối chiếu quyền cùng nguồn thay vì chỉ đếm mã đơn của từng kênh. Cách này ngăn hai lời hứa cùng hiệu lực, không chỉ sửa số dư sau sự cố.
2. **Giữ danh tính lần xác nhận xuyên suốt:** PI-A nối H-A, V-A, PAY-A và O-A; lần truyền lặp tra quyết định gốc. Nhờ vậy mất phản hồi không cấp lại hàng, trừ thêm lượt mã hay thu lại tiền.
3. **Tiếp nối quyền tại cửa nhận bán:** M5 giữ tổng chiếm bình là 1, không vừa giữ tạm vừa trừ một quyền đơn mới. Mã quyền hoặc loại bản ghi có thể khác theo thiết kế, nhưng tác vụ hết hạn cũ phải nhận ra quyền đã được xử lý.
4. **Tách nghĩa vụ hàng và tiền theo từng người:** Bình không có hàng nhưng vẫn có khoản thu thật; An được giao rồi có quyền trả một phần. Tách hồ sơ giúp hoàn đúng 220.000 và 270.000 về đúng nguồn, không biến việc hoàn tiền thành cơ chế nhả hàng hoặc ngược lại.

Nhánh ngoại lệ M7–M9 vẫn thuộc ca chính: Bình đã bị từ chối nhưng tiền tới muộn. Nếu RF-B-1 mất phản hồi, giữ OB-B và hạn mức 220.000 trong trạng thái cần đối chiếu, không đánh dấu đã hoàn và không mở khoản hoàn độc lập. Chỉ khi nguồn xác nhận kết quả cuối mới chốt ròng 0 hoặc lập lần xử lý thay thế phù hợp. Trong thời gian đó H-A không bị tước và O-A không bị nhận lại từ đầu.

## 8. Hết hạn, gửi lại và kết quả chưa rõ

### 8.1. Hết hạn cạnh tranh với chấp nhận

Giả sử H-A sắp hết hiệu lực đúng lúc PAY-A được xác nhận. Phải có một kết quả cuối cho quyền liên quan:

| Nhánh độc lập | Quyết định hiệu lực | Hệ quả với An | Hệ quả với Bình |
| :--- | :--- | :--- | :--- |
| Chấp nhận thắng | H-A được chuyển sang quyền O-A trước hết hạn có hiệu lực | O-A được nhận nếu đủ điều kiện tiền và ưu đãi | Không được lấy chiếc đã thuộc cam kết O-A |
| Hết hạn thắng | H-A không còn quyền cho cửa chấp nhận; chiếc được giải phóng | Không nhận bán dựa vào H-A cũ; xử lý tiền nếu đã thu | Có thể xin quyền mới theo nguồn và điều kiện hiện tại |
| Kết quả chưa rõ | Chưa đủ bằng chứng chọn nhánh | Chưa tự thu lại, chưa tự nhận bán hoặc tự coi nhả thành công | Không tạo cam kết dựa trên giả định quyền A đã mất |

Không yêu cầu cả hai nhánh đầu cùng xảy ra trong một ca. Khi kiểm thử, dựng các tiền đề khác nhau để chứng minh mỗi nhánh hợp lệ và các trạng thái không thể đồng thời cùng hiệu lực cho một chiếc.

Nếu chính sách cho phép thử cấp quyền mới cho An sau hết hạn, đó là quyết định mới trên nguồn hiện tại. Khi Bình đã có quyền hợp lệ, việc thu muộn của An không được cướp lại chiếc. Nếu giá hoặc phương án đổi, cần sự đồng ý mới theo phạm vi thay đổi.

### 8.2. Gửi lại cùng nội dung khác gửi lại giỏ đã đổi

| Bản gửi lại | Xử lý mong muốn |
| :--- | :--- |
| PI-A + đúng QA-v1, O-A đã chấp nhận | Trả lại kết quả O-A và cho xem tình hình hiện tại được phân biệt rõ |
| PI-A + đúng QA-v1, cấp quyền đã xong nhưng mất phản hồi | Tra đúng H-A, không cấp một quyền độc lập thứ hai |
| PI-A + QA-v2 đổi bình thành hai chiếc | Báo không khớp; không sửa ngầm O-A/H-A; hướng sang luồng thay đổi hoặc xác nhận mới |
| PI mới, khách chủ động mua thêm bình | Kiểm tra nguồn hiện tại; cùng nội dung không tạo ưu tiên hoặc quyền sao chép |
| PI-A đã có kết quả từ chối cuối | Phát lại kết quả theo hợp đồng; không âm thầm biến lần gửi lại thành một lần mua khác |

Thời hạn lưu phản hồi chống lặp không phải thời hạn quyền giữ. Hết bản phản hồi đầy đủ cũng không có nghĩa một lần mua cũ tự biến thành ý định mới. Cần có đường tra cứu hoặc dấu vết đủ để phục hồi mà không tạo thêm tác động.

### 8.3. Mất kết nối sau một tác động không cho phép đoán

Một hồ sơ “chưa rõ” cần lưu đối tượng đã tác động, nguồn cần hỏi, người chịu trách nhiệm và ràng buộc tạm thời. Ví dụ:

- Nguồn chưa trả kết quả cấp H-A: tra cứu PI-A tại nguồn, không tạo PI-X chỉ để thử lại.
- Cửa chấp nhận chưa trả kết quả O-A: tra quyết định chấp nhận, không gửi email rằng đơn thất bại nếu chưa xác minh.
- Hoàn Bình chưa có kết quả cuối: tra RF-B-1, không mở RF-B-2 độc lập trên cùng 220.000 khi RF-B-1 còn chiếm hạn mức.

“Đối chiếu thủ công” chỉ là phương án có nghĩa nếu chỉ ra đúng hồ sơ, nguồn bằng chứng và hành động bị chặn. Không dùng nó như một ô chứa mọi trường hợp chưa phân tích.

## 9. Những biến thể làm thay đổi phương án

### 9.1. Người thắng hủy trước xuất, người thua quay lại mua

Nếu An được nhận bán rồi hủy bình hợp lệ trước xuất, phải nhả đúng quyền chưa dùng theo quyết định hủy. Sau khi nguồn xác nhận chiếc đã khả dụng, Bình có thể tạo một lần mua mới và được nhận bán.

Khi đó lịch sử có thể có hai đơn từng được chấp nhận ở hai thời điểm khác nhau. Điều này không tự mâu thuẫn với một chiếc ban đầu. Điều phải bảo vệ là **không có hai cam kết còn nghĩa vụ giao cùng chiếm một chiếc**, và việc chuyển quyền có căn cứ rõ. Đếm “toàn bộ lịch sử chỉ có một mã đơn” sẽ chặn sai các giao dịch hợp lệ sau hủy.

Khoản hoàn An có thể chưa hoàn thành trong khi hàng chưa xuất đã được nhả và bán tiếp, nếu chính sách cho phép. Phải giữ nghĩa vụ tiền còn mở, không đồng nhất hoàn tiền xong với thời điểm hàng trở lại khả dụng.

### 9.2. COD không dùng bằng chứng thu tiền trả trước

Với COD, cửa chấp nhận có thể cần quyền hàng và điều kiện COD được duyệt thay vì yêu cầu đã thu. Người thắng được nhận bán theo chính sách COD, người thua không được cấp cùng hàng. Khi chưa thu, từ chối bán cho người thua không tạo khoản hoàn giả.

Nếu cổng hiển thị `payment pending`, điều đó không làm COD trở thành trả trước. Ngược lại, giao thành công chưa đủ chứng minh bên vận chuyển đã thu và chuyển đủ tiền. Kiểm tra trạng thái tiền phải dựa vào nguồn xác nhận tương ứng.

### 9.3. Được mua một phần khi thiếu sản phẩm cuối

Nếu An không giữ được bình nhưng vẫn có áo, cần hỏi chính sách có cho đề xuất mua phần còn lại không. Một phương án hợp lệ phải tính lại điều kiện mã, phân bổ, phí, cam kết giao và cho khách chấp nhận trước khi chốt.

Không dùng tổng đầy đủ 750.000 để thu khi chỉ còn áo. Cũng không mặc nhiên giữ mức giảm 60.000 của dòng áo nếu quyền mã ở phương án mới không còn đủ điều kiện. Sau khi một phương án mới đã được chấp nhận, chính sách hậu mãi của phiên đó lại cần được giữ ổn định theo cam kết.

### 9.4. Bán combo và hai mã dùng chung cấu phần

Một khách mua bình lẻ, khách kia mua bộ quà có bình. Nếu bộ cần cùng chiếc BT-500, cấp quyền cho bộ phải bảo vệ cấu phần đó. Hai mã bán khác nhau không chứng minh hai nguồn độc lập.

Ngoài bình còn có cấu phần thiếu khác, không nên giữ bình vô thời hạn cho một bộ không thể hoàn thành. Chính sách bộ đủ mới nhận, nhận từng phần hay thay quà phải rõ; phần đã giữ được xử lý theo bằng chứng và hạn tương ứng.

### 9.5. Sai lệch kho hoặc chất lượng sau chấp nhận

Nguồn chỉ có một chiếc nhưng kiểm tra thấy nứt sau khi đã nhận đơn An. Không phải Bình giành được hàng, cũng không phải An tự hết quyền vì dữ liệu kho được sửa. Cần ghi thiếu bảo đảm của cam kết An, chặn bán mới và đưa ra nguồn thay, chờ hàng có chấp thuận hoặc hủy/hoàn theo chính sách.

Nếu phát hiện một chiếc thứ hai thực sự đủ bán, phải có chứng từ điều chỉnh được phép trước khi nhận thêm. Không sửa số tồn chỉ để hai đơn cùng “xanh”.

### 9.6. Công bằng và chống giữ hàng không mua

Giới hạn số lượng theo khách, giới hạn lượt giữ, tuổi giữ tối đa hoặc cơ chế hàng đợi là chính sách riêng. Mục tiêu có thể là ngăn một người mở nhiều phiên chiếm quyền cuối, nhưng không nên suy cùng địa chỉ IP là cùng người mua.

Đặc tả cần nêu căn cứ nhận diện được phép, phạm vi áp dụng, cách giải thích và đường hỗ trợ khi từ chối nhầm. Dù có ưu tiên hay hàng đợi, chỉ hiển thị “đã giữ” khi nguồn đã cấp quyền đúng chính sách. Vị trí trong hàng đợi không tự là quyền sở hữu chiếc.

## 10. Thông tin bàn giao cho sản phẩm, vận hành và đối soát

### 10.1. Bộ câu hỏi phải trả lời từ hồ sơ

| Góc nhìn | Câu hỏi tối thiểu | Bằng chứng hoặc quan hệ cần có |
| :--- | :--- | :--- |
| Lần mua | Đây là bản truyền lặp hay ý định mới? | PI, chủ thể, dấu hiệu phiên bản nội dung, quan hệ với quyết định gốc |
| Nguồn hàng | Ai giữ chiếc cuối, từ khi nào và đến đâu? | Quyền, đoạn số lượng, nguồn, trạng thái, hạn, phiên bản |
| Chấp nhận | Vì sao một bên nhận bán và bên kia không? | Căn cứ nguồn cùng quyền/tiền/ưu đãi tại cửa quyết định |
| Ưu đãi | Có trừ lượt hai lần vì gửi lại không? | Quyền mã, lần xác nhận và bản chốt phân bổ |
| Tiền | Có thu dù không nhận bán không? | Khoản thu, nguồn, PI, nghĩa vụ hoàn và trạng thái thực hiện |
| Thực hiện | Quyền nào được dùng cho lần xuất nào? | Dòng đơn, quyền, phân bổ và chứng từ xuất không trùng |
| Hỗ trợ | Việc nào chưa rõ, ai chịu trách nhiệm? | Mã hồ sơ ngoại lệ, bằng chứng còn thiếu, hành động tiếp theo |

Không cần phát tán toàn bộ nhật ký cho mọi vai trò. Người mua chỉ được xem hồ sơ của mình; nhân viên cần quyền theo nhiệm vụ; dữ liệu thanh toán phải giới hạn, không chứa số thẻ đầy đủ hoặc thông tin đăng nhập.

### 10.2. Mẫu bản ghi quyết định nghiệp vụ

Mẫu dưới đây là hình thức trao đổi yêu cầu, không phải thiết kế cơ sở dữ liệu hay giao thức bắt buộc:

```json
{
  "purchase_intent": "PI-A",
  "confirmation_version": "QA-v1",
  "decision": "accepted",
  "order_reference": "O-A",
  "stock_evidence": [
    {"right": "H-A", "item": "BT-500", "source": "A", "quantity": 1, "role": "order_commitment"},
    {"right": "H-A-APPAREL", "item": "AT-M", "source": "A", "quantity": 2, "role": "order_commitment"}
  ],
  "promotion_right": "V-A",
  "accepted_amount_vnd": 750000,
  "successful_charge": "PAY-A",
  "result_replay": "same_purchase_same_confirmation",
  "current_order_state_is_separate": true
}
```

Bản ghi thất bại của Bình không được tự có `order_reference = O-A` hay sao chép quyền H-A. Nó cần liên kết PI-B với kết quả không nhận bán và PAY-B/OB-B khi tiền đã phát sinh. Trạng thái hiện tại có thể bổ sung cho phản hồi gốc nhưng phải được gắn nhãn để người đọc không hiểu rằng quyết định ban đầu đã bị viết lại.

### 10.3. Các chỉ số giúp phát hiện lỗi nhưng không thay bằng chứng

Có thể theo dõi số lần từ chối vì hết hàng ở cửa chốt, khoản thu không gắn đơn đã chấp nhận, hồ sơ chưa rõ kéo dài, quyền hết hạn chưa được giải quyết và chênh lệch giữa quyền cấp với lượng xuất.

Tỷ lệ này tăng là tín hiệu cần điều tra, không tự chứng minh lỗi bán vượt. Một chương trình đông khách có thể hợp lệ tạo nhiều người không lấy được hàng. Ngược lại, tỷ lệ khiếu nại bằng 0 không chứng minh từng sổ đã đúng. Nghiệm thu vẫn phải đối chiếu các đối tượng và bất biến cụ thể.

## 11. Tiêu chí nghiệm thu theo tình huống

Các tiêu chí dưới đây áp dụng mô hình không bán âm, không nhận chờ của ca chính. Ca đổi chính sách phải khai báo lại tiền đề, không sửa kết quả mong đợi sau khi đã chạy để hợp thức hóa lỗi.

| # | Cho trước | Khi | Thì |
| ---: | :--- | :--- | :--- |
| 1 | BT-500 có G = 1, R = 0; hai PI độc lập đủ điều kiện | Hai yêu cầu xin quyền cùng tranh nguồn | Tối đa một quyền độc lập hiệu lực được cấp cho chiếc; nguồn không có A âm |
| 2 | H-A đã được cấp nhưng phản hồi bị mất | PI-A/QA-v1 được gửi lại | Trả đúng H-A hoặc trạng thái đối chiếu tương ứng, không tăng R |
| 3 | H-A còn hiệu lực | PI-B xin cùng chiếc | Không cấp H-B trên cùng phần nguồn; không lộ hồ sơ An |
| 4 | Cả hai màn hình cùng hiển thị còn 1 từ trước | Bình nhận kết quả không giữ được | Màn hình giải thích không nhận bán, không coi ảnh chụp cũ là bằng chứng thắng |
| 5 | H-A, H-A-APPAREL và V-A hợp lệ, PAY-A thành công đúng số | Cửa chấp nhận chốt O-A | Lưu QA-v1, tổng 750.000, phân bổ 60.000/20.000; quyền không bị trừ chồng khi chuyển loại |
| 6 | O-A đã chấp nhận, khách mất phản hồi | Cùng PI-A/QA-v1 gửi lại nhiều lần | Chỉ một đơn đã chấp nhận, một bộ quyền cần thiết, một lượt mã và một khoản thu nghiệp vụ |
| 7 | PI-A đã gắn QA-v1 | Bản dùng lại PI-A đổi số bình thành 2 | Báo không khớp, không sửa cam kết hoặc cấp thêm quyền ngầm |
| 8 | H-A đã chuyển sang quyền theo O-A | Công việc hết hạn của H-A tạm cũ đến | Không nhả quyền theo đơn; Bình không được cấp chiếc vì công việc cũ |
| 9 | H-A hết hạn đã được nguồn xác nhận và Bình đã lấy quyền mới | PAY-A thành công đến muộn | Không lấy quyền Bình; mở xử lý tiền/ngoại lệ theo quyết định, không tự nhận O-A từ quyền cũ |
| 10 | PI-B bị từ chối nhưng PAY-B thành công 220.000 | Tiếp nhận bằng chứng tiền | Ghi đủ thu thật và nghĩa vụ hoàn 220.000, không tạo quyền hàng giả |
| 11 | RF-B-1 đang xử lý cùng nghĩa vụ 220.000 | Nhân viên hoặc thông báo lặp yêu cầu hoàn | Không tăng tổng hạn mức đã sử dụng vượt 220.000; trạng thái tiền chưa thành công không được báo thành công |
| 12 | RF-B-1 đã thành công | Nhận lại kết quả cùng giao dịch | Tổng hoàn Bình vẫn 220.000 và thu ròng vẫn 0 |
| 13 | O-A xuất một bình, quyền được dùng đúng | Ghi nhận xuất và phát lại cùng chứng từ | P bình chỉ giảm một lần về 0; quyền không còn nằm trong R hiện tại |
| 14 | An đã nhận hai áo và bình, chính sách giữ phân bổ gốc | Trả một áo đủ điều kiện và hoàn thành công | Hoàn 270.000, thu ròng 480.000; không tạo bình mới hoặc xét lại giá hiện tại |
| 15 | An hủy bình hợp lệ trước xuất và nguồn đã nhả đúng quyền | Bình xác nhận một lần mua mới | Có thể nhận bán theo nguồn hiện tại; lịch sử hai đơn không bị coi là lỗi chỉ vì cùng chiếc theo thời gian |
| 16 | Một bên dùng COD, chưa phát sinh khoản thu | Người đó không lấy được quyền cuối | Không tạo hoàn tiền giả; phản hồi về hàng và tiền giữ hai ý nghĩa riêng |

Ngoài kết quả từng dòng, bộ kiểm thử phải thu được sổ biến động trước–sau và các tham chiếu quyết định. Một thông báo giao diện “Hết hàng” không đủ chứng minh không có đơn, quyền giữ hay khoản thu bị tạo ở phía sau.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách sửa cụ thể |
| :--- | :--- | :--- |
| Coi nút thêm giỏ đã giữ chiếc cuối | Khách hiểu đã có quyền trong khi người khác vẫn có thể mua | Gắn lời hứa với nguồn cấp quyền; nêu rõ giỏ chỉ ghi nhu cầu nếu đúng mô hình |
| Cả hai cùng đọc A = 1 rồi đều được nhận bán | Hai cam kết dùng cùng một nguồn | Đặt điều kiện phân xử tại cửa nguồn/chấp nhận; nghiệm thu quyền hiệu lực không chồng lấn |
| Chỉ kiểm tra tồn cuối sau khi hệ thống đã hủy bớt đơn | Bỏ sót giai đoạn hứa sai và tiền thu không có hàng | Kiểm cả lịch sử cấp quyền và quyết định bán, không chỉ số dư cuối |
| Dùng thời điểm bấm của thiết bị khách để khẳng định người thắng | Đồng hồ, độ trễ và kênh gửi khác nhau làm chính sách không kiểm chứng được | Chọn nguồn thời gian/quyết định có thẩm quyền; công bố ưu tiên nếu có |
| Mất phản hồi thì tạo PI mới để thử | Một ý định trở thành nhiều quyền, đơn hoặc khoản thu | Tra và phát lại theo danh tính gốc; tách mua thêm có chủ ý |
| Chuyển giữ tạm sang đơn bằng cách trừ thêm lần nữa | Một chiếc bị tính chiếm hai lần, gây hết hàng giả | Chọn mô hình tiếp nối/thay thế, đối chiếu tổng R trước và sau |
| Tiền đến sau hết hạn thì tự nhận bán | Tước quyền của người thắng mới hoặc nhận thiếu hàng | Kiểm tra quyền hiện tại tại cửa chốt; xử lý tiền độc lập nếu không nhận bán |
| Từ chối bán rồi bỏ qua khoản thu thật | Khách mất tiền nhưng hồ sơ đơn báo thất bại | Gắn PI với khoản thu, nghĩa vụ hoàn và kết quả thực hiện |
| Hoàn đang chờ mà cho mở khoản hoàn mới độc lập | Có thể trả khách hai lần | Quản lý nghĩa vụ và hạn mức đang dùng, tra lần thử chưa rõ trước |
| Hủy hoặc hoàn tiền là cộng tồn ngay | Hàng đã xuất hoặc hàng trả hỏng thành hàng bán ảo | Nhả đúng quyền chưa dùng; tồn vật lý tăng theo chứng từ nhận và chất lượng |
| Tổng hợp website và sàn như hai kho không liên quan | Hai bộ đếm cùng bán một chiếc vật lý | Chỉ rõ bể nguồn chung hoặc chia hạn mức không chồng lấn |
| Cố giữ tổng đầy đủ khi khách chỉ mua phần còn hàng | Thu sai tiền hoặc dùng ưu đãi không đủ điều kiện | Lập phương án mới, tính lại đúng phạm vi và xin chấp nhận trước chốt |

Các lỗi trên không được xử lý chỉ bằng việc thêm thông báo thân thiện. Cần sửa hợp đồng quyết định, quan hệ dữ liệu và tiêu chí kiểm chứng tương ứng.

## Bài thực hành

### Bài 1. Hai khách và một bản gửi lại

**Dữ kiện:** một bình đủ bán, không quyền cũ. P1 và P2 là hai lần mua khác nhau. Nguồn đã cấp H1 lượng 1 cho P1 nhưng phản hồi mất. P1 gửi lại cùng nội dung trong khi P2 cũng xin quyền. Chưa có tiền hoặc mã giảm nào phát sinh.

**Đầu ra:** lập bảng quyền của P1/P2, khả dụng và phản hồi cho ba bản truyền; nêu ít nhất ba bằng chứng phải tra để kết luận không bán vượt. Có được ghi P1 thất bại chỉ vì khách chưa thấy kết quả không?

<details>
<summary>Tự đối chiếu bài 1</summary>

H1 đã tồn tại và hiệu lực nên P1 gửi lại phải nhận H1 hoặc kết quả tra cứu tương ứng; không cấp H1-b. P2 không lấy được cùng chiếc. R = 1, A = 0; chưa ai mặc nhiên có đơn đã chấp nhận nếu mô hình cần một cửa chốt sau đó.

| Bản truyền | Quyền sau xử lý | Phản hồi có căn cứ | Khả dụng sau xử lý |
| :--- | :--- | :--- | ---: |
| P1 ban đầu | H1 giữ 1 cho P1 | Nguồn đã cấp, dù phản hồi tới khách bị mất | 0 |
| P1 gửi lại cùng nội dung | Vẫn H1, không có H1-b | Tra hoặc phát lại kết quả H1 | 0 |
| P2 xin cùng chiếc | Không có quyền độc lập cho P2 | Không cấp được khi H1 còn hiệu lực | 0 |

Ba bằng chứng tối thiểu: P1/cùng nội dung gắn quyết định H1; H1 hiệu lực trên đúng nguồn/lượng; P2 không có quyền thành công trên chiếc đó. Cũng cần nhật ký xác nhận bản gửi lại không tạo thêm tác động. Không ghi P1 thất bại chỉ từ trạng thái phía màn hình, vì mất phản hồi không phủ nhận quyết định đã cấp.

</details>

### Bài 2. Hết hạn thắng, khoản thu đến sau

**Dữ kiện:** H-A giữ 1 bình tạm. Nguồn đã xác nhận hết hạn và nhả H-A. Sau đó H-B được cấp hợp lệ cho Bình. Thông báo PAY-A thành công 240.000 đồng mới đến. Lần mua An không được nhận bán. Chính sách không cho cướp quyền, không nguồn thay, không nhận chờ. Cổng chấp nhận hoàn theo nguồn thu; chưa có lệnh hoàn nào.

**Đầu ra:** quyết định về hàng và tiền của An; tình trạng quyền Bình; bản ghi nghĩa vụ cần có; kết quả nếu cùng thông báo thu hoặc yêu cầu xử lý hoàn được gửi lại. Không nhập số tiền này vào ca 750.000 của phần trước.

<details>
<summary>Tự đối chiếu bài 2</summary>

H-A đã kết thúc, H-B hợp lệ; An không còn căn cứ dùng quyền cũ. Hàng vẫn dành cho Bình. Phải ghi khoản thu thật 240.000 liên kết PI của An và mở một nghĩa vụ hoàn 240.000 do không nhận bán.

Thông báo cùng PAY-A đến lại không tăng tổng thu. Thực hiện hoàn có danh tính, số tiền, nguồn và trạng thái liên kết cùng nghĩa vụ; khi một lệnh còn chờ, không tạo một lệnh độc lập tiếp tục dùng cùng 240.000. Sau hoàn thành công, thu ròng của hồ sơ này bằng 0. Không kết luận tiền đã hoàn trước khi có bằng chứng kết quả.

</details>

### Bài 3. Người thắng hủy trước xuất

**Dữ kiện:** chỉ một bình đủ bán. O1 đã nhận bán và chiếm quyền 1, chưa xuất. Khách 1 hủy hợp lệ; nguồn xác nhận nhả quyền. Khoản thu gốc 210.000, nghĩa vụ hoàn toàn bộ đã được duyệt và lệnh hoàn còn chờ. Khách 2 tạo PI2 mới và được cấp quyền, sau đó nhận bán. Chính sách cho bán lại hàng chưa xuất ngay khi quyền cũ đã nhả, không đợi tiền hoàn hoàn tất.

**Đầu ra:** giải thích vì sao có thể có hai mã đơn từng được nhận mà không bán vượt; nêu sổ hàng hiện tại, nghĩa vụ tiền còn mở và hai hành động không được thực hiện khi công việc cũ của O1 đến lại.

<details>
<summary>Tự đối chiếu bài 3</summary>

Hai cam kết không chiếm cùng chiếc ở cùng thời điểm: quyền O1 đã nhả có bằng chứng trước cấp PI2. Lịch sử giữ O1 và hủy vẫn còn; hiện tại chỉ quyền theo O2 chiếm 1, P = 1, R = 1, A = 0 nếu O2 chưa xuất.

Nghĩa vụ 210.000 của khách 1 vẫn mở cho tới khi được giải quyết, độc lập với khả dụng của chiếc chưa xuất. Công việc hủy/nhả cũ đến lại không được nhả quyền O2 hoặc tăng A. Công việc hoàn cũ cũng không được tạo thêm khoản hoàn độc lập chỉ vì O2 đã tồn tại. Cần đối chiếu đúng quyền, quyết định và nguồn thu của O1.

</details>

### Bài 4. Bàn giao nghiệm thu cho một người thắng có trả một phần

**Dữ kiện:** An mua 2 cốc giá 150.000 đồng/cốc và một ấm cuối giá 300.000 đồng. Giảm đơn 60.000 phân bổ cốc 30.000, ấm 30.000; phí giao 20.000. Bình chỉ muốn mua ấm, không có tiền thu. Chính sách giữ trước thanh toán, không nhận một phần, không bán âm. An thắng quyền, được chấp nhận và thu đúng tổng; sau giao đủ, trả một cốc đủ điều kiện. Ca giữ phân bổ gốc, không xét lại ưu đãi và không hoàn phí. Cốc trả hỏng, chính sách vẫn cho hoàn theo quyền đã duyệt.

**Đầu ra:** tính tổng của An, hoàn một cốc và thu ròng; lập kết quả hàng/tiền cho Bình; mô tả tồn của ấm và cốc trả; viết bốn tiêu chí Cho trước–Khi–Thì phủ quyền cuối, bản gửi lại, hoàn lặp và chất lượng.

<details>
<summary>Tự đối chiếu bài 4</summary>

Tổng An = 300.000 + 300.000 − 60.000 + 20.000 = 560.000 đồng. Dòng cốc thực trả 270.000, mỗi cốc 135.000; ấm 270.000. Hoàn một cốc 135.000, thu ròng 425.000, bằng cốc giữ 135.000 + ấm 270.000 + phí 20.000.

Bình không có quyền trên ấm đã dành cho An, không được nhận bán trong PI đó và không có hoàn tiền giả. Ấm sau xuất không còn ở kho; cốc trả hỏng có thể được ghi nhận vật lý trong khu không bán nhưng không tăng khả dụng bán. Tiền hoàn không tự mở lại quyền giữ cũ.

Bốn tiêu chí mẫu:

1. Cho trước ấm khả dụng 1 và hai PI độc lập, khi cùng xin quyền, thì tối đa một quyền hiệu lực được cấp; Bình không có quyền nếu An đã thắng.
2. Cho trước đơn An đã chấp nhận, khi cùng PI/cùng bản xác nhận gửi lại, thì không tăng số đơn, quyền giữ, lượt giảm hoặc tổng thu 560.000.
3. Cho trước nghĩa vụ hoàn một cốc 135.000 đã được duyệt và lệnh đang chờ, khi yêu cầu hoàn lặp, thì không dùng thêm cùng quyền tiền; sau cùng giao dịch thành công lặp, tổng hoàn vẫn 135.000.
4. Cho trước cốc trả đã nhận nhưng kiểm tra hỏng, khi cập nhật chất lượng, thì cốc không vào nguồn bán lại dù quyền hoàn đã được thực hiện; ấm không tự xuất hiện trở lại.

</details>

## Câu hỏi tự kiểm tra

1. Hai khách đều nhìn thấy còn 1 ở hai kênh có đủ để kết luận họ tranh cùng chiếc không? Cần biết gì thêm?
2. Vì sao chỉ đếm số mã đơn hoặc kiểm tra số dư tồn cuối chưa đủ chứng minh không bán vượt?
3. H-A đã cấp nhưng khách không nhận phản hồi: khác gì với nguồn xác nhận không cấp H-A?
4. Vì sao có thể bán chiếc chưa xuất cho người thứ hai sau khi người đầu hủy, dù khoản hoàn người đầu còn chờ?
5. Một khoản thu đến trước hạn nhưng thông báo đến sau hạn có tự động làm sống lại quyền đã nhả không?
6. Vì sao tiền hoàn một áo sau giảm không dùng giá hiện tại và cũng không tạo lại bình cuối?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Chưa đủ. Phải xác định cùng biến thể, đơn vị, nguồn thật hoặc bể nguồn chung, tình trạng chất lượng, hạn mức kênh và khả năng phục vụ địa chỉ. Hai kho thật mỗi kho một chiếc có thể nhận cả hai; hai kho ảo dùng một chiếc thì không.
2. Một đơn có thể làm phát sinh hai quyền hoặc hai lần trừ mã; số dư cuối cũng có thể đã được chữa bằng cách hủy bớt sau khi từng hứa sai. Cần kiểm từng sổ và khoảng hiệu lực quyền trong lịch sử, không chỉ nhãn đầu đơn.
3. Mất phản hồi chỉ nói phía khách chưa biết; quyền có thể đã chiếm nguồn và phải tra cùng PI. Từ chối có bằng chứng nói quyền không được cấp trong phạm vi đó. Đánh đồng hai kết quả có thể tạo thêm nhu cầu hoặc giao chiếc đã thuộc người khác.
4. Chính sách ca cho phép hàng chưa xuất khả dụng khi quyền cũ đã nhả có bằng chứng. Hoàn là nghĩa vụ tiền riêng còn phải theo dõi. Hai cam kết nối tiếp không chồng hiệu lực trên chiếc, nên lịch sử hai mã đơn có thể đúng.
5. Không. Thời điểm tiền là một bằng chứng, nhưng cửa chấp nhận còn phụ thuộc hiệu lực quyền và quy tắc cạnh tranh của nguồn. Khi quyền mới của người khác đã hợp lệ, không được lấy lại chiếc; cần xét nguồn mới có phép hoặc xử lý nghĩa vụ hoàn.
6. Quyền tiền gắn số lượng và phân bổ đã chốt, nên áo của An được hoàn 270.000 trong chính sách ca. Giá hiện tại không giải thích giao dịch cũ. Tồn bình là đối tượng khác; chỉ chứng từ hàng tương ứng mới thay đổi vật lý, còn áo trả chỉ bán lại khi đạt chất lượng.

</details>

## Checklist nghiệm thu

- [ ] Xác định được biến thể, đơn vị, nguồn thật và các kênh cùng dùng chiếc cuối; không đếm kho ảo thành nguồn mới.
- [ ] Phân biệt dữ liệu hiển thị, quyền giữ hiệu lực và quyết định chấp nhận trong nội dung khách thấy.
- [ ] Chứng minh tổng quyền độc lập không vượt nguồn ở mọi mốc, không chỉ nhìn số dư cuối sau khi đã sửa lỗi.
- [ ] Mỗi lần xác nhận gắn đúng bản dữ kiện khách đồng ý và kết quả có thẩm quyền; thay nội dung có nhánh xung đột.
- [ ] Gửi lại cùng PI/cùng nội dung không tạo thêm đơn, quyền giữ, lượt ưu đãi hoặc khoản thu độc lập.
- [ ] Chuyển giữ tạm sang quyền theo đơn không trừ chồng; công việc hết hạn cũ không nhả quyền mới.
- [ ] Cạnh tranh hết hạn và chấp nhận có một kết quả hiệu lực; hồ sơ chưa rõ chặn các tác động độc lập nguy hiểm.
- [ ] Người không có quyền không được nhận bán chỉ vì đã thu tiền; có hồ sơ khoản thu và nghĩa vụ hoàn đúng nguồn.
- [ ] Hoàn đang chờ hoặc mất phản hồi không được báo thành công hay cấp thêm hạn mức cho cùng nghĩa vụ.
- [ ] Ca An giữ đúng tổng 750.000, giảm áo/bình 60.000/20.000 và hoàn một áo 270.000; hồ sơ Bình hoàn riêng 220.000.
- [ ] Hủy trước xuất nhả đúng quyền; sau xuất hoặc nhận trả phải theo chứng từ và chất lượng, không cộng tồn từ hoàn tiền.
- [ ] Khách chỉ xem dữ liệu của mình; các ca COD, mua một phần, combo và bán lại sau hủy có tiền đề và kết quả riêng.

## 12. Cách chốt bản phân tích với các bên

Một bản phân tích dùng được cần kết thúc bằng các quyết định có thể kiểm chứng, không chỉ bằng sơ đồ “kiểm tra tồn rồi tạo đơn”. Khi trao đổi với sản phẩm, kho, thanh toán và chăm sóc khách hàng, hãy chốt theo thứ tự:

1. **Một nguồn nào đang bị tranh?** Nêu biến thể, đơn vị, nguồn thật, tình trạng đủ bán và các kênh dùng chung.
2. **Lời hứa bắt đầu ở đâu?** Tách ảnh chụp, quyền giữ có hạn và quyết định chấp nhận; quy định rõ điều kiện tiền.
3. **Ai phân xử?** Chọn nguồn quyết định, căn cứ thời gian/phiên bản và bằng chứng cho kết quả, không suy người thắng từ màn hình.
4. **Khi không biết kết quả thì làm gì?** Nêu đường tra cứu cùng danh tính, tác động đang bị chặn và trách nhiệm xử lý.
5. **Người không có hàng nhận gì?** Kết quả mua rõ ràng, không lộ người thắng, xử lý khoản thu và ưu đãi nếu có.
6. **Sau khi nguồn thay đổi thì điều gì vẫn bất biến?** Giữ lịch sử giá, quyền, chấp nhận, xuất và tiền; dùng luồng hủy/trả/đính chính thay vì sửa ngầm quá khứ.
7. **Chứng minh bằng sổ nào?** Kiểm riêng đơn, quyền hàng, ưu đãi, thu và hoàn ở cả lịch sử lẫn hiện tại.

Hai khách đều bấm nút có thể là một hành vi hoàn toàn bình thường. Điều khiến trải nghiệm đáng tin cậy là cửa hàng chỉ hứa trong phần nguồn được bảo vệ, giải thích đúng kết quả của từng người và hoàn thành mọi nghĩa vụ phát sinh, kể cả khi phản hồi đến chậm hoặc được gửi lại nhiều lần.

## Tài liệu tham khảo

1. [commercetools — Inventory overview](https://docs.commercetools.com/api/inventory-overview): Tra các mô hình quản lý tồn và vai trò quyền giữ để đối chiếu cửa bảo vệ nguồn; mô hình ca và chính sách ưu tiên người mua vẫn do doanh nghiệp xác định.
2. [Stripe — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tra vai trò danh tính thao tác và dữ kiện khi gửi lại; giới hạn của một API không thay hợp đồng chống lặp xuyên đơn, tồn, mã và tiền của cửa hàng.
3. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds): Tra hoàn từng phần, trạng thái thực hiện và trần theo khoản thu; dùng để phân biệt nghĩa vụ hoàn với kết quả đã hoàn, không suy tiền hoàn thành điều kiện nhập bán lại.
