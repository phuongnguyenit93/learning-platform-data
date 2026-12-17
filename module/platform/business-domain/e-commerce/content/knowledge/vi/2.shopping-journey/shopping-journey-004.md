# Phân tích hành trình khách vãng lai và khách có tài khoản

> Khách vãng lai vẫn có thể tạo một giao dịch có đầy đủ cam kết về hàng, tiền và hậu mãi dù không có hồ sơ đăng nhập. Nguyên tắc cốt lõi là tách danh tính tài khoản khỏi chủ thể của đơn: đăng nhập, đăng ký hay gắn đơn vào tài khoản không được tự tạo thêm đơn, giữ thêm hàng, thu thêm tiền hoặc làm mất quyền lợi đã chốt.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt dữ liệu và bằng chứng cần có ở từng chặng mua hàng của khách vãng lai và khách có tài khoản.
- Xác định điều kiện tiếp tục giao dịch khi khách đăng nhập giữa lúc chọn hàng, chốt đơn hoặc theo dõi đơn đã mua.
- Đặc tả kết quả gộp giỏ, kiểm tra ưu đãi, giữ tồn và gửi lại yêu cầu mà không đánh đồng tài khoản với giao dịch.
- Tính quyền hoàn một phần từ bản chốt dòng hàng, độc lập với việc khách có tài khoản hay không.
- Viết tiêu chí nghiệm thu cho chuyển đổi trạng thái khách, tranh sản phẩm cuối và tra cứu đơn đúng phạm vi.

## 1. Hai hành trình khác nhau ở đâu?

### 1.1. Khách vãng lai không đồng nghĩa với khách không thể nhận diện giao dịch

Trong bài này, **khách vãng lai** là người mua chưa đăng nhập tài khoản khi thực hiện giao dịch. Cửa hàng có thể vẫn có phiên duyệt, giỏ tạm, thông tin liên hệ được khách cung cấp và mã đơn. Những dữ liệu đó phục vụ tiếp tục giao dịch; chúng không tự chứng minh người đang cầm một mã đơn có quyền xem hoặc sửa toàn bộ đơn.

**Khách có tài khoản** là người đã xác thực để sử dụng một hồ sơ theo thiết kế của cửa hàng. Hồ sơ có thể có sổ địa chỉ, giỏ được lưu, hạng thành viên, ưu đãi và lịch sử đơn được phép xem. Tuy nhiên:

- Có tài khoản không chứng minh một đơn đã thu tiền.
- Đăng nhập thành công không làm giỏ đang xem trở thành đơn đã chấp nhận.
- Email tài khoản trùng email trên đơn không tự chứng minh người đó có quyền nhận đơn vào lịch sử.
- Đăng xuất không hủy đơn, không giải phóng một giữ chỗ còn hiệu lực và không hủy quyền được hoàn tiền.

Cần xác định trạng thái tại **mỗi sự kiện**, không dán một nhãn cố định cho cả đời khách. Một người có thể chọn hàng khi chưa đăng nhập, đăng nhập trước chốt đơn, mua xong rồi mới tạo tài khoản, hoặc mua một đơn khác dưới hình thức vãng lai.

### 1.2. So sánh theo quyết định nghiệp vụ

| Chặng/đối tượng | Khách vãng lai | Khách có tài khoản | Điều không được suy diễn |
|---|---|---|---|
| Khám phá sản phẩm | Xem thông tin công khai; giá có thể phụ thuộc điều kiện đã xác định | Có thể thấy giá hoặc ưu đãi dành riêng sau khi đủ điều kiện | Giá hiển thị là một cam kết giữ hàng |
| Giỏ hàng | Thường gắn với phiên hoặc dấu nhận diện giỏ | Có thể lưu theo tài khoản, dùng lại ở thiết bị khác | Giỏ lưu lâu có giá và tồn luôn còn đúng |
| Thông tin liên hệ | Khách nhập cho lần mua; có cơ chế xác minh theo thao tác | Có thể lấy từ hồ sơ nhưng vẫn cần xác nhận thông tin áp dụng cho đơn | Địa chỉ mặc định luôn là địa chỉ muốn nhận đơn này |
| Ưu đãi | Dùng chương trình công khai nếu thỏa điều kiện | Có thể có thêm quyền thành viên hoặc mã được cấp | Cứ đăng nhập là được cộng mọi ưu đãi |
| Xác nhận mua | Phải có phiên bản giỏ, điều kiện giao dịch và đầu mối liên hệ | Cùng yêu cầu, có thêm liên kết với tài khoản đã xác thực | Tài khoản thay thế bằng chứng chấp nhận mua |
| Theo dõi đơn | Đi qua luồng tra cứu có kiểm soát cho đúng đơn | Xem đơn trong phạm vi được liên kết hợp lệ | Biết số điện thoại hay mã đơn là đủ xem mọi thông tin |
| Hậu mãi | Có cách yêu cầu hủy/trả, chứng minh quyền liên quan đến đơn | Có thể khởi tạo từ lịch sử mua sau xác thực | Khách vãng lai phải đăng ký mới được xét quyền đã cam kết |
| Hoàn tiền | Theo giao dịch và chính sách của đơn | Cũng theo giao dịch và chính sách của đơn | Đăng nhập làm thay đổi người nhận hoặc nơi hoàn |

Khác biệt nên được mô tả bằng **khả năng, điều kiện và bằng chứng**. Câu “khách thành viên đi nhanh hơn” chưa đủ để xây dựng luồng: nhanh hơn nhờ lấy địa chỉ có sẵn, xác thực trước, hay bỏ hẳn bước xác nhận nào? Bước rút ngắn không được làm mất việc khách biết và chấp nhận đúng điều kiện của lần mua.

## 2. Những đối tượng phải tách biệt

### 2.1. Bảng liên kết tối thiểu cho bản phân tích

| Đối tượng | Mục đích | Dữ kiện cần giữ để giải thích hành trình |
|---|---|---|
| Phiên duyệt | Tiếp tục tương tác trên một trình duyệt/thiết bị trong phạm vi thiết kế | Dấu phiên, thời hạn, trạng thái đăng nhập; không coi là một cá nhân chắc chắn |
| Giỏ | Lưu các lựa chọn mua đang thay đổi | Mã giỏ, phiên bản, từng dòng với chào bán/biến thể, lượng, lựa chọn giao |
| Tài khoản | Quản lý quyền truy cập và quyền lợi hồ sơ | Mã tài khoản, trạng thái xác thực, quyền thành viên có căn cứ |
| Phiên chốt đơn | Gom điều kiện khách sắp chấp nhận | Phiên bản giỏ nguồn, bản tính tiền, liên hệ, địa chỉ áp dụng, thời hạn |
| Đơn và dòng đơn | Ghi cam kết mua đã được chấp nhận theo quy tắc | Mã đơn, các dòng, giá/ưu đãi đã chốt, chủ thể bán, lịch sử sự kiện |
| Phân bổ giữ hàng | Bảo vệ lượng đang được cam kết | Dòng, nguồn hàng/kho, lượng, thời hạn và kết quả chuyển trạng thái |
| Giao dịch tiền | Theo dõi thu/hoàn riêng với hành vi đăng nhập | Mã giao dịch gốc, số tiền, trạng thái có bằng chứng, liên kết nghĩa vụ |
| Liên kết đơn–tài khoản | Cho phép tài khoản xem hoặc quản lý đúng đơn | Đơn được liên kết, tài khoản, bằng chứng xác minh và phạm vi quyền |

Đây là các đối tượng nghiệp vụ cần phân biệt, không phải yêu cầu mỗi đối tượng bắt buộc là một bảng dữ liệu. Sơ đồ kỹ thuật có thể khác nhưng vẫn phải trả lời được: **cái gì thay đổi khi khách đăng nhập và cái gì phải giữ nguyên?**

### 2.2. Đặc biệt lưu ý hai thông tin dễ bị dùng sai

**Thông tin liên hệ trên đơn** dùng để thực hiện cam kết của lần mua. **Thông tin hồ sơ hiện tại** dùng cho những lần tương tác theo tài khoản. Nếu khách sửa địa chỉ trong hồ sơ sau khi đơn đang giao, không tự đổi địa chỉ của đơn cũ. Thay đổi giao nhận của đơn đang chạy phải theo một yêu cầu riêng, có kết quả chấp nhận hoặc từ chối và có thông báo rõ.

Tương tự, tài khoản bị khóa truy cập không làm một giao dịch chưa giải quyết tự biến mất. Bản phân tích phải có đầu mối xử lý các nghĩa vụ còn mở qua luồng phù hợp, không buộc hệ thống trả sai trạng thái “không tồn tại đơn” chỉ vì không vào được màn hình lịch sử.

## 3. Thiết kế hành trình khách vãng lai

### 3.1. Từ chọn hàng đến chốt đơn

1. **Khám phá:** khách thấy đủ thông tin về biến thể, giá, điều kiện ưu đãi, khả năng giao và hạn chế quan trọng. Những thông tin chưa biết, như phí giao khi chưa có địa chỉ, được trình bày là có điều kiện chứ không phải bằng không.
2. **Tạo giỏ:** lưu đúng chào bán/biến thể và lượng khách muốn mua. Chưa có quy tắc giữ hàng thì không báo “đã giữ cho bạn” chỉ vì sản phẩm nằm trong giỏ.
3. **Bổ sung liên hệ và giao nhận:** chỉ thu thập thông tin cần cho loại giao dịch; ghi rõ cách khách sẽ theo dõi lần mua. Đối với dòng số, cần xác định người nhận quyền chứ không chỉ sao chép mẫu địa chỉ giao kiện.
4. **Tính lại trước xác nhận:** kiểm giá, ưu đãi, phí và khả năng đáp ứng theo đúng phiên bản giỏ. Nếu có thay đổi quan trọng, khách cần thấy kết quả mới và xác nhận lại theo quy tắc đã công bố.
5. **Chấp nhận đặt hàng:** nhận diện ý định chốt giao dịch để xử lý gửi lại. Việc chưa có mã tài khoản không phải lý do bỏ chống tạo đơn trùng.
6. **Thanh toán và đáp ứng:** theo dõi khoản tiền, lượng giữ và kết quả giao từng dòng. Hình thức vãng lai không làm các chiều này đơn giản thành một trạng thái “thành công”.

### 3.2. Sau mua phải có một lối quay lại

Một người mua vãng lai có thể đóng trình duyệt, thay thiết bị hoặc làm mất trang kết quả. Cần xác định cách tìm lại **đúng đơn** bằng cơ chế được cửa hàng chấp nhận: chẳng hạn liên kết tra cứu có phạm vi/thời hạn, hoặc quy trình xác minh quyền liên quan qua thông tin liên hệ. Chi tiết xác thực thuộc thiết kế hệ thống; yêu cầu nghiệp vụ phải nêu kết quả và giới hạn:

- Khách đã xác minh cho đơn O chỉ xem hoặc yêu cầu thao tác trong phạm vi O; không từ đó liệt kê mọi đơn có cùng email/số điện thoại.
- Không xác minh được thì không trả dữ liệu nhạy cảm của đơn; có hướng xử lý tiếp theo thay vì gợi ý dò các mã khác.
- Yêu cầu thay đổi liên hệ dùng để xác minh phải được xử lý riêng; không cho phép chỉ nhập một địa chỉ nhận tin mới là chuyển toàn bộ quyền quản lý đơn sang đó.
- Khi tra cứu không thành công, thông báo không nên tiết lộ cho người chưa được phép toàn bộ thông tin để thử lại.
- Kết quả thu/hoàn chưa rõ vẫn được đối soát bằng giao dịch gốc dù trang kết quả của khách đã đóng.

Không chọn cơ chế xác thực chỉ bằng câu “gửi OTP” rồi coi toàn bộ luồng đã rõ. Cần nêu thao tác nào cần xác minh, bằng chứng có hiệu lực cho phạm vi nào, hết hiệu lực xử lý ra sao và trường hợp mất đầu mối liên hệ được chuyển đến đâu. Không ghi giá trị mã xác minh hay bí mật truy cập vào nhật ký nghiệp vụ minh họa cho người không cần biết.

## 4. Thiết kế hành trình khách có tài khoản

### 4.1. Hồ sơ giúp điền trước, không quyết định thay khách

Sau đăng nhập, cửa hàng có thể đưa giỏ đã lưu, địa chỉ và quyền lợi thành viên vào hành trình. Mỗi mục vẫn có điều kiện:

| Tiện ích | Quy tắc cần xác định | Trường hợp dễ sai |
|---|---|---|
| Chọn địa chỉ có sẵn | Khách chọn/xác nhận địa chỉ áp dụng cho đơn; kiểm vùng phục vụ lại | Địa chỉ mặc định cũ làm giao nhầm |
| Dùng giá thành viên | Xác minh hạng/điều kiện, thời điểm áp giá và quyền kết hợp | Giá cũ trong giỏ được giữ vô hạn dù chương trình kết thúc |
| Áp mã cá nhân | Kiểm người được cấp, số lượt còn lại và phạm vi hàng | Đổi từ khách vãng lai sang tài khoản làm mã bị dùng hai lần |
| Lưu giỏ đa thiết bị | Quy tắc phiên bản và kết quả khi hai thiết bị cùng sửa | Một thiết bị vô tình ghi đè lượng mới của thiết bị còn lại |
| Xem lịch sử | Chỉ hiển thị đơn có liên kết hợp lệ với hồ sơ | Nhập email vào tài khoản là thấy toàn bộ đơn cũ của người khác |
| Mua lại | Tạo lựa chọn mua mới từ đơn cũ, kiểm giá/tồn/điều kiện hiện tại | Sao chép cả giá, mã ưu đãi và trạng thái đã thanh toán của đơn cũ |

Sổ địa chỉ là một tiện ích riêng với thông tin giao nhận đã chốt trên đơn. Giỏ lưu là một tiện ích riêng với tài nguyên giữ hàng. Lịch sử mua là một tiện ích riêng với bằng chứng quyền xem. Khi tách các quan hệ này, hành vi đăng nhập mới không có tác dụng phụ ngoài ý muốn.

### 4.2. Cùng một tài khoản không có nghĩa mọi yêu cầu là gửi lại

Hai phiên của cùng tài khoản có thể là hai lần mua độc lập. Ngược lại, một ý định mua có thể đi qua trước và sau đăng nhập. Vì vậy:

- Không gộp mọi yêu cầu có cùng tài khoản thành một đơn.
- Không tạo lại một đơn chỉ vì định danh phiên duyệt đã thay đổi sau đăng nhập.
- Phân biệt mã nhận diện yêu cầu chốt với mã tài khoản, mã giỏ và mã giao dịch tiền.
- Với cùng mã yêu cầu và cùng nội dung hợp lệ, trả về giao dịch/tiến độ cũ; với cùng mã nhưng nội dung khác, xử lý xung đột thay vì âm thầm sửa đơn cũ.

Hồ sơ đăng nhập hỗ trợ xác định phạm vi của người mua, không thay thế định danh của mỗi ý định đặt hàng.

## 5. Chuyển từ vãng lai sang tài khoản ở giữa hành trình

### 5.1. Chọn rõ thời điểm và đối tượng đang được chuyển

```mermaid
flowchart TD
    A["Khách đang dùng giỏ vãng lai"] --> B["Khách chọn đăng nhập"]
    B --> C["Xác thực tài khoản theo luồng của cửa hàng"]
    C --> D{"Đã phát sinh cam kết đơn cho giỏ này chưa?"}
    D -->|Chưa| E["Đối chiếu giỏ vãng lai với giỏ tài khoản"]
    E --> F["Lập giỏ kết quả và kiểm giá, ưu đãi, tồn"]
    F --> G["Cho khách xác nhận nội dung mua mới"]
    G --> H["Tiếp tục đúng ý định chốt, không tạo trùng"]
    D -->|Đã có| I["Giữ nguyên đơn, tiền và phân bổ đã chốt"]
    I --> J["Xác minh quyền liên kết đơn với tài khoản"]
    J --> K["Cấp phạm vi xem hoặc quản lý được chấp nhận"]
```

Sơ đồ không yêu cầu đăng nhập ở mọi luồng. Nhánh “đã có đơn” không quay về gộp giỏ của đơn đó, vì giỏ đã chuyển thành một cam kết cần bảo toàn lịch sử. Nếu khách muốn mua thêm thì tạo một ý định mua mới hoặc xử lý sửa đơn theo luồng riêng đã được thiết kế.

### 5.2. Gộp giỏ là quyết định nghiệp vụ, không chỉ là nối hai danh sách

Giả định cửa hàng cho phép người mua lựa chọn gộp giỏ vãng lai vào giỏ tài khoản. Tối thiểu phải xác định:

1. **Cùng một dòng nghĩa là gì?** Không chỉ cùng sản phẩm cha; còn biến thể, chào bán/nhà bán, cấu hình hoặc người nhận quyền nếu liên quan. Hai dòng cùng SKU nhưng khác khắc tên có thể không gộp được.
2. **Lượng sau gộp là gì?** Cộng lượng, ưu tiên giỏ hiện tại hay hỏi khách? Không tự chọn một cách cho mọi loại hàng.
3. **Giá và ưu đãi nào còn hợp lệ?** Bản tính của cả hai giỏ là dữ kiện trước đó. Giỏ kết quả phải được kiểm theo phạm vi, thứ tự, quyền kết hợp và điều kiện hiện tại.
4. **Giữ chỗ cũ xử lý thế nào?** Nếu có giữ thực sự, chuyển/gắn tài nguyên đúng một lần hoặc hoàn tác theo quy tắc; không giữ thêm một lượt chỉ vì giỏ đổi chủ thể liên kết.
5. **Một phần không thể đáp ứng thì sao?** Không âm thầm giảm lượng rồi vẫn báo gộp hoàn toàn. Chỉ rõ dòng bị thay đổi và yêu cầu quyết định tiếp.
6. **Hai thiết bị cùng thao tác thì sao?** Giỏ kết quả phải có phiên bản/căn cứ; một lần lưu từ màn hình cũ không được làm mất thay đổi mới mà khách không biết.

**Ví dụ độc lập về gộp giỏ:** giỏ vãng lai có 1 áo xanh cỡ M và 1 áo đen cỡ L; giỏ tài khoản có 2 áo xanh cỡ M. Chính sách giả định là cộng lượng các dòng trùng chào bán/biến thể, không vượt lượng được phép chốt. Kết quả mong muốn là 3 áo xanh M và 1 áo đen L. Nếu áo xanh M hiện chỉ có thể bán 2, kết quả là có xung đột lượng cần khách giải quyết, không phải tự biến dòng thành 2 rồi trừ một chiếc khỏi cam kết của một đơn cũ.

Ví dụ này chưa phát sinh đơn/thu tiền/giữ chỗ và không cộng vào ví dụ tính tiền ở phần sau.

### 5.3. Đăng ký sau mua không tự động nhận mọi đơn cùng liên hệ

Khách vừa mua vãng lai có thể được mời tạo tài khoản để thuận tiện theo dõi. Phải tách hai việc:

- **Tạo hồ sơ:** thiết lập phương thức truy cập và thông tin hồ sơ theo điều kiện của cửa hàng.
- **Liên kết đơn:** xác minh rằng tài khoản được phép xem/quản lý đúng đơn vừa mua và ghi nhận phạm vi đó.

Không phải lúc nào việc thứ nhất cũng đủ bằng chứng cho việc thứ hai. Khi liên kết thành công, đơn vẫn cùng mã, dòng hàng, giá, nghĩa vụ thu/hoàn và lịch sử giao. Không tạo một bản đơn “thành viên” mới để thay bản “vãng lai”, không áp lại giá thành viên lên một giao dịch đã chốt nếu không có chính sách điều chỉnh riêng.

## 6. Ví dụ hoàn chỉnh: mua vãng lai, tạo tài khoản rồi trả một phần

### 6.1. Dữ kiện và chính sách giả định

Cửa hàng Minh Lam cho phép mua vãng lai và mua bằng tài khoản. Dữ kiện của riêng tình huống này:

- Dòng L1: 2 mũ M xanh, 250.000 đồng/chiếc; kho có đủ 2 chiếc cho đơn này.
- Dòng L2: 1 bình K trắng, 400.000 đồng; kho có đủ hàng.
- Mã PUBLIC10 giảm 10% tiền hàng của cả hai dòng, không có trần và không giảm phí giao.
- Phí giao cố định của đơn là 30.000 đồng, cửa hàng giao đủ hai dòng trong một kiện.
- Giá ví dụ đã là giá dùng để tính tiền phải trả; không cộng thêm thuế/phí khác.
- Không tính lại ưu đãi của hàng giữ lại khi trả một phần. Mũ được trả trong nhánh này đủ điều kiện và không hoàn phí giao vì đơn đã được giao đủ theo cam kết.
- Giỏ không giữ hàng. Cửa hàng giữ hàng ở lúc tiếp nhận yêu cầu chốt và chỉ chấp nhận đơn khi giữ đủ; thu tiền được khởi tạo sau đó theo luồng thanh toán.
- Khách được phép yêu cầu trả dù không tạo tài khoản. Việc liên kết tài khoản chỉ làm thuận tiện truy cập, không tạo quyền hậu mãi mới hoặc xóa quyền đã có.

### 6.2. Bản tính tiền đã chốt

| Dòng/thành phần | Giá trước giảm | Giảm phân bổ | Tiền khách phải trả |
|---|---:|---:|---:|
| L1: 2 mũ M xanh | 500.000 | 50.000 | 450.000 |
| L2: 1 bình K trắng | 400.000 | 40.000 | 360.000 |
| Phí giao | 30.000 | 0 | 30.000 |
| **Tổng** | **930.000** | **90.000** | **840.000** |

Mỗi chiếc mũ có giá thực trả **225.000 đồng** vì hai đơn vị trong dòng có điều kiện giá giống nhau và được phân bổ đều. Phần giảm không phải một khoản tiền đã thu để sau này hoàn thêm cho khách.

### 6.3. Nhật ký đầu-cuối cần mô tả

| Sự kiện | Chủ thể truy cập | Đơn/hàng | Tiền và quyền lợi |
|---|---|---|---|
| Khách chọn hai dòng và nhập liên hệ | Vãng lai trong phiên S1 | Giỏ C1, chưa giữ hàng | Bản tính tạm cần kiểm lại trước chốt |
| Khách xác nhận nội dung, địa chỉ và tổng tiền | Vãng lai | Yêu cầu R1 tham chiếu phiên bản giỏ đã xác nhận | Chấp nhận điều kiện của tổng 840.000 |
| Cửa hàng giữ đủ hàng và chấp nhận | Vãng lai | Tạo O1 đúng một lần; L1 giữ 2, L2 giữ 1 | Có nghĩa vụ thu theo O1; chưa suy ra đã thu |
| Màn hình phản hồi chậm; khách gửi lại R1 cùng nội dung | Vãng lai | Trả cùng O1/tiến độ, không tạo O2 hoặc giữ lần hai | Không khởi tạo một nghĩa vụ thu mới do lần gửi lại |
| Có bằng chứng thanh toán thành công | Vãng lai | O1 tiếp tục xử lý giao | Ghi đã thu 840.000 đúng giao dịch |
| Khách tạo tài khoản A1 và đề nghị đưa O1 vào lịch sử | Tài khoản đã xác thực | Kiểm bằng chứng liên kết đúng O1; không gộp lại giỏ O1 | Không áp lại ưu đãi, không phát sinh thu/hoàn |
| Liên kết O1–A1 được chấp nhận | A1 | O1 xuất hiện trong phạm vi lịch sử cho A1 | Các cam kết đã chốt vẫn giữ nguyên |
| Cửa hàng giao đủ và có bằng chứng nhận phù hợp | A1 hoặc luồng tra cứu vãng lai có quyền | Đã giao 2 mũ, 1 bình | Không tự kết thúc mọi khả năng hậu mãi |
| Khách yêu cầu trả 1 mũ, được chấp nhận | A1 theo quyền O1 | R-RETURN1 gắn L1, lượng 1; L2 không đổi | Nghĩa vụ hoàn 225.000; chưa coi đã hoàn tiền |
| Có xác nhận hoàn thành khoản hoàn | A1 | L1 đã trả 1/2; mũ còn lại và bình vẫn giữ | Tổng đã hoàn 225.000; thu ròng 615.000 |

Đối chiếu cuối nhánh: **225.000** cho chiếc mũ giữ lại + **360.000** cho bình + **30.000** phí giao = **615.000 đồng**. Tiền khách thực chi giảm khi hoàn thành khoản hoàn, không phải ngay lúc nhấn nút trả hàng. Nếu khoản hoàn còn đang xử lý, hiển thị phần đang chờ và giữ nghĩa vụ mở.

### 6.4. Sản phẩm BA bàn giao từ tình huống

Bộ mô tả tối thiểu gồm các quy tắc có thể kiểm chứng:

1. **Quy tắc duy trì giao dịch:** R1 gửi lại cùng nội dung trả về O1 hoặc tiến độ của O1. Dữ liệu xác thực/phiên mới sau đăng nhập không tạo lại đơn.
2. **Quy tắc liên kết:** chỉ đưa O1 vào A1 sau khi đủ bằng chứng được cửa hàng chấp nhận; lưu dấu việc liên kết và phạm vi quyền. Chỉ nhìn thấy cùng chuỗi email không đủ theo chính sách của ví dụ.
3. **Quy tắc giá:** 840.000 là số đã được khách chấp nhận cho O1. Liên kết sau mua không tính lại PUBLIC10, không chuyển sang mã thành viên và không tạo chênh lệch phải thu ngoài luồng điều chỉnh.
4. **Quy tắc phần lượng và tiền:** chỉ một mũ đủ điều kiện ở R-RETURN1; giữ phần giảm đã phân bổ nên nghĩa vụ hoàn là 225.000. L2 không bị hủy hoặc đánh dấu trả.
5. **Quy tắc phản hồi:** “đã tạo tài khoản”, “đã liên kết đơn”, “đã giao” và “đã hoàn” là bốn kết quả khác nhau, mỗi kết quả cần đúng bằng chứng của nó.

Các lựa chọn trên bảo vệ ba điều: việc chuyển cách truy cập không đổi lịch sử; quyền lợi theo từng dòng không bị mất khi đổi trạng thái khách; yêu cầu lặp không tạo thêm tác động tài chính hoặc giữ hàng.

### 6.5. Các nhánh ngoại lệ độc lập

- **Liên kết chưa đủ bằng chứng:** A1 đã đăng nhập nhưng chưa được xem O1. Đơn vẫn xử lý bình thường, nghĩa vụ giao/hoàn không bị hủy; khách tiếp tục qua luồng xác minh/tra cứu phù hợp. Không coi việc thiếu liên kết là thiếu đơn.
- **Khách không muốn tạo tài khoản:** vẫn cho tiếp cận hậu mãi của O1 bằng luồng vãng lai theo chính sách đã cam kết. Không sửa điều kiện trả hàng sau mua thành bắt buộc đăng ký.
- **Có hạng thành viên mới sau khi mua:** không tự giảm lại O1. Nếu có chương trình điều chỉnh giá sau mua thì đó là chính sách riêng, cần xác định số tiền và chứng từ/tác động theo giao dịch, không lẫn vào liên kết tài khoản.
- **Yêu cầu trả/hoàn được gửi lại:** nhận lại R-RETURN1 hoặc cùng nghĩa vụ hoàn, không hoàn thêm 225.000. Yêu cầu trả chiếc mũ thứ hai là một yêu cầu khác, phải kiểm lượng còn đủ điều kiện và tiền còn có thể hoàn, kể cả phần đã dành cho yêu cầu đang xử lý.

## 7. Tranh tồn cuối, ưu đãi hữu hạn và giỏ nhiều phiên

### 7.1. Khách vãng lai và khách thành viên cùng mua chiếc cuối

Giả định cửa hàng không có chính sách ưu tiên hạng thành viên và một biến thể chỉ còn 1 chiếc khả dụng. Khách vãng lai G và tài khoản A cùng gửi yêu cầu mua 1 chiếc. Bất biến là tổng lượng giữ hợp lệ không vượt 1, không phụ thuộc hình thức truy cập.

Không thể đặc tả “khách có tài khoản chắc chắn thắng” chỉ vì họ có hồ sơ đầy đủ. Cần có kết quả thắng/thua theo cơ chế xử lý giữ tài nguyên thực tế. Yêu cầu thua không được thu tiền như một đơn chấp nhận thành công; nếu phương thức tiền đã có tác động trước đó thì đi theo nhánh giải quyết tiền đã được thiết kế.

Nếu G đăng nhập sau khi đã thắng quyền giữ chiếc cuối, sự chuyển đổi phải vẫn tham chiếu cùng phân bổ. Không yêu cầu G giữ chiếc đó một lần nữa rồi báo hết hàng vì chính giữ của G đang chiếm tồn.

### 7.2. Đặc tả lượt dùng ưu đãi riêng với danh tính phiên

Với mã chỉ dùng một lần mỗi tài khoản, trước đăng nhập chưa có đủ căn cứ khẳng định một khách vãng lai được hưởng mã đó. Các lựa chọn có thể gồm yêu cầu đăng nhập để xét mã hoặc không cho áp mã theo loại phiên; phải hiển thị điều kiện trước khi khách quyết định.

Đối với mã công khai hữu hạn, cửa hàng còn phải chốt thời điểm giữ/sử dụng lượt và cách giải phóng khi giao dịch thất bại. Một phiên mới không tạo thêm lượt hợp lệ cho cùng một nghĩa vụ đã sử dụng, và một lần gửi lại không tiêu hao lượt lần thứ hai. Ngược lại, cùng tài khoản mua hai đơn độc lập không mặc định được dùng hai lần nếu chương trình chỉ cho một lượt.

Cần tránh khẳng định “mỗi khách” khi hệ thống thực tế chỉ kiểm được “mỗi tài khoản”. Một người có thể sử dụng nhiều phiên/tài khoản; phạm vi điều kiện phải được đặt tên trung thực và xử lý theo chính sách chống lạm dụng đã được quyết định, không tự hứa khả năng nhận diện tuyệt đối.

### 7.3. Đăng xuất và thay thiết bị không phải sự kiện hủy đơn

Một giỏ tạm có thể không còn truy cập được sau khi khách xóa dữ liệu trình duyệt. Đây là vấn đề duy trì lựa chọn, không tự chứng minh đơn O1 đã biến mất. Nếu R1 đã chốt thành O1, phải có con đường khôi phục truy cập đúng phạm vi. Nếu R1 chưa có kết quả rõ, tra cứu giao dịch đã tiếp nhận thay vì buộc khách mua lại ngay.

Với tài khoản, thiết bị thứ hai mở giỏ đã lưu có thể đang nhìn một phiên bản cũ. Trước chốt phải kiểm tra lại; không chuyển toàn bộ giỏ cũ thành đơn mà bỏ qua thay đổi lượng, ưu đãi hoặc địa chỉ từ thiết bị khác.

## 8. Tiêu chí nghiệm thu mẫu

Các tiêu chí dưới đây theo chính sách giả định của bài, không khẳng định mọi cửa hàng đều phải dùng cùng một luồng giao diện.

### AC1 — Mua vãng lai có lối theo dõi và hậu mãi

**Given** cửa hàng cho phép chốt đơn vãng lai và khách đã cung cấp đầu mối phù hợp, **When** O1 được chấp nhận, **Then** khách nhận cách theo dõi O1 theo quy tắc xác minh; không bắt buộc tạo tài khoản mới để sử dụng quyền hậu mãi đã chốt.

### AC2 — Đăng nhập trước chốt có gộp giỏ cần tính lại

**Given** hai giỏ chưa tạo đơn có thể gộp nhưng giỏ kết quả thay lượng và điều kiện ưu đãi, **When** khách đăng nhập và chọn gộp, **Then** hệ thống trình bày đúng các dòng kết quả và bản tính mới; không chốt theo hai bản tính cũ hoặc âm thầm bỏ lượng không đáp ứng được.

### AC3 — Đăng nhập sau chấp nhận không tạo đơn mới

**Given** R1 đã được xử lý thành O1 khi khách còn vãng lai, **When** cùng người mua đăng nhập và gửi lại R1 cùng nội dung trong phạm vi xác minh hợp lệ, **Then** kết quả vẫn là O1/tiến độ hiện có; không có thêm đơn, giữ hàng hoặc nghĩa vụ thu.

### AC4 — Không liên kết bằng chuỗi email đơn thuần

**Given** A1 có email trùng thông tin liên hệ O1 nhưng chưa đáp ứng bằng chứng liên kết theo chính sách, **When** A1 xem lịch sử, **Then** không tự hiển thị toàn bộ O1; hệ thống cung cấp bước xác minh cần thiết mà không tiết lộ dữ liệu của đơn cho chủ thể chưa đủ quyền.

### AC5 — Tồn cuối không bị ưu tiên ngầm theo tài khoản

**Given** còn 1 chiếc, G vãng lai và A đã đăng nhập cùng mua 1 chiếc, không có chính sách ưu tiên, **When** xử lý giữ hàng, **Then** chỉ một yêu cầu có giữ hợp lệ; tổng không vượt 1. Nếu người thắng đăng nhập sau đó, giữ vẫn là một phân bổ cũ, không thành hai phân bổ.

### AC6 — Dùng địa chỉ hồ sơ không sửa ngược đơn

**Given** O1 đã chốt địa chỉ X, **When** khách sửa địa chỉ mặc định tài khoản thành Y, **Then** địa chỉ của O1 vẫn là X nếu chưa có yêu cầu sửa đơn được chấp nhận; lịch sử và thông tin cho giao nhận không bị âm thầm đổi.

### AC7 — Hoàn một phần không phụ thuộc trạng thái thành viên mới

**Given** O1 đã thu 840.000 theo bảng ví dụ và khách chỉ được chấp nhận trả một mũ, **When** tính nghĩa vụ hoàn, **Then** kết quả là 225.000 tiền hàng và 0 phí giao cho nhánh này, không áp giá thành viên hiện tại; chỉ ghi đã hoàn khi có bằng chứng hoàn thành.

### AC8 — Kiểm soát quyền truy cập theo đúng đơn

**Given** một luồng vãng lai đã xác minh quyền cho O1, **When** người dùng yêu cầu xem một đơn khác O2 không nằm trong phạm vi đó, **Then** không cung cấp thông tin O2 chỉ vì hai đơn có cùng liên hệ; cần bằng chứng/quyền phù hợp cho phạm vi mới.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Cách sửa |
|---|---|---|
| Không có tài khoản nên không cần mã chống trùng | Mất phản hồi dẫn đến hai đơn hoặc hai lượt thu | Gắn nhận diện với ý định chốt và phạm vi người mua, không dựa riêng mã tài khoản |
| Đăng nhập rồi chuyển giỏ thành một đơn mới | Lặp lượng giữ và làm khách không biết đơn nào cần trả tiền | Kiểm kết quả chấp nhận trước khi chuyển; giữ liên kết với đơn/giao dịch gốc |
| Gộp giỏ bằng cách cộng mọi dòng cùng tên sản phẩm | Trộn sai biến thể, nhà bán hoặc cấu hình | Định nghĩa khóa nghiệp vụ của dòng; thông báo xung đột và tính lại |
| Email giống nhau là tự nhận mọi đơn cũ | Người không đủ quyền có thể thấy lịch sử hoặc thao tác đơn | Xác minh liên kết và cấp quyền theo phạm vi, không chỉ so chuỗi liên hệ |
| Khách thành viên luôn có giá tốt hơn và ưu tiên tồn | Sinh cam kết không có trong chương trình; thiếu công bằng trong ca cuối | Chỉ áp ưu đãi/ưu tiên có điều kiện được công bố và kiểm chứng |
| Mời tạo tài khoản sau mua đồng thời đổi chính sách trả | Làm mất quyền đã chốt của đơn vãng lai | Bảo toàn chính sách trên đơn; tạo hồ sơ là tiện ích truy cập riêng |
| Sửa sổ địa chỉ là sửa mọi đơn đang giao | Giao nhầm và không truy ra ai chấp nhận thay đổi | Tách dữ liệu hồ sơ với yêu cầu sửa từng đơn |
| Hoàn tiền dựa vào hạng thành viên hiện tại | Hoàn sai số đã trả của dòng cũ | Dùng bản chốt giá/ưu đãi và lịch sử lượng/tiền của đơn gốc |

## Bài thực hành

### Bài 1 — Gộp giỏ nhưng không tạo cam kết ngầm

Giỏ vãng lai có 1 áo xanh M, 1 áo đỏ L. Giỏ tài khoản có 2 áo xanh M. Mọi dòng của cùng biến thể do cùng nhà bán; không có cấu hình riêng. Chính sách là cộng lượng dòng trùng; chưa có giữ hàng hay đơn nào. Khi đăng nhập, áo xanh M chỉ còn bán được 2 chiếc, áo đỏ L còn 1. Đơn giá áo xanh M 200.000, áo đỏ L 250.000; mã tài khoản giảm 50.000 nếu tiền hàng từ 800.000, không có phí khác trong bài.

Hãy nêu giỏ mong muốn, xung đột, bản tính nếu khách tự chọn giảm áo xanh M còn 2, và vì sao không được áp ngay mã 50.000 theo giỏ mong muốn ban đầu.

### Bài 2 — Liên kết đơn rồi hoàn từng phần

Khách mua vãng lai 3 khăn cùng điều kiện giá, 150.000 đồng/chiếc. Giảm 45.000 cho cả dòng, phân bổ đều; phí giao 20.000 không được hoàn ở nhánh trả hàng này. Đã thu đủ, giao đủ. Sau đó khách tạo tài khoản, liên kết đơn hợp lệ và được chấp nhận trả 1 khăn; không tính lại ưu đãi của khăn giữ lại. Khoản hoàn chưa có kết quả cuối.

Hãy tính tổng đã thu, nghĩa vụ hoàn, thu ròng sau khi hoàn thành và trạng thái đúng khi khoản hoàn còn đang xử lý. Nêu hai dữ kiện không được thay đổi chỉ do liên kết tài khoản.

### Bài 3 — Chiếc cuối và phản hồi bị mất

Biến thể P còn 1 chiếc khả dụng, giá 300.000, không có ưu đãi/phí khác. G vãng lai gửi R-G và A đăng nhập gửi R-A, mỗi người mua 1 chiếc. Không có quy tắc ưu tiên; chưa có giữ nào trước đó. R-G thắng giữ và đã được chấp nhận thành O-G, nhưng khách chưa nhận được phản hồi. G đăng nhập tài khoản B rồi gửi lại đúng R-G cùng nội dung. Chưa có bằng chứng đã thu tiền.

Hãy mô tả kết quả cho R-A và R-G gửi lại, lượng giữ hợp lệ, điều kiện đưa O-G vào lịch sử B, và ít nhất hai điều không được tự suy ra từ đăng nhập thành công.

### Bài 4 — Đặc tả quyền truy cập và phần hoàn đang xử lý

Đơn vãng lai O-44 đã thu đủ và giao đủ 2 cốc cùng loại, giá 200.000 đồng/cốc. Cả dòng được giảm 40.000 đồng, phân bổ đều; phí giao 25.000 đồng. Chính sách cho phép trả cả hai cốc nếu từng cốc đủ điều kiện, không hoàn phí giao và không tính lại ưu đãi của phần giữ lại. Mọi khoản hoàn đi về giao dịch thu gốc, không đổi nơi nhận hoàn khi khách liên kết tài khoản.

Yêu cầu RR-1 đã được chấp nhận cho cốc thứ nhất, giữ quyền hoàn 180.000 đồng và đang chờ kết quả cuối. Tài khoản A-44 mới đăng nhập có email trùng liên hệ O-44 nhưng **chưa đủ bằng chứng liên kết** theo chính sách. A-44 gửi yêu cầu RR-2 trả cốc thứ hai, rồi hoàn tất xác minh hợp lệ để được quyền xem và yêu cầu trả trên O-44. Cốc thứ hai cũng đủ điều kiện. Hai yêu cầu là cho hai đơn vị khác nhau; chưa có lần hoàn nào thành công ở thời điểm đầu bài.

Hãy bàn giao: (a) bảng kết quả trước và sau xác minh cho RR-2; (b) lượng và tiền còn có thể nhận yêu cầu mới khi cả RR-1/RR-2 đã được chấp nhận; (c) tổng đã thu, tổng hoàn thành công, khoản hoàn còn chờ và thu ròng sau khi chỉ RR-1 thành công, rồi sau cả hai; (d) ba tiêu chí nghiệm thu, có trường hợp gửi lại RR-2 và trường hợp dùng cùng RR-2 nhưng đổi lượng thành 2. Không ghi một khoản đang chờ như thể đã trả tiền cho khách.

<details>
<summary>Gợi ý đối chiếu bài thực hành</summary>

**Bài 1:** Giỏ mong muốn là 3 áo xanh M và 1 áo đỏ L, trị giá 850.000 đồng trước mã. Nhưng lượng xanh M mong muốn vượt 2 chiếc có thể bán. Phải hiển thị xung đột và để khách quyết định theo thiết kế, không âm thầm giảm lượng rồi xác nhận mua. Khi khách chọn 2 xanh M và 1 đỏ L, tiền hàng là `2 × 200.000 + 250.000 = 650.000 đồng`, không đạt ngưỡng 800.000 nên mã không áp dụng; tổng bài là 650.000. Bản tính theo 850.000 chỉ thuộc lựa chọn chưa đáp ứng được, không phải căn cứ giữ quyền mã cho giỏ 650.000 nếu không có chính sách khác.

**Bài 2:** Tiền hàng trước giảm 450.000; sau giảm 405.000; cộng phí giao 20.000 thành **425.000 đồng đã thu**. Mỗi khăn thực trả 135.000, nên nghĩa vụ hoàn là **135.000 đồng**. Khi hoàn thành, thu ròng là **290.000** = 270.000 cho hai khăn giữ lại + 20.000 phí giao. Trong lúc chưa có kết quả cuối, vẫn ghi tổng đã thu 425.000, khoản hoàn 135.000 đang xử lý; không khẳng định khách đã nhận tiền. Việc liên kết tài khoản không đổi mã đơn, giá/giảm đã chốt, lịch sử thu hoặc số lượng đã giao; không cần áp lại giá thành viên hiện tại.

**Bài 3:** R-A không được giữ chiếc đã thuộc phân bổ của O-G; nhận kết quả không đáp ứng theo chính sách. R-G gửi lại phải trả O-G hoặc tiến độ cùng giao dịch, không tạo thêm đơn hoặc thêm giữ. Tổng lượng giữ hợp lệ của ca vẫn là **1 chiếc**. Tài khoản B chỉ nhận O-G vào phạm vi lịch sử khi đủ bằng chứng liên kết đúng đơn theo chính sách; đăng nhập thành công riêng lẻ không đủ. Không suy ra đã thu 300.000, đã giao hàng, được hưởng một mã mới, hoặc được tạo đơn thứ hai từ việc G đăng nhập. Nếu kết quả thu đang chưa rõ thì theo dõi giao dịch gốc, không yêu cầu một lần thu mới không kiểm soát.

**Bài 4:** Giá thực trả mỗi cốc là `(2 × 200.000 − 40.000) / 2 = 180.000 đồng`; tổng đã thu **385.000 đồng**. Email trùng chưa đủ quyền theo đề, nên phân biệt đăng nhập thành công với quyền thực hiện RR-2:

| Điểm quan sát | Kết quả cho RR-2 | Lượng và tiền đã dành cho yêu cầu trả/hoàn |
|---|---|---|
| Trước xác minh liên kết | Chưa chấp nhận tác động trả/hoàn của A-44; hướng dẫn xác minh mà không tiết lộ dữ liệu O-44 ngoài quyền | Chỉ RR-1: 1 cốc, 180.000 đồng; không lấy một yêu cầu chưa đủ quyền làm phân bổ thứ hai |
| Sau xác minh và kiểm đủ điều kiện RR-2 | Chấp nhận cho đúng cốc còn lại; giữ kết quả dưới RR-2 và giao dịch thu gốc | RR-1 và RR-2: 2 cốc, tổng 360.000 đồng; lượng còn nhận trả mới bằng 0, tiền hàng còn phân bổ hoàn mới bằng 0 |

Tiền thực thu ròng chỉ giảm theo khoản hoàn có bằng chứng thành công, không giảm hai lần khi chuyển từ chờ sang hoàn tất:

| Kết quả tiền | Tổng đã thu | Hoàn thành công | Còn chờ hoàn | Thu ròng thực tế |
|---|---:|---:|---:|---:|
| Chỉ RR-1 thành công | 385.000 | 180.000 | 180.000 của RR-2 | 205.000 |
| Cả RR-1 và RR-2 thành công | 385.000 | 360.000 | 0 | 25.000 phí giao |

Ba tiêu chí có thể dùng:

1. **Given** A-44 chưa đủ bằng chứng liên kết, **When** gửi RR-2, **Then** không cấp quyền theo chuỗi email và không tạo phân bổ hoàn cho RR-2; RR-1 đang xử lý không bị thay đổi. Sau xác minh, vẫn phải kiểm điều kiện cốc thứ hai chứ không tự duyệt mọi yêu cầu của tài khoản.
2. **Given** RR-2 đã được chấp nhận cho 1 cốc/180.000 đồng, **When** gửi lại cùng mã và cùng nội dung, **Then** trả cùng yêu cầu/tiến độ, không dành thêm lượng hoặc tạo nghĩa vụ hoàn thứ hai. Các lần cập nhật kết quả cũng chỉ làm tổng hoàn thành công tăng một lần.
3. **Given** RR-2 đã có nội dung 1 cốc, **When** dùng lại mã đó với lượng 2, **Then** báo xung đột theo quy tắc, không sửa yêu cầu gốc; một yêu cầu mới cho lượng vượt phần còn lại cũng không được chấp nhận. Phải tính cả RR-1/RR-2 đang chờ để không nhầm rằng chưa hoàn thành nghĩa là còn đủ 2 cốc được trả mới.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao việc khách không đăng nhập không có nghĩa hệ thống được phép bỏ định danh ý định chốt giao dịch?
2. Bằng chứng đăng nhập khác bằng chứng được phép quản lý một đơn cũ ở điểm nào?
3. Vì sao gộp giỏ chưa chốt có thể cần tính lại giá, trong khi liên kết tài khoản sau mua không tự cho phép tính lại đơn?
4. Khách đăng xuất hoặc tài khoản bị khóa truy cập có làm nghĩa vụ giao/hoàn của đơn tự chấm dứt không? Bản phân tích cần giữ lối xử lý nào?
5. Vì sao không thể lấy cùng email, số điện thoại hoặc tài khoản làm căn cứ duy nhất để kết luận hai yêu cầu đặt hàng là một lần gửi lại?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Một ý định mua vẫn có thể bị gửi lại dù chưa có mã tài khoản.** Cần mã yêu cầu và phạm vi người mua phù hợp để nối các lần gửi lại về cùng kết quả. Nếu dùng trạng thái vãng lai để bỏ kiểm soát này, mất phản hồi có thể tạo thêm đơn, giữ thêm hàng và thu trùng.
2. **Đăng nhập chứng minh khả năng truy cập hồ sơ theo cơ chế xác thực; quyền quản lý đơn còn phụ thuộc quan hệ và phạm vi được cấp cho đơn đó.** Một tài khoản hợp lệ có thể không liên quan đến đơn đang yêu cầu. Cần đối chiếu bằng chứng liên kết và quyền cho thao tác cụ thể, không cấp quyền chỉ vì đã vào được màn hình tài khoản.
3. **Giỏ chưa chốt còn là lựa chọn đang thay đổi; đơn đã chấp nhận lưu điều kiện của giao dịch đã hình thành.** Gộp có thể làm thay lượng, ngưỡng mã và phí nên phải kiểm lại và cho khách xác nhận. Liên kết sau mua chỉ đổi cách truy cập trong phạm vi được phép; muốn đổi giá đơn cũ cần chính sách và luồng điều chỉnh riêng.
4. **Không.** Trạng thái truy cập không tự hủy cam kết bán hay khoản tiền còn nợ khách. Cần tiếp tục theo dõi nghĩa vụ gốc và có quy trình xác minh/hỗ trợ thích hợp để người đủ quyền giải quyết việc còn mở, thay vì báo đơn không tồn tại hoặc buộc mua lại.
5. **Những thông tin đó mô tả chủ thể/liên hệ, không mô tả duy nhất một ý định mua.** Cùng người có thể chủ động đặt nhiều đơn giống nhau; một ý định cũng có thể tiếp tục trước và sau đăng nhập. Phải đối chiếu mã yêu cầu, nội dung, giao dịch đã tiếp nhận và quy tắc chuyển tiếp, không tự gộp mọi lần mua của cùng người.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt phiên duyệt, giỏ, phiên chốt, tài khoản, đơn và liên kết đơn–tài khoản trong từng bước chuyển tiếp.
- [ ] Mô tả đủ thông tin liên hệ và lối quay lại đúng đơn cho khách mua vãng lai, kể cả khi đóng trang kết quả.
- [ ] Điều kiện xác minh và phạm vi quyền xem/sửa/trả theo từng đơn đã rõ; trùng chuỗi liên hệ không tự cấp quyền.
- [ ] Gộp giỏ chưa tạo đơn có quy tắc nhận diện dòng, lượng, xung đột và bản tính mới để khách xác nhận.
- [ ] Chuyển trạng thái đăng nhập sau chấp nhận vẫn nối về đơn, phân bổ giữ và giao dịch tiền cũ, không tạo trùng.
- [ ] Ca vãng lai và thành viên tranh chiếc cuối chỉ có một giữ hợp lệ nếu không có chính sách ưu tiên khác.
- [ ] Điều kiện mã ưu đãi nêu đúng phạm vi tài khoản hoặc khách mà hệ thống kiểm được; lần gửi lại không tiêu hao lượt mới.
- [ ] Đổi địa chỉ hồ sơ hoặc liên kết tài khoản không sửa ngược địa chỉ, giá, ưu đãi hay lịch sử đáp ứng của đơn.
- [ ] Hoàn một phần dùng lượng và giá thực trả đã chốt, tính cả phần đã dành cho yêu cầu đang xử lý và không đổi nơi nhận hoàn ngoài luồng được phép.
- [ ] Đăng xuất, khóa tài khoản hoặc xác minh liên kết chưa xong không làm mất nghĩa vụ giao/hoàn; có đầu mối và điều kiện tiếp tục rõ ràng.

## 9. Ghi nhớ khi bàn giao yêu cầu

Hành trình vãng lai và hành trình có tài khoản cùng phải giữ được chuỗi **lựa chọn → điều kiện được chấp nhận → giữ hàng → đơn → tiền → đáp ứng → hậu mãi**. Tài khoản chủ yếu thay đổi cách duy trì dữ liệu, xác thực truy cập và xét những quyền lợi có điều kiện; nó không thay thế cam kết đã hình thành ở cấp dòng đơn.

Khi chuyển đổi giữa hai hình thức, luôn hỏi: đối tượng nào đang được liên kết, ai đủ quyền thực hiện, giá và lượng nào cần tính lại, tác động nào phải giữ nguyên, và khách nhận bằng chứng gì? Một bản mô tả chỉ có hai sơ đồ màn hình riêng nhưng không có các quy tắc chuyển tiếp này vẫn chưa giải thích được hành vi mua hàng thực tế.

## Tài liệu tham khảo

1. [Shopify Help Center — Customer accounts](https://help.shopify.com/en/manual/customers/customer-accounts). Tra cứu các tiện ích quản lý đơn, hồ sơ và điền trước thông tin khi chốt; dùng làm ví dụ nền tảng, không thay thế chính sách liên kết đơn giả định trong bài.
2. [Shopify Help Center — Editing the checkout form options](https://help.shopify.com/en/manual/checkout-settings/checkout-form-options). Đối chiếu việc cấu hình đầu mối liên hệ và yêu cầu đăng nhập trước chốt; giúp tách dữ liệu cần cho giao dịch khỏi lựa chọn bắt buộc có tài khoản.
3. [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html). Tra cứu phân biệt xác thực với cấp quyền, phạm vi tối thiểu và kiểm quyền theo yêu cầu; chuyển thành tiêu chí nghiệp vụ để một chủ thể chỉ xem hoặc thao tác đúng đơn được phép.
