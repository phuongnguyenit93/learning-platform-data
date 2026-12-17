# Điều kiện cho phép giao một phần theo dịch vụ và thỏa thuận chủ hàng

> **Trọng tâm bài học:** Xác định đúng khi nào một tập kiện được phép giao riêng bằng cách đối chiếu năng lực dịch vụ, thỏa thuận chủ hàng và điều kiện thực tế của lần giao. **Nguyên tắc cốt lõi:** Chỉ bàn giao khi quyền, tiền thu hộ và bằng chứng cùng khớp với tập kiện đã chọn; phần chưa giao phải tiếp tục có người giữ và hướng xử lý rõ ràng.

## Mục tiêu học tập

- Phân biệt giao một phần theo kiện với mở kiện lấy bớt hàng và xuất giao khi chưa đủ tập kiện.
- Thiết lập ma trận quyết định kết hợp dịch vụ, thỏa thuận, phiên bản áp dụng và nhóm kiện phải đi cùng.
- Tính COD của từng tập giao từ bảng phân bổ được duyệt, tách tiền hàng với phí và kiểm tra không thu phí lặp.
- Xác định trạng thái kiện, lần giao, vận đơn và trách nhiệm giữ phần còn lại từ nhật ký quét và bằng chứng giao hàng.
- Viết tiêu chí nghiệm thu cho quét trùng, cập nhật sai thứ tự, mất kết nối và chênh lệch tiền nộp sau giao một phần.

## 1. Giao một phần là quyền được cấu hình, không phải cách xử lý mặc định

Giao một phần là việc bàn giao thành công **một tập con hàng hóa đã được xác định rõ** trong phạm vi một yêu cầu giao, trong khi phần còn lại chưa được giao thành công và vẫn cần được quản lý. Khả năng nhân viên quét riêng từng kiện không đồng nghĩa với quyền cho người nhận lấy riêng từng kiện.

Khi phân tích nghiệp vụ logistics, câu hỏi cần trả lời không chỉ là “có nút giao một phần không”, mà là:

> Với dịch vụ này, thỏa thuận này, đúng các kiện đang có trong lần giao này và số tiền phải thu tương ứng, doanh nghiệp có được phép bàn giao phần người nhận chọn hay không? Phần còn lại do ai giữ và sẽ đi đâu?

Một quyết định hợp lệ phải đồng thời thỏa mãn bốn lớp:

1. **Dịch vụ hỗ trợ** hình thức giao một phần đang được yêu cầu.
2. **Chủ hàng đã cho phép**, theo thỏa thuận có phạm vi và hiệu lực xác định.
3. **Tập hàng cụ thể đủ điều kiện**, có thể nhận diện và bàn giao riêng mà không vi phạm quy tắc đóng gói, bộ sản phẩm hoặc chứng từ.
4. **Lần giao thực tế đáp ứng điều kiện vận hành**, gồm quyền của người nhận, số tiền thu, bằng chứng và khả năng kiểm soát phần còn lại.

Bài học dùng các tên dịch vụ, mã hàng, trạng thái và số tiền giả định để minh họa. Không xem chúng là chính sách chung của mọi doanh nghiệp vận chuyển.

## 2. Xác định đúng đối tượng trước khi đặt điều kiện

| Đối tượng | Ý nghĩa trong bài | Điều phải kiểm tra khi giao một phần |
|---|---|---|
| Đơn hàng | Cam kết thương mại giữa chủ hàng và người mua, có thể gồm nhiều dòng hàng | Chủ hàng có cho phép tách việc nhận các dòng hàng không? Có bộ hàng hoặc điều kiện thương mại phải đi cùng nhau không? |
| Kiện hàng | Đơn vị vật lý có mã riêng, được đóng gói và bàn giao trong mạng lưới | Kiện nào thực sự có mặt, kiện nào được giao, kiện nào còn giữ? Kiện có được phép bàn giao độc lập không? |
| Vận đơn | Hồ sơ yêu cầu vận chuyển và theo dõi; quan hệ với kiện do mô hình doanh nghiệp quy định | Vận đơn có nhiều kiện không? Cho phép kết quả hỗn hợp giữa các kiện không? Tiền thu hộ được phân bổ ở cấp nào? |
| Lần giao | Một lần nhân viên thực hiện việc giao trong phạm vi được giao phụ trách | Lần này đưa những kiện nào đi, người nhận nhận những kiện nào, thu bao nhiêu và ghi nhận bằng chứng nào? |
| Dòng hàng | Mặt hàng và số lượng thuộc đơn hàng | Có thể xác định dòng hàng nằm trong kiện nào không? Có được lấy một phần bên trong kiện hay không? |

Một đơn có ba kiện và một vận đơn không có nghĩa cả ba kiện là ba đơn hàng độc lập. Ngược lại, nếu đơn được tách thành ba vận đơn độc lập ngay từ đầu và hai vận đơn đã giao đủ, việc đơn hàng mới hoàn thành hai trong ba vận đơn là **hoàn thành một phần ở cấp đơn**, chưa chắc là nghiệp vụ “giao một phần” tại từng vận đơn.

BA phải ghi rõ phạm vi áp dụng. Trong phần lớn ví dụ của bài, giả định **một vận đơn quản lý nhiều kiện đã có mã riêng, và giao một phần là giao một số kiện nguyên vẹn của vận đơn đó**. Mô hình khác vẫn dùng được nguyên tắc kiểm soát, nhưng không được sao chép nguyên trạng quy tắc tổng hợp trạng thái.

### 2.1 Ba tình huống thường bị đánh đồng

- **Nhận riêng một số kiện nguyên vẹn:** Có thể được phép nếu dịch vụ và thỏa thuận cho phép chọn theo kiện.
- **Mở một kiện rồi lấy bớt sản phẩm:** Là khả năng khác, liên quan đến kiểm hàng, thay đổi đóng gói và nhận diện hàng còn lại. Không được suy ra từ quyền giao một phần theo kiện.
- **Mới giao được một số kiện vì kiện khác chưa tới bưu cục:** Là tình trạng vận hành thiếu tập kiện. Chỉ được xuất giao phần đã có nếu chính sách cho phép giao tách do thiếu kiện; không tự động xem đó là cùng một quyền với người nhận chọn bớt hàng tại cửa.

“Được kiểm hàng”, “được đồng kiểm”, “được đổi hàng”, “được thu tiền nhiều đợt” và “được giao một phần” là các quyền khác nhau. Mỗi quyền cần điều kiện riêng.

## 3. Hai nguồn cho phép phải gặp nhau

### 3.1 Lớp dịch vụ: doanh nghiệp có cung cấp khả năng này không?

Danh mục dịch vụ cần mô tả khả năng nghiệp vụ, không chỉ có một cờ bật/tắt chung. Những chiều quan trọng gồm:

| Thuộc tính dịch vụ | Câu hỏi nghiệp vụ |
|---|---|
| Đơn vị được tách | Chọn theo kiện nguyên vẹn, theo dòng hàng đã đóng riêng, hay theo đơn vị khác? |
| Nguyên nhân được tách | Người nhận chọn một phần, thiếu kiện khi xuất giao, hay chỉ theo yêu cầu trước chuyến giao của chủ hàng? |
| Khu vực và tuyến | Tuyến, đối tác giao cuối và điểm vận hành liên quan có hỗ trợ không? |
| Hình thức thu tiền | Hỗ trợ trả trước, COD cố định từng kiện, hay COD theo bảng phân bổ được duyệt? |
| Khả năng quản lý phần còn lại | Cho phép giao lại, giữ chờ chỉ dẫn hoặc chuyển hoàn theo quy tắc nào? |
| Bằng chứng | Hỗ trợ xác nhận theo từng kiện và ghi nhận số tiền thực thu không? |
| Hạn chế | Cấm tách bộ, cấm mở kiện, giới hạn số lần giao hoặc điều kiện khác? |

Nếu dịch vụ không hỗ trợ giao một phần, yêu cầu riêng của chủ hàng không tự làm phát sinh khả năng vận hành. Cần chuyển sang một dịch vụ phù hợp hoặc thực hiện quy trình ngoại lệ được doanh nghiệp phê duyệt trước khi bàn giao. Không để nhân viên giao tự “bật quyền” chỉ vì khách đồng ý.

### 3.2 Lớp thỏa thuận chủ hàng: chủ hàng đã chấp nhận cách tách nào?

Thỏa thuận cần gắn với đúng tài khoản chủ hàng, dịch vụ và phạm vi lô hàng. Một nội dung như “cho giao linh hoạt” không đủ để tính tiền hay xác định hàng phải trả lại.

Tối thiểu phải làm rõ:

- Cho phép hay không cho phép giao một phần.
- Cho phép **theo kiện**, theo nhóm kiện hoặc theo dòng hàng nào đã xác định.
- Có nhóm hàng phải nhận cùng nhau, mức nhận tối thiểu hoặc kiện bắt buộc đi kèm không.
- Ai có quyền chọn phần giao: người nhận, chủ hàng trước chuyến giao, hay một vai trò được chỉ định.
- Những nguyên nhân được chấp nhận: người nhận từ chối một phần, thiếu kiện ở điểm phát hoặc tình huống đã thỏa thuận khác.
- Tiền hàng, giảm giá, phí giao do người nhận trả và các khoản thu khác được phân bổ ra sao.
- Phần không nhận được giao lại, giữ chờ hay chuyển hoàn; thời hạn chờ và bên chịu phí theo thỏa thuận.
- Bằng chứng cần thu, cách xác nhận lựa chọn và cấp phê duyệt khi có ngoại lệ.
- Thời điểm bắt đầu, hết hiệu lực và quy tắc áp dụng khi thay đổi thỏa thuận.

Chủ hàng cho phép giao một phần không có nghĩa người nhận buộc phải nhận. Người nhận đồng ý nhận một phần cũng không thay thế quyền cho phép của chủ hàng.

### 3.3 Không dùng ghi chú tự do làm nguồn quyền duy nhất

Ghi chú “khách quen, cho lấy trước” có thể là dữ kiện hỗ trợ tra cứu nhưng không nên tự động thắng chính sách dịch vụ hoặc thỏa thuận. Nếu doanh nghiệp cho phép phê duyệt theo từng vận đơn, cần một hồ sơ có:

- Người yêu cầu và người có thẩm quyền chấp thuận.
- Vận đơn, tập kiện và nội dung được phép thay đổi.
- Giá trị tiền phải thu sau thay đổi.
- Hiệu lực, thời điểm xác nhận và liên kết tới phiên bản chính sách.
- Bằng chứng xác thực theo kênh được doanh nghiệp chấp nhận.

Không lấy ảnh chụp tin nhắn chưa xác minh hoặc lời kể của nhân viên làm đủ điều kiện tự động giao hàng. Khi chưa có quyền hợp lệ, dừng bàn giao phần được yêu cầu và chuyển xử lý ngoại lệ.

## 4. Ma trận chính sách giúp tránh cờ “cho phép” quá rộng

Bảng dưới là ví dụ chính sách nội bộ giả định. “Có điều kiện” chỉ có nghĩa được xét tiếp, chưa phải quyết định giao ngay.

| Dịch vụ | Thỏa thuận chủ hàng | Tập kiện và yêu cầu thực tế | Kết quả xét quyền |
|---|---|---|---|
| Giao tiêu chuẩn, chỉ giao trọn vận đơn | Có cho phép chọn kiện | Người nhận muốn nhận 2/3 kiện | Không được giao một phần bằng dịch vụ hiện tại |
| Giao linh hoạt, hỗ trợ chọn kiện | Không cho phép | Người nhận đồng ý trả đúng tiền của 2 kiện | Không được giao một phần |
| Giao linh hoạt, hỗ trợ chọn kiện | Cho chọn kiện nguyên vẹn | Nhận 2/3 kiện, không thuộc nhóm bắt buộc đi cùng | Có điều kiện, tiếp tục kiểm tiền và bằng chứng |
| Giao linh hoạt, hỗ trợ chọn kiện | Cho chọn kiện nguyên vẹn | Muốn mở một kiện lấy 1/2 số sản phẩm | Không thuộc quyền đã cho phép |
| Giao linh hoạt, hỗ trợ chọn kiện | Cho chọn kiện nhưng nhóm G phải giao cùng | Chỉ nhận một kiện thuộc nhóm G | Không được chọn tập này |
| Giao linh hoạt, hỗ trợ chọn kiện | Cho chọn kiện | Chưa có cách phân bổ COD được duyệt | Chặn quyết định giao một phần, yêu cầu làm rõ tiền |
| Giao linh hoạt, hỗ trợ chọn kiện | Chỉ cho tách khi chủ hàng yêu cầu trước xuất giao | Người nhận tự chọn bớt tại cửa | Không thuộc nguyên nhân được cho phép |
| Giao linh hoạt ở tuyến nội bộ | Có cho phép | Chặng giao cuối chuyển đối tác chưa hỗ trợ bằng chứng từng kiện | Không mặc nhiên giữ quyền; xử lý theo cấu hình tuyến và phương án đã duyệt |

Điểm cần kiểm thử là **giao của hai điều kiện**, không phải chỉ kiểm thử từng điều kiện riêng. Một vận đơn gắn cờ cho phép từ lúc tạo vẫn có thể không đủ điều kiện tại lần giao vì tập kiện hoặc thông tin tiền đã thay đổi.

## 5. Chuyển thỏa thuận thành quy tắc có thể quyết định

### 5.1 Mô hình điều kiện đầu vào

Có thể mô tả quyết định như sau, với các tên quy tắc chỉ mang tính minh họa:

```text
Được đề nghị giao một phần =
    Dịch vụ hỗ trợ đúng loại tách
    VÀ thỏa thuận chủ hàng có hiệu lực cho vận đơn
    VÀ yêu cầu nằm trong phạm vi thỏa thuận
    VÀ tập chọn là tập con hợp lệ của phạm vi phải xét
    VÀ tập chọn không vi phạm nhóm bắt buộc đi cùng
    VÀ từng kiện được chọn đủ điều kiện bàn giao
    VÀ tiền phải thu xác định được theo quy tắc đã duyệt
    VÀ phương án xử lý phần còn lại đã xác định

Được chốt kết quả giao một phần =
    Được đề nghị giao một phần
    VÀ kiểm tra lại điều kiện còn hiệu lực trước bàn giao
    VÀ người nhận xác nhận tập kiện và tiền tương ứng
    VÀ điều kiện thu tiền được đáp ứng
    VÀ bằng chứng giao và quyền lưu bằng chứng được đáp ứng
```

“Tập con hợp lệ” phải có ít nhất một đơn vị được nhận và còn ít nhất một đơn vị chưa được giao thành công trong **phạm vi quyết định đã định nghĩa**. Nếu người nhận không nhận kiện nào, đó không phải giao thành công một phần. Nếu họ nhận tất cả kiện còn lại sau một lần giao trước, lần hiện tại là giao đủ phần tồn; vận đơn có thể trở thành giao đủ, không được gắn mã “giao một phần” vĩnh viễn.

Phải xác định rõ mẫu số khi tính tỷ lệ hoặc hiển thị “2/3 kiện”: tổng kiện của vận đơn hay số kiện mang đi trong lần này. Cả hai có thể được hiển thị, nhưng không được tráo đổi để kết luận hoàn tất vận đơn.

### 5.2 Điều kiện đủ của một kiện được chọn

Một kiện chỉ nên được chốt giao khi:

- Mã kiện thuộc vận đơn và tập hàng của lần giao được phân công.
- Quyền giữ hàng đang ở nhân viên hoặc bên thực hiện lần giao đó, theo nhật ký bàn giao gần nhất đã được chấp nhận.
- Kiện chưa được ghi nhận giao thành công, chuyển hoàn hoặc khóa xử lý theo một nghiệp vụ xung đột.
- Kiện không có bất thường cần xử lý trước, chẳng hạn niêm phong bị ảnh hưởng hoặc nhãn không đọc được.
- Tình trạng hàng, điều kiện kiểm nhận và người được nhận phù hợp quy định của dịch vụ.
- Nếu tách làm phát sinh đơn vị mới, việc tạo mã, đóng gói và bàn giao đơn vị đó đã được quy trình cho phép và hoàn thành trước khi ghi nhận giao.

Quét mã chỉ xác định một sự kiện nhận diện. Nó không tự chứng minh người nhận đã nhận hàng, đã trả tiền hoặc chủ hàng đã cho phép chia tập giao.

### 5.3 Quy tắc nhóm kiện đi cùng

Giả sử ba kiện K01, K02, K03 thuộc cùng vận đơn, trong đó K01 và K02 là nhóm G phải giao cùng. Khi đó:

- Chọn {K01, K02}: có thể xét tiếp.
- Chọn {K03}: có thể xét tiếp nếu các điều kiện khác đạt.
- Chọn {K01, K03}: không hợp lệ vì cắt nhóm G.
- Chọn {K01, K02, K03}: giao toàn bộ, không phải giao một phần.

Cần lưu nhóm bằng dữ liệu rõ ràng, không chỉ ghi “hàng theo bộ” trong phần mô tả. Nếu chỉ cho phép tách theo nhóm, giao diện không nên cho người dùng chọn một phần nhóm rồi chờ đến cuối mới báo lỗi.

## 6. Hiệu lực thỏa thuận và thời điểm kiểm tra

### 6.1 Gắn phiên bản để biết vì sao đã cho phép

Hồ sơ vận đơn cần chỉ ra phiên bản chính sách dịch vụ và thỏa thuận đã dùng. Ví dụ:

| Dữ liệu | Giá trị minh họa | Mục đích |
|---|---|---|
| Dịch vụ | GLH | Nhận diện gói dịch vụ được chọn |
| Phiên bản chính sách | GLH-v4 | Giải thích năng lực, phạm vi tuyến và giới hạn |
| Thỏa thuận | TT-CH12-v3 | Chỉ ra chủ hàng đã chấp thuận điều gì |
| Quy tắc áp dụng phiên bản | Chốt khi tiếp nhận vận đơn; kiểm tra các lệnh chặn mới trước bàn giao | Tránh tự suy từ thời gian hiện tại |
| Phê duyệt riêng | PD-087 nếu có | Giải thích ngoại lệ trong phạm vi được duyệt |
| Mốc đánh giá | Trước xuất giao và trước chốt bàn giao | Lưu lý do quyết định theo từng giai đoạn |

Quy tắc chốt phiên bản là quyết định nghiệp vụ cần được doanh nghiệp thống nhất. Có nơi áp dụng phiên bản lúc tiếp nhận, có nơi áp dụng theo thời điểm đặt dịch vụ hoặc phụ lục riêng. BA không được mặc định rằng phiên bản mới nhất luôn áp dụng cho mọi vận đơn đang đi.

Nếu chủ hàng đổi ý khi nhân viên đang ở điểm giao, cần quy tắc rõ: thay đổi chỉ áp dụng sau khi được xác thực, chuyển tới người đang giữ hàng và được xác nhận trước bàn giao. Một thay đổi nhận được sau khi đã giao hợp lệ không được âm thầm viết lại lịch sử thành “không được phép”. Nếu có tranh chấp, mở hồ sơ xử lý liên kết với sự kiện gốc.

### 6.2 Hai điểm kiểm soát, hai mục tiêu

**Trước xuất giao:** kiểm tra cấu hình, tập kiện, tiền và phương án cho phần còn lại. Mục tiêu là tránh đưa nhân viên ra tuyến với một khả năng dịch vụ không thực hiện được.

**Trước bàn giao thực tế:** kiểm tra đúng tập người nhận chọn, quyền giữ hàng hiện tại, lệnh chặn đã tiếp nhận và tiền phải thu sau lựa chọn. Mục tiêu là tránh dùng điều kiện cũ cho một lựa chọn mới.

Không giữ hàng đã giao trong trạng thái “chưa giao” chỉ vì thao tác đồng bộ chưa hoàn thành. Ngược lại, cũng không ghi thành công chỉ vì đã vượt qua bước xét quyền. Hệ thống cần phân biệt **đủ điều kiện**, **đang thực hiện** và **đã có kết quả thực tế**.

## 7. Điều kiện tiền thu hộ: phải biết thu bao nhiêu trước khi giao

### 7.1 Những gì thỏa thuận phải quyết định

Với vận đơn COD, cho phép giao một phần nhưng không xác định được tiền thu là một quyền chưa đủ để thực hiện. BA cần chốt:

- Tiền hàng thuộc từng kiện hoặc từng nhóm được phép giao.
- Cách xử lý giảm giá toàn đơn, quà đi kèm và điều kiện khuyến mại nếu nhận ít hơn.
- Phí giao người nhận trả: thu một lần, phân bổ từng phần hay do chủ hàng trả.
- Các khoản đã trả trước hoặc đã thu ở lần trước được khấu trừ thế nào.
- Quy tắc làm tròn, nguồn tính chính thức và quyền phê duyệt số tiền thay đổi.
- Phần tiền không còn phải thu khi hàng bị từ chối và trách nhiệm đối soát sau đó.

Không tự lấy tổng COD nhân tỷ lệ số kiện. Kiện có thể khác giá trị và một phí cố định có thể không được phân bổ đều. Không lấy số tiền người nhận đề nghị trả làm số tiền được phép thu nếu chưa được thỏa thuận chấp nhận.

### 7.2 Tình huống đầy đủ: nhận hai trong ba kiện

Giả định vận đơn VD-24071 của chủ hàng CH12 dùng dịch vụ GLH. Dịch vụ và thỏa thuận TT-CH12-v3 cùng cho phép người nhận chọn các kiện nguyên vẹn. Không có nhóm kiện bắt buộc đi cùng. Ba kiện đã được bàn giao cho nhân viên phát trong lần giao LG-01 và đều có tình trạng đủ điều kiện.

| Kiện | Nội dung minh họa | Tiền hàng phân bổ |
|---|---|---:|
| K01 | Giấy văn phòng đóng riêng | 450.000 đồng |
| K02 | Bút văn phòng đóng riêng | 350.000 đồng |
| K03 | Sổ ghi chép đóng riêng | 300.000 đồng |
| **Tổng tiền hàng** | | **1.100.000 đồng** |

Thỏa thuận của ví dụ quy định:

- Phí giao người nhận trả là 60.000 đồng, thu đúng một lần tại lần có giao thành công đầu tiên.
- Phí này tách khỏi tiền hàng thuộc chủ hàng trong đối soát; không phải toàn bộ tiền thu đều là tiền chuyển cho chủ hàng.
- Không có trả trước, giảm giá hay khoản thu khác.
- K02 nếu không được nhận ở lần đầu sẽ giữ theo quy trình đã định để giao lại; không tự động chuyển hoàn chỉ vì vận đơn có kết quả một phần.
- Mỗi kiện được giao cần bằng chứng gắn với đúng mã kiện; xác nhận của người nhận thể hiện tập nhận và tiền thực thu.

Người nhận chọn K01 và K03. Số tiền cần thu ở LG-01 là:

```text
Tiền hàng của tập chọn = 450.000 + 300.000 = 750.000 đồng
Phí thu lần đầu thành công = 60.000 đồng
COD phải thu LG-01 = 750.000 + 60.000 = 810.000 đồng

COD ban đầu = 1.100.000 + 60.000 = 1.160.000 đồng
Đã thu sau LG-01 = 810.000 đồng
Còn phải thu cho K02 nếu giao thành công sau này = 350.000 đồng
Kiểm tra: 810.000 + 350.000 = 1.160.000 đồng
```

Chỉ khi điều kiện thanh toán của thỏa thuận được đáp ứng mới được chốt giao K01 và K03. Nếu người nhận chỉ trả 750.000 đồng, nhân viên không được tự bỏ phí 60.000 đồng để hoàn tất. Cần một thay đổi được phê duyệt hoặc xử lý không giao theo quy định; không giữ kết quả giao thành công với số tiền giả là 810.000 đồng.

Nếu lần sau giao K02, không thu lại phí 60.000 đồng. Nếu K02 chuyển hoàn, khoản 350.000 đồng là tiền hàng chưa thu do không giao, không tự coi là khoản nhân viên đang nợ. Các phí hoàn hoặc xử lý khác, nếu phát sinh, phải theo thỏa thuận riêng và không được tự cộng vào tiền người nhận đã xác nhận.

### 7.3 Đối soát không được mất chi tiết vì vận đơn chỉ có một trạng thái

Bảng kê thu hộ của LG-01 phải thể hiện tối thiểu: vận đơn, lần giao, tập kiện đã giao, tiền hàng 750.000 đồng, phí 60.000 đồng, tổng thu 810.000 đồng, phương thức thu và tham chiếu xác nhận thanh toán nếu có. Phần còn lại phải chỉ ra K02 và 350.000 đồng chưa thu.

Khi nhân viên nộp tiền thiếu so với bảng kê, đó là lệch tiền nộp/thu cần xử lý. Không được sửa tập kiện đã giao hoặc giảm số tiền lẽ ra phải thu để làm cho bảng kê khớp. Khi cần điều chỉnh, lưu nghiệp vụ điều chỉnh với lý do và người phê duyệt thay vì thay lịch sử gốc.

## 8. Phần còn lại phải có phương án trước khi chốt giao một phần

Quyền giao một phần phải đi cùng quyền và trách nhiệm quản lý phần chưa giao. Nếu chỉ ghi “giao một phần” mà không biết kiện còn lại ở đâu, hệ thống đã mất khả năng kiểm soát hàng.

| Tình huống phần còn lại | Cần xác định | Không được suy diễn |
|---|---|---|
| Người nhận từ chối và thỏa thuận cho giao lại | Mã lý do, kiện còn giữ, người giữ, hạn và điều kiện lần giao tiếp | Từ chối lần này không mặc nhiên là đồng ý chuyển hoàn ngay |
| Người nhận từ chối và thỏa thuận yêu cầu chuyển hoàn | Sự kiện khởi tạo hoàn, điểm nhận lại, người bàn giao và chứng từ | Trạng thái giao một phần không tự chứng minh kho đã nhận hàng hoàn |
| Chủ hàng cần xác nhận hướng xử lý | Điểm giữ hàng, thời hạn chờ, người theo dõi và cách xử lý quá hạn | Không để kiện ở trạng thái chờ vô thời hạn |
| Một số kiện chưa đến điểm phát | Vị trí và trách nhiệm của từng kiện, quyền giao tách khi thiếu tập kiện | Không gán lý do “người nhận từ chối” cho hàng chưa từng được đưa tới |
| Kiện phát sinh bất thường | Luồng xử lý bất thường và trách nhiệm giữ kiện | Không ghi “chưa giao” chung chung để che mất sự cố |

Trong ví dụ VD-24071, LG-01 kết thúc với K01 và K03 đã giao, K02 còn do nhân viên giữ để bàn giao về điểm lưu giữ. Nhân viên kết thúc chuyến không làm quyền giữ K02 tự động chuyển về kho. Cần sự kiện bàn giao có quét và xác nhận phía nhận. Mã kiện, số lượng và tình trạng trên bảng kê phải khớp với thực tế.

## 9. Nhật ký quét và bằng chứng phải chứng minh đúng phạm vi

### 9.1 Chuỗi bằng chứng tối thiểu

Một hồ sơ giao một phần nên trả lời được:

1. Quyền được cấp từ chính sách, thỏa thuận và phê duyệt nào?
2. Ai giữ từng kiện trước và sau lần giao?
3. Người nhận chọn những kiện nào, từ chối những kiện nào và vì sao?
4. Số tiền được tính từ bảng phân bổ nào, đã thu thực tế bao nhiêu?
5. Bằng chứng nào xác nhận việc bàn giao đúng tập đó?
6. Phần còn lại được bàn giao về đâu và ai nhận?

Một bản ghi quyết định minh họa:

```text
Vận đơn: VD-24071
Lần giao: LG-01
Dịch vụ/chính sách: GLH / GLH-v4
Thỏa thuận: TT-CH12-v3
Tập thuộc vận đơn: K01, K02, K03
Tập mang đi lần này: K01, K02, K03
Tập giao thành công: K01, K03
Tập không giao lần này: K02
Lý do K02: người nhận chưa nhận, được giao lại theo thỏa thuận
Tiền phải thu: 810.000 đồng
Tiền thực thu xác nhận: 810.000 đồng
Bằng chứng: POD-LG01 gắn K01, K03 và xác nhận số tiền
Hướng xử lý K02: bàn giao lại điểm giữ hàng để tổ chức giao lại
```

Tên người nhận, chữ ký hoặc hình ảnh chỉ thu ở mức cần thiết và theo chính sách bảo vệ dữ liệu của doanh nghiệp. Không đòi hỏi ảnh giấy tờ hay thông tin riêng không phục vụ điều kiện dịch vụ. Một xác nhận dùng chung cho nhiều kiện chỉ hợp lệ khi thể hiện rõ danh sách kiện được xác nhận; không để chữ ký bị hiểu là nhận đủ cả vận đơn.

### 9.2 Quét trùng không tạo thêm quyền hoặc thêm tiền

Giả sử K01 được quét hai lần khi nhân viên thao tác lại. Hệ thống có thể giữ cả hai lần thao tác để tra cứu, nhưng chỉ một kết quả bàn giao được chấp nhận cho cùng kiện trong cùng phạm vi nghiệp vụ. Không được:

- Tính K01 thành hai kiện đã giao.
- Thu hoặc ghi thu thêm 450.000 đồng.
- Coi lần quét thứ hai là lần giao thành công mới.
- Làm cho tổng số kiện giao vượt quá số kiện thuộc vận đơn.

BA cần tách “đã tiếp nhận thao tác” khỏi “đã chấp nhận kết quả nghiệp vụ”. Cách chống trùng là yêu cầu về tính toàn vẹn vận hành, không phải chỉ là tối ưu hệ thống.

### 9.3 Cập nhật sai thứ tự không được xóa kết quả đã có

Một sự kiện “đang đi giao” gửi chậm có thể đến sau bằng chứng giao K01. Không được kéo K01 về trạng thái đang giao chỉ vì bản tin đến sau. Cần kiểm tra quan hệ với lần giao, thời điểm sự kiện và tính hợp lệ của chuyển trạng thái; sự kiện không phù hợp được giữ để đối chiếu thay vì làm mất bằng chứng giao.

Tương tự, thông tin từ chối K02 không được chuyển toàn bộ vận đơn thành thất bại và phủ nhận K01, K03 đã giao. Trạng thái tổng hợp phải được tính từ kết quả từng kiện và các quy tắc của vận đơn.

### 9.4 Mất kết nối cần chính sách riêng

BA phải làm rõ khi mất kết nối có được thực hiện giao một phần hay chỉ được thu thập dữ kiện chờ xử lý. Nếu cho phép thực hiện ngoại tuyến, cần tối thiểu:

- Bộ điều kiện và bảng tiền đã được cấp cho đúng vận đơn, có giới hạn hiệu lực rõ ràng.
- Tập kiện, quyền giữ hàng và dữ liệu đã thu trước đó đủ để tránh thu lặp.
- Cách chứng minh người nhận xác nhận tập hàng và số tiền khi chưa gửi được ngay.
- Quy tắc hạn chế thay đổi tập hàng hoặc tiền ngoài phạm vi dữ liệu đã được duyệt.
- Cách phát hiện và xử lý xung đột khi đồng bộ trở lại.

Không đặt nguyên tắc “mất mạng thì cho qua” hoặc “cứ ghi đủ rồi sửa sau”. Nếu không đủ thông tin để quyết định tiền hoặc quyền giao, tạm dừng việc bàn giao theo quy trình của doanh nghiệp.

Nếu đã thực hiện bàn giao thực tế trong phạm vi ngoại tuyến được cho phép nhưng khi đồng bộ phát hiện xung đột, phải giữ bằng chứng và mở ngoại lệ xử lý. Việc từ chối một bản tin không có nghĩa hàng đã tự quay lại tay nhân viên; không được xóa sự kiện để tạo cảm giác chưa có giao hàng.

## 10. Luồng nghiệp vụ tham chiếu

```mermaid
flowchart TD
    A["Tiếp nhận vận đơn và xác định tập kiện"] --> B["Gắn dịch vụ, thỏa thuận, phiên bản và bảng tiền"]
    B --> C{"Đủ điều kiện trước xuất giao?"}
    C -->|Không| X["Không bàn giao tập chọn; ghi lý do và chọn phương án hợp lệ"]
    C -->|Có| D["Nhận lựa chọn của người nhận tại lần giao"]
    D --> E{"Tập chọn, quyền giữ và điều kiện hiện tại hợp lệ?"}
    E -->|Không| X
    E -->|Có| F["Tính COD; trình bày tập nhận và phương án phần còn lại"]
    F --> G{"Người nhận xác nhận và đáp ứng thanh toán?"}
    G -->|Không| X
    G -->|Đổi tập trước bàn giao| D
    G -->|Có| H["Bàn giao đúng tập; ghi bằng chứng và kết quả từng kiện"]
    H --> I["Tổng hợp vận đơn; lập bảng kê tiền và kiện còn lại"]
    I --> J["Bàn giao phần còn lại có xác nhận; đối soát"]
```

Nếu người nhận đổi tập chọn trước khi bàn giao, phải tính lại các điều kiện và số tiền. Nếu họ đổi ý sau khi đã nhận và xác nhận giao, đó không còn là sửa lựa chọn trước giao; cần nghiệp vụ trả/thu hồi theo quy trình thích hợp, có dấu vết và thẩm quyền riêng.

Một yêu cầu bị chặn không nhất thiết buộc toàn bộ chuyến giao dừng lại. Ví dụ, nếu người nhận chấp nhận nhận đủ và điều kiện giao đủ đạt, có thể thực hiện giao đủ theo quy tắc tương ứng. Nhưng không được tự tách sang nhiều giao dịch nhỏ để lách điều kiện cấm giao một phần.

## 11. Quy tắc trạng thái và các bất biến cần giữ

Các trạng thái dưới đây là cách gọi minh họa để BA thảo luận, không phải danh mục bắt buộc của một nền tảng.

| Cấp | Sau LG-01 trong ví dụ | Lưu ý |
|---|---|---|
| Kiện K01 | Đã giao | Có bằng chứng và tiền liên quan |
| Kiện K03 | Đã giao | Có bằng chứng và tiền liên quan |
| Kiện K02 | Chưa giao, chờ bàn giao lại điểm giữ | Chưa được coi là kho đã nhận lại |
| Lần giao LG-01 | Kết thúc, kết quả giao một phần | Chỉ kết luận cho lần giao này |
| Vận đơn VD-24071 | Đã giao một phần, còn việc xử lý | Không được đóng thành giao đủ |
| Đơn hàng liên quan | Hoàn thành một phần theo dữ liệu giao | Cần đối chiếu mô hình thương mại, không tự kết thúc đơn |

Các bất biến nghiệp vụ quan trọng:

- Một kiện không đồng thời nằm trong tập đã giao và tập nhân viên còn giữ ở cùng thời điểm hiệu lực.
- Tập giao thành công và tập không giao của một lần giao không giao nhau, và phải giải thích được toàn bộ tập kiện của lần đó.
- Không kiện nào ngoài phạm vi vận đơn hoặc phân công được ghi nhận giao theo quyết định này.
- Không có chuyện giao thành công thêm một kiện chỉ vì lặp sự kiện.
- Tiền thực thu, tiền đã nộp và tiền đã chuyển chủ hàng là các số liệu khác nhau, có liên hệ qua đối soát.
- Một khoản phí chỉ được thu số lần chính sách cho phép.
- Vận đơn chỉ được kết luận giao đủ khi toàn bộ tập phải giao đã giao thành công theo định nghĩa của dịch vụ, không phải khi lần giao gần nhất giao đủ số kiện đang mang theo.
- Việc đóng xử lý vận đơn sau khi đã hoàn phần còn lại không đồng nghĩa với “giao đủ”; kết quả giao và kết quả hoàn vẫn phải được giữ riêng.

## Sản phẩm mẫu: hồ sơ quyết định và kết quả VD-24071

**Đầu vào:** Dùng đúng dữ kiện phần 7.2: CH12, GLH-v4, TT-CH12-v3, vận đơn VD-24071 gồm K01/K02/K03 có tiền hàng 450.000/350.000/300.000 đồng; phí 60.000 đồng thu một lần tại lần giao thành công đầu. Không có trả trước hay nhóm đi cùng. Phiên bản được chốt lúc tiếp nhận, nhưng phải kiểm tra lệnh chặn mới trước bàn giao. Cả ba kiện được giao cho nhân viên LG-01 bằng bàn giao hợp lệ; người nhận chọn K01 và K03. Chính sách ví dụ cho phép giữ K02 để giao lại sau khi điểm giữ hàng xác nhận nhận lại.

**Sản phẩm đầu ra hoàn chỉnh:** Bảng dưới là hồ sơ kết quả mẫu khi toàn bộ điều kiện đã đạt; mỗi dòng chỉ được xác lập khi đã có sự kiện tương ứng, không phải kế hoạch được ghi trước thành kết quả.

| Bước | Quyết định hoặc chứng từ phải lưu | Kết quả hàng, tiền và trách nhiệm |
|---|---|---|
| 1. Tiếp nhận và xuất giao | Vận đơn liên kết phiên bản GLH-v4, TT-CH12-v3, bảng tiền phần 7.2 và nhật ký bàn giao ba kiện | Chưa kiện nào đã giao; nhân viên LG-01 giữ K01/K02/K03; chưa thu tiền |
| 2. Xét tập chọn trước bàn giao | Tập chọn K01/K03 thuộc phân công, không cắt nhóm; đủ quyền hiện tại; K02 có hướng giao lại; kiểm tra không có lệnh chặn hiệu lực | Cho thực hiện đúng tập này; COD phải thu 810.000 đồng; chưa coi là đã giao hoặc đã thu |
| 3. Giao và xác nhận | POD-LG01 ghi K01/K03, lựa chọn người nhận và tiền thực thu 810.000 đồng; bảng kê tách tiền hàng 750.000 và phí 60.000 đồng | K01/K03 đã giao; LG-01 kết thúc giao một phần; VD-24071 giao một phần; K02 vẫn do nhân viên giữ, còn 350.000 đồng chưa thu |
| 4. Nhận lại K02 tại điểm giữ | Bảng kê hàng chưa giao nêu K02, lý do và hướng giao lại; có quét bàn giao và xác nhận bên nhận | Chỉ sau xác nhận mới chuyển trách nhiệm K02 sang điểm giữ; không thay đổi tiền đã thu ở LG-01 |
| 5. Giao tiếp LG-02 | Phân công và bàn giao K02 hợp lệ; kiểm tra lại điều kiện hiện hành; người nhận xác nhận nhận K02, thanh toán 350.000 đồng và có POD của LG-02 | K02 đã giao; LG-02 giao đủ phần tồn; vận đơn giao đủ ba kiện; không thu phí lần hai |
| 6. Đối soát | Hai bảng kê LG-01/LG-02 liên kết bằng chứng, chứng từ nộp tiền và khoản phí tách riêng | Tổng thực thu 1.160.000 đồng = 1.100.000 tiền hàng + 60.000 phí; tiền nộp và tiền chuyển chủ hàng chỉ cập nhật khi có chứng từ thực tế, không tự suy từ thực thu |

Bộ quy tắc quyết định của hồ sơ là bốn lớp ở phần 1 và ma trận phần 4; tiêu chí Given–When–Then ở phần 12 kiểm chứng nhánh chính. Ba phép đối chiếu bắt buộc là: tập giao LG-01 = tập trên POD-LG01 = tập tính tiền hàng 750.000 đồng; tập chưa giao LG-01 chỉ gồm K02; tổng tiền hai lần không vượt hoặc thiếu 1.160.000 đồng khi cả ba kiện đều giao theo chính sách gốc.

**Vì sao chọn thiết kế này:**

1. Tách quyết định “được phép” khỏi sự kiện “đã giao/đã thu” để một lần kiểm quyền hoặc quét nhận diện không làm phát sinh kết quả giao giả.
2. Liên kết phiên bản và bảng tiền với hồ sơ quyết định để giải thích được quyền tại thời điểm giao, thay vì dùng một cờ hiện tại để viết lại quá khứ.
3. Tách tiền hàng, phí, tiền thực thu và tiền nộp để ngăn thu phí lặp ở LG-02 và không che lệch tiền nộp bằng cách sửa giá trị hàng.
4. Chỉ chuyển trách nhiệm K02 sau xác nhận bên nhận để việc kết thúc LG-01 không tạo ra một kiện “đã về kho” nhưng chưa ai nhận.

**Nhánh ngoại lệ độc lập:** Nếu trước bước 3 thiếu phân bổ tiền K03 hoặc mất mạng mà không có bộ điều kiện ngoại tuyến còn hiệu lực, chặn bàn giao mới; lưu lý do, không tạo POD thành công hay khoản thu giả. Nếu đã hoàn thành bước 3 hợp lệ rồi nhận lại cùng kết quả hoặc bản tin “đang đi giao” gửi chậm, giữ K01/K03 đã giao và tổng thu 810.000 đồng; lưu thao tác để đối chiếu, không cộng thêm tiền, không kéo lùi trạng thái. Nếu phát hiện xung đột sau một bàn giao ngoại tuyến được phép, giữ bằng chứng thực tế và mở ngoại lệ thay vì xóa lịch sử.

## 12. Tiêu chí nghiệm thu theo điều kiện cho phép

Dùng bộ dữ liệu VD-24071 ở phần 7, trừ khi ca nêu rõ thay đổi. Mỗi ca cần kiểm tra cả quyết định, tiền, trạng thái và dấu vết, không chỉ thông báo trên màn hình.

| Mã | Tiền điều kiện và thao tác | Kết quả phải quan sát được |
|---|---|---|
| AC-01 | GLH và TT-CH12-v3 cho phép; chọn K01, K03; mọi điều kiện đạt; thu đủ 810.000 đồng | Giao K01, K03; K02 chưa giao; LG-01 giao một phần; bảng kê ghi đúng 750.000 tiền hàng và 60.000 phí; có bằng chứng đúng tập |
| AC-02 | Đổi sang dịch vụ chỉ giao trọn vận đơn, giữ thỏa thuận cho phép | Chặn giao một phần trước bàn giao; nêu lý do dịch vụ không hỗ trợ; không tạo kết quả giao hoặc khoản thu mới |
| AC-03 | Dịch vụ hỗ trợ nhưng thỏa thuận không cho phép | Chặn dù người nhận đồng ý; không cho nhân viên tự ghi chú để vượt quyền |
| AC-04 | Chỉ cho tách theo kiện; người nhận muốn mở K01 lấy bớt | Chặn loại tách này; quyền kiểm hàng nếu có không thay thế quyền tách hàng |
| AC-05 | K01, K02 được bổ sung vào nhóm phải giao cùng; chọn K01, K03 | Chặn tập chọn vì thiếu K02 của nhóm; không tính đó là tập giao hợp lệ |
| AC-06 | Chọn K01, K03 nhưng bảng phân bổ tiền bị thiếu cho K03 | Không chốt COD theo tỷ lệ số kiện; yêu cầu bổ sung nguồn tiền được duyệt trước khi bàn giao |
| AC-07 | Số tiền cần thu 810.000 đồng; người nhận chỉ chấp nhận trả 750.000 đồng | Không chốt giao thành công theo điều kiện hiện tại; không tự miễn phí hoặc ghi thu khống |
| AC-08 | Sau AC-01, LG-02 giao K02 theo điều kiện hợp lệ | Chỉ thu thêm 350.000 đồng; không thu lại phí; vận đơn giao đủ khi bằng chứng K02 hợp lệ |
| AC-09 | Gửi lại cùng kết quả giao K01 của LG-01 | Không tăng số kiện hoặc tiền thu; giữ khả năng tra cứu thao tác lặp |
| AC-10 | Bản tin đang đi giao của K01 tới sau kết quả đã giao hợp lệ | Không hạ trạng thái đã giao; lưu và xử lý bản tin không phù hợp đúng quy tắc |
| AC-11 | K02 không đến điểm phát, nhưng thỏa thuận chỉ cho tách do người nhận từ chối | Không dùng quyền đó để tự xuất giao thiếu kiện; không gán lý do từ chối cho K02 |
| AC-12 | Trước bàn giao, nhận được lệnh chặn có hiệu lực và đúng phạm vi | Đánh giá lại và dừng việc bàn giao thuộc lệnh chặn; lưu nguồn, thời điểm và lý do |
| AC-13 | Mất mạng, không có dữ liệu tiền/thỏa thuận ngoại tuyến còn hiệu lực | Không cho phép quyết định giao một phần mới chỉ dựa trên ghi nhớ; chuyển phương án vận hành được quy định |
| AC-14 | Sau giao một phần, nhân viên trả K02 về điểm giữ nhưng bên nhận chưa xác nhận | K02 chưa được đánh dấu đã bàn giao về kho; tiếp tục thể hiện trách nhiệm người giữ hiện tại |
| AC-15 | Người nhận không nhận bất kỳ kiện nào | Ghi lần giao không thành công phù hợp lý do; không sinh kết quả giao thành công một phần |
| AC-16 | LG-01 giao một phần; K02 sau đó được chuyển hoàn và xác nhận hoàn xong | Đóng xử lý theo kết quả hỗn hợp giao/hoàn; không đổi K02 thành đã giao và không ghi vận đơn giao đủ |

Một tiêu chí dạng tình huống cho ca chính:

```gherkin
Given VD-24071 có các kiện K01, K02, K03 và chưa thu tiền
And GLH-v4 cùng TT-CH12-v3 cho phép chọn các kiện nguyên vẹn
And K01, K02, K03 đang do nhân viên của LG-01 giữ hợp lệ
And bảng phân bổ quy định 450.000, 350.000, 300.000 đồng tiền hàng
And phí 60.000 đồng được thu một lần ở lần giao thành công đầu
When người nhận chọn K01 và K03
Then hệ thống trình bày số tiền phải thu là 810.000 đồng
And chỉ cho chốt giao khi điều kiện thanh toán và bằng chứng được đáp ứng
And kết quả đã chốt phải gắn với K01, K03, không bao gồm K02
And K02 còn 350.000 đồng chưa thu, có hướng bàn giao lại để giao tiếp
And bảng kê không ghi nhận K02 là hàng đã giao hoặc tiền đã thu
```

## 13. Những quyết định BA cần chốt với vận hành và chủ hàng

Trước khi triển khai, hồ sơ nghiệp vụ phải trả lời rõ các câu hỏi sau:

- Dịch vụ nào, tuyến nào và loại đơn vị nào thực sự được giao một phần?
- Thỏa thuận chủ hàng được xác nhận ở đâu, phiên bản nào áp dụng cho vận đơn đang xử lý?
- Trường hợp người nhận chọn bớt và trường hợp thiếu kiện trước xuất giao có cùng quyền hay không?
- Tập kiện được phép chọn bị giới hạn bởi bộ hàng, ngưỡng hoặc điều kiện thương mại nào?
- Tiền phải thu được phân bổ bằng nguồn nào, ai được sửa và sửa ở thời điểm nào?
- Người nhận cần xác nhận điều gì, bằng chứng có phân biệt từng kiện không?
- Phần không giao do ai giữ, thời hạn xử lý và bước bàn giao tiếp theo là gì?
- Khi không có mạng, dữ liệu đã cũ, quét trùng hoặc cập nhật sai thứ tự, điều kiện nào chặn bàn giao và điều kiện nào mở ngoại lệ đối soát?
- Trạng thái lần giao, kiện, vận đơn và đơn hàng được tổng hợp thế nào để không biến giao một phần thành giao đủ hoặc thất bại toàn bộ?

Điểm cốt lõi: **giao một phần chỉ được thực hiện khi năng lực dịch vụ, quyền của chủ hàng và điều kiện của lần giao cùng khớp**. Phải nhận diện được phần đã giao, tính đúng khoản thu, giữ bằng chứng đúng phạm vi và tiếp tục kiểm soát phần còn lại. Một cờ “cho phép” đơn lẻ không thay thế được chuỗi điều kiện đó.


## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Chỉ kiểm cờ “chủ hàng cho phép” rồi bàn giao | Bỏ qua dịch vụ, tuyến hoặc đối tác không hỗ trợ; phát sinh cam kết không thực hiện được | Sai: thỏa thuận cho phép là đủ → Đúng: kiểm đồng thời năng lực dịch vụ, thỏa thuận và điều kiện lần giao theo ma trận phần 4 |
| Dùng quyền kiểm hàng để mở kiện lấy bớt sản phẩm | Đánh đồng hai quyền; hàng còn lại mất nhận diện và không có quy tắc thu tiền | Sai: cho chọn kiện là cho lấy bớt bên trong → Đúng: chỉ giao nguyên kiện; muốn tách bên trong phải có khả năng dịch vụ, thỏa thuận và quy trình mã hóa/đóng gói riêng |
| Chia COD theo tỷ lệ số kiện hoặc thu lại phí ở LG-02 | Giả định mọi kiện bằng giá và không lưu lần thu phí; thu sai người nhận, lệch đối soát | Sai: lấy 2/3 tổng COD → Đúng: cộng phân bổ của tập chọn, cộng phí theo điều kiện và kiểm tra lịch sử thu đã chấp nhận |
| Đánh dấu K02 đã về kho khi nhân viên kết thúc chuyến | Nhầm trạng thái lần giao với chuyển trách nhiệm giữ kiện; không xác định được người giữ khi thiếu hàng | Sai: kết thúc LG-01 là kho nhận lại → Đúng: giữ trách nhiệm nhân viên đến khi có quét và xác nhận nhận K02 của điểm giữ |
| Mỗi lần quét lại K01 lại cộng tiền hoặc dùng bản tin đến cuối làm trạng thái mới nhất | Không phân biệt thao tác với kết quả nghiệp vụ và thứ tự hiệu lực; tăng tiền giả hoặc hạ trạng thái đã giao | Sai: nhận bản tin là ghi đè/cộng dồn → Đúng: đối chiếu mã sự kiện, kiện, lần giao, kết quả đã chấp nhận và chuyển trạng thái hợp lệ; lưu bản tin lặp/gửi chậm nhưng không tạo kết quả thứ hai |
| Mất mạng thì cho giao theo trí nhớ, đồng bộ xung đột thì xóa kết quả | Không có quyền và bảng tiền ngoại tuyến còn hiệu lực; hệ thống che mất hàng đã bàn giao thực tế | Sai: cứ giao rồi sửa sau → Đúng: chặn quyết định mới khi thiếu điều kiện; nếu đã giao ngoại tuyến được phép, giữ bằng chứng, cô lập xung đột và mở hồ sơ xử lý |
| Nhân viên nộp thiếu thì giảm tiền hàng trên bảng kê cho khớp | Trộn tiền phải thu, thực thu và tiền nộp; mất dấu nguyên nhân lệch và trách nhiệm tài chính | Sai: sửa K01 từ 450.000 còn 440.000 đồng → Đúng: giữ nguồn phân bổ và chứng từ thu, ghi chênh lệch nộp 10.000 đồng nếu thực thu xác nhận 810.000 nhưng chỉ nộp 800.000; xác minh và điều chỉnh có thẩm quyền nếu có căn cứ |

## Bài thực hành

Dùng VD-24071 và chính sách gốc ở phần 7.2, trừ thay đổi được nêu riêng. Năm bài là **các nhánh độc lập**, không cộng dồn kết quả giữa các bài; mọi số tiền đều tính bằng đồng. Với tình huống chưa bàn giao, kết luận đủ điều kiện chỉ là cho xét/thực hiện, không phải kết quả đã giao.

1. **Tính tập giao và tiền thu:** Cả ba kiện đang do nhân viên LG-01 giữ hợp lệ, chưa thu lần nào, không có nhóm đi cùng; người nhận chọn K02/K03. Lập một dòng quyết định gồm quyền được xét, tiền hàng, phí, tổng phải thu, kiện còn lại và khoản chưa thu. Nêu hai bằng chứng còn phải có trước khi chốt thành công.
2. **Xét nhóm bắt buộc:** Thỏa thuận sửa riêng cho bài này quy định K01/K02 phải đi cùng, các điều kiện khác giữ nguyên. So sánh hai đề nghị chưa bàn giao: chỉ nhận K03 và nhận K01/K03. Lập bảng hai dòng nêu vi phạm nhóm hay không, COD dự kiến nếu tập hợp lệ, các điều kiện còn phải kiểm tra và hướng xử lý tập không hợp lệ.
3. **Kiểm soát quyền chưa xác minh:** Hồ sơ chính thức ghi không cho giao một phần; người nhận chọn K01/K03, nhân viên nói chủ hàng đã nhắn đồng ý nhưng chưa có xác thực. Viết kết luận cho thời điểm hiện tại và danh sách tối thiểu bốn dữ kiện phê duyệt cần kiểm chứng trước khi đánh giá lại. Không soạn hay gửi yêu cầu ra ngoài; chỉ thiết kế hồ sơ nghiệp vụ.
4. **Đối soát lệch sau bàn giao:** K01/K03 đã giao hợp lệ ở LG-01, POD và xác nhận thanh toán đều là 810.000 đồng; nhân viên chỉ nộp 800.000 đồng và muốn giảm K01 xuống 440.000 đồng. Viết bảng tiền hàng/phí/thực thu/đã nộp/chênh lệch, phân loại vấn đề và nêu bản ghi phải giữ nguyên cùng bước xử lý tiếp theo. K02 chưa giao trong bài này.
5. **Tổng hợp qua hai lần giao và nhật ký bất thường:** K01/K03 đã giao hợp lệ, thu 810.000 đồng ở LG-01. LG-02 chỉ mang K02; lần này có bộ điều kiện ngoại tuyến được cấp đúng vận đơn, còn hiệu lực trong suốt bàn giao và cho phép giao K02 theo bảng tiền gốc. Người nhận xác nhận nhận K02, trả đúng tiền và có POD hợp lệ lưu chờ gửi. Khi kết nối lại không có xung đột quyền, nhưng cùng kết quả K02 gửi hai lần và bản tin “đang đi giao K01 ở LG-01” đến muộn. Lập bảng kết quả cuối của ba kiện, hai lần giao, vận đơn và tổng thu; viết ba tiêu chí Given–When–Then cho giao K02 ngoại tuyến, kết quả trùng và bản tin sai thứ tự. Nêu cách xử lý nếu thay riêng giả định “không có xung đột quyền” bằng phát hiện một xung đột khi đồng bộ.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Tập K02/K03:** Có thể xét giao một phần vì chọn nguyên kiện và không cắt nhóm. Tiền hàng = 350.000 + 300.000 = 650.000 đồng; phí lần đầu = 60.000 đồng; tổng phải thu = **710.000 đồng**. K01 còn 450.000 đồng chưa thu. Trước khi chốt phải có xác nhận tập nhận/tiền và bằng chứng đáp ứng thanh toán, bàn giao đúng K02/K03; vượt qua kiểm quyền chưa chứng minh đã nhận hàng hoặc đã trả tiền.
2. **Quy tắc nhóm:** Chỉ nhận K03 không cắt nhóm vì K01/K02 cùng nằm ngoài tập giao; COD dự kiến = 300.000 + 60.000 = **360.000 đồng** khi chưa thu trước. Còn phải kiểm quyền hiện tại, người giữ, tiền, xác nhận/bằng chứng và phương án cho K01/K02. Chọn K01/K03 cắt nhóm K01/K02, nên chặn tập này, không trình một số COD như khoản được phép thu. Có thể đề xuất chọn lại tập đúng nhóm để đánh giá từ đầu; không tự thêm K02 vào tập người nhận đã chọn.
3. **Chưa có quyền hợp lệ:** Không bàn giao một phần dựa trên lời kể và không giao trước để bổ sung phê duyệt sau. Hồ sơ cần người yêu cầu/người có thẩm quyền, vận đơn và tập kiện, loại thay đổi được duyệt, số tiền hoặc bảng tiền sau thay đổi, thời điểm/hiệu lực và liên kết phiên bản, bằng chứng xác thực theo kênh chấp nhận. Dù xác thực được chủ hàng, vẫn phải kiểm dịch vụ và các điều kiện khác vì phê duyệt riêng không tạo ra năng lực vận hành chưa có.
4. **Phân loại lệch nộp:** Tiền hàng đã thu 750.000; phí 60.000; tổng thực thu xác nhận 810.000; đã nộp 800.000; thiếu nộp = **10.000 đồng**. K02 vẫn còn 350.000 đồng chưa thu do chưa giao, không phải khoản thiếu nộp. Giữ bảng phân bổ K01 = 450.000, POD, chứng từ thu và nộp; mở đối soát, kiểm phương thức nộp và chứng từ trước khi kết luận nguyên nhân. Không sửa tiền hàng để khớp vì sẽ biến lệch nộp thành sai nguồn phải thu; điều chỉnh thực sự phải có lý do và thẩm quyền riêng.
5. **Kết quả tổng hợp:** K01/K03 đã giao theo LG-01; K02 đã giao theo LG-02 khi kết quả và POD được chấp nhận sau đồng bộ. LG-01 vẫn mang kết quả lịch sử giao một phần; LG-02 giao đủ phần tồn; VD-24071 giao đủ cả ba kiện. Chỉ thu thêm 350.000 đồng, không thu lại phí; tổng thực thu = 810.000 + 350.000 = **1.160.000 đồng**. Ba tiêu chí mẫu:
   - Given bộ điều kiện ngoại tuyến còn hiệu lực và K02 thuộc quyền giữ của LG-02, When giao K02, thu 350.000 đồng, có POD và đồng bộ không xung đột, Then chấp nhận kết quả K02 và tổng hợp vận đơn giao đủ; trước khi gửi phải thể hiện kết quả thực tế đang chờ đồng bộ, không coi là chưa hề giao.
   - Given kết quả K02 đã chấp nhận, When nhận lại cùng kết quả của LG-02, Then vẫn chỉ một kết quả bàn giao và 350.000 đồng thu ở LG-02; giữ dấu thao tác lặp để tra cứu, không cộng thu lần hai.
   - Given K01 đã giao hợp lệ theo LG-01, When bản tin đang đi giao của LG-01 đến chậm, Then không hạ trạng thái K01 và không mở lại khoản phải thu; lưu bản tin để đối chiếu quan hệ sự kiện.
   Nếu phát hiện xung đột quyền sau bàn giao ngoại tuyến, giữ POD, tiền thực tế và nhật ký, gắn hồ sơ ngoại lệ để người có thẩm quyền đối chiếu. Không xóa việc K02 đã bàn giao hoặc khẳng định hệ thống đã chấp nhận giao đủ khi xung đột chưa giải quyết, vì hàng không tự quay lại tay nhân viên.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao người nhận đồng ý nhận ít hơn và trả tiền ngay vẫn chưa đủ để được giao một phần?
2. Quyền chọn kiện nguyên vẹn có bao gồm quyền mở kiện lấy bớt sản phẩm không? Cần làm rõ điều gì nếu nghiệp vụ muốn hỗ trợ cả hai?
3. Khi màn hình ghi “2/3 kiện”, BA phải xác định mẫu số nào để không kết luận nhầm vận đơn đã hoàn tất?
4. Lệnh chặn có hiệu lực đến trước bàn giao và thay đổi thỏa thuận nhận được sau một bàn giao hợp lệ phải được xử lý khác nhau thế nào?
5. Vì sao quét nhận diện kiện, POD và bảng kê COD không thay thế hoàn toàn cho nhau?
6. Nếu phần chưa giao đã hoàn xong thay vì giao tiếp, có được đổi vận đơn thành “giao đủ” để đóng hồ sơ không? Vì sao?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Sự đồng ý của người nhận không thay quyền của chủ hàng hoặc khả năng dịch vụ. Còn phải kiểm tập chọn, phân bổ tiền, bằng chứng và phương án phần còn lại vì một tập nhận hợp ý khách vẫn có thể cắt bộ hàng hoặc không được tuyến giao hỗ trợ.
2. Không. Cần mô tả riêng đơn vị được tách, quyền kiểm/mở kiện, nhận diện phần còn lại, đóng gói, tiền phân bổ và bằng chứng; kiện nguyên vẹn có mã riêng khác với một số sản phẩm vừa lấy ra bên trong.
3. Phải phân biệt tổng kiện phải giao của vận đơn với số kiện mang đi trong lần này. Nhận đủ tập của lần giao không chứng minh nhận đủ vận đơn nếu còn kiện ở điểm khác hoặc lần khác chưa giao.
4. Trước bàn giao phải đánh giá lại lệnh chặn đúng phạm vi và hiệu lực để dừng phần bị chặn. Thay đổi đến sau bàn giao hợp lệ không được viết lại quá khứ; giữ phiên bản và bằng chứng quyết định gốc, mở hồ sơ xử lý nếu có tranh chấp vì trách nhiệm cần dựa vào điều kiện tại lúc thực hiện.
5. Quét chứng minh thao tác nhận diện, POD chứng minh bàn giao đúng tập được xác nhận, bảng kê COD thể hiện tiền liên quan và phục vụ đối soát. Không bản nào tự chứng minh đầy đủ hai việc còn lại; liên kết vận đơn/lần giao/kiện và tham chiếu thanh toán mới giúp phát hiện hàng đúng nhưng tiền sai hoặc ngược lại.
6. Không. Có thể đóng xử lý với kết quả hỗn hợp giao/hoàn sau khi đủ xác nhận, nhưng kiện hoàn không trở thành kiện đã giao. Giữ kết quả hai luồng riêng để báo cáo hoàn thành dịch vụ không làm sai tỷ lệ giao hoặc khoản tiền chưa thu do không giao.

</details>

## Checklist nghiệm thu

- [ ] Ma trận có ca dịch vụ không hỗ trợ dù thỏa thuận cho phép và ca dịch vụ hỗ trợ nhưng thỏa thuận không cho phép; cả hai chặn trước bàn giao.
- [ ] Loại tách theo kiện, lấy bớt trong kiện và xuất giao thiếu tập kiện có điều kiện riêng; không suy quyền từ quyền kiểm hàng.
- [ ] Mỗi quyết định liên kết đúng vận đơn, chủ hàng, dịch vụ, phạm vi, phiên bản và kiểm tra lệnh chặn trước bàn giao.
- [ ] Tập chọn thuộc phân công và người giữ hợp lệ; không cắt nhóm đi cùng; tập rỗng không tạo kết quả giao một phần.
- [ ] COD lấy từ bảng phân bổ được duyệt; tiền hàng/phí tách riêng; kiểm thử lần giao tiếp không thu lại phí đã thu đúng một lần.
- [ ] POD thể hiện đúng tập nhận và xác nhận tiền; bảng kê COD cùng tập với kết quả kiện, không mặc định chữ ký là nhận đủ vận đơn.
- [ ] Phần còn lại có lý do, người giữ, hướng xử lý và thời hạn theo thỏa thuận; chỉ chuyển trách nhiệm khi bên nhận xác nhận bàn giao.
- [ ] Gửi lại cùng kết quả không tăng số kiện giao, tiền thu hoặc số lần thu phí; vẫn tra được thao tác lặp.
- [ ] Bản tin cũ đến muộn không kéo lùi kết quả đã giao hợp lệ; lý do không áp dụng được lưu để đối chiếu.
- [ ] Ca mất mạng kiểm được bộ điều kiện còn hiệu lực; thiếu điều kiện thì chặn bàn giao mới, xung đột sau giao hợp lệ thì giữ bằng chứng và mở ngoại lệ.
- [ ] Đối soát tách phải thu, thực thu, đã nộp và chuyển chủ hàng; lệch nộp không được sửa ngược tiền hàng hoặc POD để khớp.
- [ ] Khi giao tiếp toàn bộ phần tồn thì vận đơn có thể giao đủ; khi hoàn phần tồn thì đóng theo kết quả hỗn hợp, không đổi hàng hoàn thành đã giao.

## Tài liệu tham khảo

Các nguồn chuẩn dưới đây hỗ trợ cách nhận diện hàng, mô tả chỉ dẫn và trao đổi bằng chứng. Quyền giao một phần, hiệu lực thỏa thuận và cách phân bổ COD trong bài là **quy tắc dịch vụ giả định**, không phải quyền mặc nhiên do các chuẩn này cấp và không phải tư vấn pháp lý.

1. [GS1 — EPCIS và Core Business Vocabulary](https://www.gs1.org/standards/epcis): Tra cứu mô hình sự kiện, ngữ cảnh bước nghiệp vụ, thời điểm và địa điểm để thiết kế nhật ký kiểm chứng điều kiện và bàn giao; không xem thứ tự nhận bản tin là thứ tự nghiệp vụ.
2. [GS1 — Serial Shipping Container Code (SSCC)](https://www.gs1.org/standards/id-keys/sscc): Tra cứu nhận diện đơn vị logistics khi quy định tập kiện được giao riêng và liên kết quét với bằng chứng. SSCC là một lựa chọn theo mô hình áp dụng, không đồng nhất mã kiện với mã đơn hàng hoặc vận đơn.
3. [UNECE — UN/CEFACT](https://unece.org/trade/uncefact): Tra cứu Buy-Ship-Pay Reference Data Model và mô hình dữ liệu vận tải liên quan để đối chiếu vai trò các bên, chỉ dẫn vận chuyển, đơn vị hàng và thông tin giao nhận; dùng làm khung mô tả phạm vi thỏa thuận, không thay cho chính sách đã được chủ hàng và đơn vị vận chuyển chấp thuận.
