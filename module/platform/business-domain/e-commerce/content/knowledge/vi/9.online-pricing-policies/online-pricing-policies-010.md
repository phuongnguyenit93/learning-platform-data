# Xác định cách hiển thị giá khi chưa biết địa chỉ hoặc điều kiện mua

> **Trọng tâm:** Đặc tả giá được phép hiển thị khi địa chỉ, quyền nhóm hoặc điều kiện mua còn thiếu, theo đúng lựa chọn bán và phạm vi tiền đã biết. **Nguyên tắc cốt lõi:** Không biến dữ kiện chưa xác định thành giá thấp chắc chắn; chỉ nhận và thu theo tổng đầy đủ đã xác nhận, còn hoàn sau mua phải bám phân bổ lịch sử.

## Mục tiêu học tập

- Phân biệt trạng thái thiếu dữ kiện, không đủ điều kiện và lỗi tính giá/phí để chọn đúng nhãn và hành động.
- Thiết kế đầu vào tối thiểu, tập giá ứng viên và phạm vi hiển thị cho đúng SKU, chào bán, nhóm và địa bàn.
- Tính và giải thích tiền hàng, ưu đãi, phí cùng tổng mới khi khách đổi vùng hoặc số lượng trước nhận đơn.
- Kiểm chứng phản hồi đến muộn, tranh chiếc cuối và gửi lại yêu cầu không làm sai giá hoặc nhân giao dịch.
- Đối chiếu khoản hoàn từng phần với thực trả đã phân bổ, tách khỏi tính lại giỏ chưa cam kết.

Một khách chưa đăng nhập mở trang sản phẩm, một thành viên đổi nơi nhận hàng và một khách đang dùng mã giảm giá có thể nhìn cùng một biến thể nhưng chưa có cùng quyền áp dụng giá. Khó khăn không phải là giấu con số cho đến cuối hành trình. Khó khăn là cho khách biết **đã xác định được khoản nào, khoản nào còn phụ thuộc dữ kiện và thao tác nào sẽ làm thay đổi số phải trả**.

Bài học này đặc tả giá trên danh sách, trang chi tiết, giỏ và bước xác nhận khi địa chỉ, nhóm khách, số lượng hoặc quyền dùng ưu đãi chưa đầy đủ. Trọng tâm là từng lựa chọn bán và từng dòng mua: không lấy giá của biến thể khác để lấp dữ kiện thiếu, không gọi tiền hàng là tổng thanh toán và không dùng giá ước tính làm căn cứ thu hay hoàn tiền.

## 1. Đặt đúng vấn đề: thiếu dữ kiện nào thì chưa thể chốt khoản đó

### 1.1. “Chưa biết địa chỉ” không có một cách xử lý duy nhất

Địa chỉ có thể ảnh hưởng tới giá bán theo vùng, khả năng cung ứng, phí giao hoặc chỉ thời gian giao dự kiến. Với một cửa hàng có cùng giá hàng trên toàn quốc, thiếu địa chỉ không làm đơn giá hàng hóa trở nên chưa xác định. Nhưng cửa hàng vẫn chưa thể đưa ra tổng gồm phí giao. Với một cửa hàng có bảng giá theo vùng, ngay cả đơn giá của SKU đã chọn cũng có thể còn là khoảng giá.

Người phân tích phải hỏi điều kiện nào thực sự tham gia vào phép tính, thay vì áp một thông báo “Giá có thể thay đổi” cho mọi trường hợp. Một cảnh báo chung không sửa được việc hệ thống đã ghi “Tổng phải trả” bên cạnh một số còn thiếu phí.

| Dữ kiện chưa có | Khoản hoặc quyết định có thể bị ảnh hưởng | Điều không được tự suy ra |
|---|---|---|
| Vùng nhận hàng | Bảng giá vùng, khả năng giao, phí giao | Vùng khách đang xem cũng là vùng sẽ nhận |
| Địa bàn chi tiết | Phụ phí, dịch vụ giao, điều kiện hỗ trợ phí | Chọn tỉnh là đủ để biết mọi phụ phí |
| Danh tính/nhóm khách | Quyền dùng bảng giá thành viên hoặc doanh nghiệp | Người xem có giá thấp nhất của mọi nhóm |
| Biến thể/chào bán | Đơn giá, quy cách, bên bán, điều kiện thực hiện | Giá sản phẩm cha là giá mọi lựa chọn |
| Số lượng | Bậc giá, tổng tiền hàng, ngưỡng ưu đãi, phí theo kiện | Giá một chiếc có thể nhân lên cho mọi lượng |
| Mã ưu đãi/quyền sử dụng | Khoản giảm, ngưỡng, hạn mức và lượt dùng | Có mã tồn tại nghĩa là khách được dùng |
| Phương án giao | Phí, hỗ trợ phí, mức cam kết thực hiện | Phương án rẻ nhất luôn dùng được cho giỏ này |

Thiếu một trường không đồng nghĩa toàn bộ giỏ vô giá trị. Hệ thống có thể biết tiền hàng của B, chưa biết giá vùng của A và chưa biết phí giao chung. Đầu ra phải thể hiện được sự khác biệt ấy.

### 1.2. Phân biệt ba sự thật thường bị gộp

- **Chưa xác định:** thiếu đầu vào hoặc chưa có kết quả kiểm tra đủ căn cứ. Chưa biết có được miễn phí giao không khác với chắc chắn không được miễn.
- **Không áp dụng:** đã có đủ dữ kiện và khách không thỏa quy tắc, chẳng hạn mã giảm yêu cầu tiền hàng từ 900.000đ nhưng giỏ chỉ có 630.000đ.
- **Không thể tính lúc này:** dịch vụ xác định phí gặp lỗi hoặc bảng giá có xung đột. Đây không phải một mức phí bằng không, cũng không phải bằng chứng cửa hàng không giao tới địa bàn đó.

Đừng biến cả ba thành số `0`. Số không là một giá trị nghiệp vụ có ý nghĩa, ví dụ phí giao đã được xác nhận bằng 0đ. Nó phải có căn cứ riêng.

## 2. Xác định giá của đúng đối tượng trước khi chọn nhãn

Một con số giá phải đi cùng tối thiểu: SKU hoặc quy cách, chào bán/nhà bán, đơn vị tiền, số lượng làm căn cứ, kênh, nhóm khách và phạm vi địa lý liên quan. Không cần đưa mọi trường kỹ thuật lên màn hình, nhưng phép tính và bằng chứng phải giữ được chúng.

### 2.1. Ba loại chưa chọn có hậu quả khác nhau

**Chưa chọn biến thể:** sản phẩm có nhiều SKU. “Từ 300.000đ” có thể là mức thấp nhất của tập SKU đang được phép hiển thị, không phải lời hứa rằng màu và cỡ khách sắp chọn có giá đó.

**Đã chọn SKU nhưng chưa chọn vùng:** SKU có thể có giá 300.000đ ở vùng Bắc và 330.000đ ở vùng Nam. Khoảng 300.000–330.000đ có thể dùng nếu hai giá đó thực sự là toàn bộ các ứng viên hợp lệ trong phạm vi đang xét. Nhãn phải nói đây là giá theo vùng, không giả làm khác biệt biến thể.

**Đã chọn SKU và vùng nhưng chưa biết quyền nhóm:** giá công khai có thể đã xác định; giá thành viên chỉ là một khả năng cần kiểm tra. Không được thay giá công khai bằng giá thành viên rồi thêm chữ nhỏ “nếu đủ điều kiện” ở nơi khó thấy.

### 2.2. Không trộn các căn cứ thành một “giá tốt nhất” giả

Ví dụ một áo màu trắng có giá 220.000đ, màu đen đang xem có giá công khai 300.000đ, thành viên đủ điều kiện mua màu đen với giá 270.000đ. Không được hiện 220.000đ cạnh lựa chọn màu đen vì đó là giá thấp nhất của sản phẩm cha. Cũng không được hiện 270.000đ như giá đang áp dụng nếu nhóm khách chưa được xác thực.

Nếu muốn giới thiệu ưu đãi thành viên, tách rõ:

- “Giá hiện áp dụng cho khách chưa đăng nhập: 300.000đ”.
- “Thành viên đủ điều kiện: 270.000đ. Đăng nhập để kiểm tra”.

Giá thứ hai không được đưa vào tổng của giỏ trước khi quyền áp dụng được xác nhận. Việc khách bấm xem quyền lợi không tự chọn chương trình, đồng ý trả phí thành viên hay đổi tài khoản.

## 3. Thiết kế các mức chắc chắn của thông tin giá

Một mô hình hữu ích không chỉ có hai trạng thái “có giá” và “không có giá”. Cần mô tả cả phạm vi số tiền lẫn mức chắc chắn.

| Mức thông tin | Khi được dùng | Cách hiển thị có nghĩa | Không được hiểu là |
|---|---|---|---|
| Chưa thể đưa số | Không có tập ứng viên đáng tin hoặc thiếu đầu vào trọng yếu | “Chọn khu vực nhận để xem giá hàng” | Giá bằng 0 hoặc sản phẩm miễn phí |
| Giá công khai theo ngữ cảnh tạm | Đã chọn một ngữ cảnh xem rõ ràng, chưa xác nhận ngữ cảnh mua | “300.000đ tại khu vực đang xem: Bắc” | Giá cho mọi địa chỉ |
| Khoảng tiền hàng | Tập ứng viên đầy đủ và cùng cơ sở so sánh | “Tiền hàng dự kiến 1.000.000–1.060.000đ; chưa gồm giao hàng” | Khoảng của tổng thanh toán |
| Giá “từ” có điều kiện | Có lựa chọn thật ở cận dưới, điều kiện tiếp cận được giải thích | “Từ 300.000đ tùy khu vực nhận” | Cận trên hoặc mức chắc chắn cho SKU đã chọn |
| Báo giá tạm có đủ đầu vào hiện tại | Đã tính theo địa chỉ, lượng, nhóm và ưu đãi hiện tại | Tách tiền hàng, giảm giá, phí và tổng; nêu hạn nếu có | Cam kết giữ tồn nếu chưa có quyền giữ |
| Giá đã được chấp nhận | Đơn được nhận theo chính sách đã công bố | Tổng và phân bổ đã chốt trong xác nhận đơn | Có thể thay tự động theo bảng hiện hành |

“Ước tính” không phải giấy phép đưa số tùy ý. Một số ước tính vẫn cần nguồn dữ liệu, phạm vi, thời điểm và nguyên tắc làm mới. Nếu không xác định được mức phí tối đa cho địa bàn đặc biệt, không thể lấy phí cao nhất của hai vùng thường để gọi là cận trên tổng phải trả.

### 3.1. Chọn khoảng hay yêu cầu thêm dữ kiện

Khoảng giá có ích khi tập ứng viên nhỏ, có thể giải thích và giúp khách quyết định có tiếp tục hay không. Khi các ứng viên khác tiền tệ, khác thuế, khác đơn vị bán hoặc thuộc những nhóm quyền mà khách chưa được phép dùng, lấy min–max dễ tạo một khoảng vô nghĩa.

Nếu chưa có căn cứ xác định đầy đủ tập ứng viên, dùng giá công khai của khu vực xem được chỉ rõ hoặc yêu cầu chọn vùng. Không tự tạo cận trên. Không lấy giá 0 của bản ghi thiếu để tạo nhãn “Từ 0đ”.

### 3.2. Thể hiện phần đã biết và chưa biết cùng lúc

Với giỏ có tiền hàng xác định nhưng phí giao chưa có, đầu ra hợp lệ có thể là:

| Thành phần | Hiển thị |
|---|---|
| Tiền hàng | 900.000đ |
| Giảm giá hàng đã xác nhận | −90.000đ |
| Tiền hàng sau giảm | 810.000đ |
| Giao hàng | Cần chọn địa chỉ và phương án giao |
| Tổng phải trả | Chưa xác định |

Không đặt 810.000đ ở dòng “Tổng” rồi ghi “chưa gồm phí” ở một thông báo xa phía trên. Nhãn ngay cạnh số phải phản ánh đúng phạm vi. Người chỉ đọc thông tin hỗ trợ hoặc xem màn hình nhỏ cũng phải biết khoản nào chưa tính.

## 4. Chốt đầu vào tối thiểu cho từng thành phần

### 4.1. Từ nhu cầu tính đến mức chi tiết địa chỉ

Không phải lúc nào cũng cần họ tên, số điện thoại và địa chỉ nhà để xem giá. Nếu bảng giá vùng chỉ cần tỉnh/thành, yêu cầu đúng dữ kiện đó. Khi tính phí cần quận/huyện hoặc mã địa bàn giao, hỏi thêm ở bước thích hợp. Chỉ khi nhận đơn mới cần thông tin thực hiện chi tiết theo chính sách cửa hàng.

Đây là phân tách đầu vào theo mục đích, không phải hứa rằng một mức địa chỉ luôn đủ cho mọi nhà vận chuyển. Hợp đồng phí phải nói rõ mức dữ kiện nào cho phép tính ước tính và mức nào cho phép chốt.

### 4.2. Địa chỉ lưu, vị trí thiết bị và địa chỉ mua không đồng nghĩa

- Địa chỉ đã lưu có thể được đề xuất, nhưng không được coi là nơi nhận của đơn hiện tại nếu chính sách yêu cầu khách chọn lại.
- Vị trí gần đúng chỉ nên hỗ trợ đề xuất khu vực xem. Khách có thể mua tặng người ở tỉnh khác.
- Khi có nhiều địa chỉ, cần xác định địa chỉ đang hoạt động của giỏ hoặc nhóm giao, không dùng ngầm địa chỉ mặc định cho mọi dòng.
- Khách thay khu vực xem trên danh sách không tự đổi địa chỉ giao của một đơn đã được nhận.

Nếu giao diện dùng khu vực xem để tính giá, tên khu vực phải hiện ở vị trí có thể nhận ra. Khi khách chọn địa chỉ mua khác, hệ thống đánh giá lại và giải thích chênh lệch trước xác nhận.

### 4.3. Hợp đồng đầu vào của phép tính giá

| Thành phần | Đầu vào cần thiết trong chính sách mẫu | Khi thiếu |
|---|---|---|
| Đơn giá A | Chào bán, SKU, nhóm được xác thực, vùng nhận | Hiện đúng tập giá công khai hoặc khoảng theo quyền đã biết |
| Đơn giá B | Chào bán, SKU, nhóm được xác thực | Có thể biết dù chưa biết vùng; vẫn chưa chắc giao được |
| Bậc lượng | Lượng đã gộp theo phạm vi chương trình | Không suy bậc từ số dòng hoặc lượng của SKU khác |
| Mã giảm | Giỏ hiện tại, khách, mã, thời gian, hạn mức | Nêu chưa kiểm tra hoặc lý do không đạt; không khấu trừ trước |
| Phí giao | Nhóm giao, địa bàn đủ chi tiết, phương án, lượng/kiện liên quan | Ghi cần bổ sung hoặc chưa tính được; không ghi 0đ |
| Tổng thu | Các thành phần đã xác định, nguồn trả và chính sách xác nhận | Chưa mở thao tác thu theo số chưa hoàn chỉnh |

Trường nào không tham gia chính sách thực tế thì không bắt khách cung cấp chỉ để “đủ bộ”. Ngược lại, không bỏ một trường có ảnh hưởng chỉ vì giao diện chưa thiết kế nơi nhập.

## 5. Thiết kế luồng từ xem giá tới xác nhận giao dịch

### 5.1. Trên danh sách sản phẩm

Mục tiêu là giúp khám phá, chưa phải nhận đơn. Cần quy định tập biến thể dùng để tổng hợp, cách chọn đại diện và nhãn của mức thấp nhất. Tập này phải loại nội dung không được công bố, không lấy một chào bán bị chặn để tạo giá mồi.

Nếu vùng chưa biết, có thể hiển thị khoảng giá hàng của đúng tập công khai hoặc nhãn yêu cầu chọn vùng. Nếu chỉ tính theo vùng đang xem, phải nêu vùng. Sắp xếp theo giá cũng phải dùng cùng cơ sở; không xếp một thẻ theo giá thành viên chưa có quyền trong khi các thẻ khác dùng giá công khai.

### 5.2. Trên trang chi tiết

Khi khách chọn SKU, cập nhật giá hoặc khoảng giá của chính SKU đó. Mất quyền chọn cỡ/màu không được âm thầm đổi sang biến thể rẻ nhất. Điều kiện chưa biết được trình bày cùng hành động phù hợp, ví dụ “Chọn khu vực nhận để chốt giá và kiểm tra giao hàng”.

Giá thành viên, giá theo lượng và ưu đãi mã là các quy tắc riêng. Có thể giới thiệu điều kiện, nhưng không cộng dồn tất cả thành một giá thấp tưởng tượng. Một SKU có giá xác định không có nghĩa còn đủ hàng.

### 5.3. Trong giỏ

Giỏ cần thể hiện theo dòng: lựa chọn bán, lượng, giá hiện biết, điều kiện còn thiếu và khoản giảm đã/chưa được xác nhận. Với dòng A phụ thuộc vùng, không lấy địa chỉ của dòng B làm địa chỉ A nếu giỏ cho phép giao nhiều nơi.

Nếu chưa biết một khoản, tổng không thể mang nhãn chốt. Có thể hiện tổng của phần đã xác định, miễn nhãn nói rõ “Tiền hàng đã xác định của 2/3 dòng”, không ngụ ý dòng còn lại miễn phí hoặc bị bỏ khỏi đơn.

### 5.4. Khi tính báo giá đầy đủ

Khi đã có đủ đầu vào, hệ thống tạo kết quả gắn với một phiên bản giỏ/ngữ cảnh. Báo giá cần phân tách tiền hàng, giảm hàng, phí, hỗ trợ phí nếu có và tổng. Khách xác nhận dựa trên kết quả này, không dựa vào một con số từ màn hình trước.

Nếu giá hoặc phí đổi trong lúc người dùng đang thao tác, hệ thống phải xác định kết quả nào còn hiệu lực. Không có quy tắc chung bắt buộc mọi cửa hàng giữ giá bao lâu; bài mẫu chọn chính sách nhận đơn theo kết quả vừa được xác nhận và còn hiệu lực ở điểm chấp nhận.

### 5.5. Tại điểm nhận đơn và thu tiền

Điểm nhận đơn kiểm tra lại quyền giá, phiên bản giỏ, khả năng thực hiện và lượng giữ tồn theo chính sách. Chỉ một đường thành công tạo cam kết; phía giao diện hiển thị số đẹp không thay cho kiểm tra này.

```mermaid
flowchart TD
    A["Khách chọn chào bán và số lượng"] --> B{"Đủ dữ kiện chọn giá hàng?"}
    B -- "Chưa" --> C["Hiện phần đã biết và yêu cầu dữ kiện còn thiếu"]
    C --> A
    B -- "Đủ" --> D["Tính giá hàng theo quyền hiện hành"]
    D --> E{"Đủ dữ kiện giao và ưu đãi?"}
    E -- "Chưa" --> F["Tách tiền hàng khỏi tổng chưa xác định"]
    F --> G["Khách bổ sung địa chỉ hoặc điều kiện"]
    G --> D
    E -- "Đủ" --> H["Tạo báo giá cho phiên bản giỏ hiện tại"]
    H --> I["Khách xem và xác nhận tổng đầy đủ"]
    I --> J{"Còn hiệu lực và giữ được lượng cần mua?"}
    J -- "Không" --> K["Không nhận theo tổng cũ; giải thích và báo giá lại"]
    K --> H
    J -- "Có" --> L["Nhận đơn; lưu phân bổ và quyền đã cam kết"]
    L --> M["Thu và theo dõi kết quả theo mã giao dịch"]
```

Sơ đồ không quy định phải thu tiền ngay trong cùng một bước kỹ thuật với giữ tồn. Nó nêu điều kiện nghiệp vụ: không được thu theo một tổng chưa có căn cứ, không hứa giữ hàng khi chưa giữ thành công và phải xử lý rõ mọi kết quả tiền đến khác dự kiến.

## 6. Sản phẩm mẫu: từ giá thiếu ngữ cảnh đến xác nhận và hoàn một phần

Toàn bộ số liệu sau là chính sách giả định dùng để học, không phải mức phí hay mặc định của một nền tảng thật. Tất cả giá hàng đã gồm các khoản thuế theo phạm vi của ví dụ; không có thuế tách riêng, phụ phí thanh toán, hỗ trợ phí giao hoặc nguồn trả khác. Chỉ một nhà bán S1, tiền VND, đơn vị nguyên đồng.

### 6.1. Dữ kiện và phạm vi giá

| Lựa chọn bán | Công khai vùng Bắc | Công khai vùng Nam | Thành viên vùng Bắc | Thành viên vùng Nam |
|---|---:|---:|---:|---:|
| A: một bình 500 ml màu đen, SKU A500-D | 300.000đ | 330.000đ | 270.000đ | 297.000đ |
| B: một bộ hộp, SKU B-HOP | 400.000đ | 400.000đ | 360.000đ | 360.000đ |

Giá thành viên chỉ được áp dụng sau xác thực nhóm còn hiệu lực. Hai vùng là toàn bộ phạm vi bảng giá hàng mẫu, nhưng không phải mọi địa chỉ trong vùng đều giao được. Với địa bàn thông thường đã xác nhận, phí giao cả giỏ là 30.000đ ở Bắc và 60.000đ ở Nam. Địa bàn đặc biệt cần kết quả riêng; chưa có kết quả không được mặc định dùng hai mức phí trên.

Mã M90 giảm cố định 90.000đ trên tiền hàng từ 900.000đ trở lên, sau khi chọn giá theo nhóm và trước mã. Mã có quyền người dùng, lượt dùng và hiệu lực phải kiểm tra. Khi đã xác nhận một đơn, giảm được phân bổ theo giá trị tiền hàng của từng dòng; khi trả một phần theo chính sách mẫu, ưu đãi của phần giữ lại được bảo lưu. Phí giao không hoàn trong ca trả hàng ở mục 6.5. Các nhánh thay đổi giỏ trước nhận đơn không cộng dồn với nhánh hoàn sau mua.

Giỏ G1 gồm hai A và một B. Chưa có lựa chọn khác, chưa phát sinh thu hay giữ tồn. Giá niêm yết hoặc giá tham chiếu không tham gia phép tính trong ca này.

### 6.2. Chưa đăng nhập, chưa có vùng nhận

Giá hàng công khai của giỏ có hai ứng viên:

- Bắc: `2 × 300.000 + 400.000 = 1.000.000đ`.
- Nam: `2 × 330.000 + 400.000 = 1.060.000đ`.

Có thể hiển thị **“Tiền hàng dự kiến 1.000.000–1.060.000đ, tùy khu vực nhận”**. Phí giao ghi chưa xác định. Mã M90 chưa được kiểm tra quyền nên không trừ 90.000đ khỏi khoảng đang áp dụng. Một thông điệp riêng có thể nêu điều kiện của mã nhưng không được gọi mức sau mã là tổng.

Không được hiển thị 900.000đ vì đó là tiền hàng thành viên Bắc mà khách chưa được xác nhận quyền. Cũng không được ghi “Tối đa 1.120.000đ gồm giao hàng”: mức 60.000đ của Nam thông thường không phải cận trên phí của địa bàn đặc biệt.

### 6.3. Xác thực thành viên nhưng vẫn chưa biết vùng

Sau khi xác thực đúng nhóm, tập tiền hàng đổi thành:

- Bắc: `2 × 270.000 + 360.000 = 900.000đ`.
- Nam: `2 × 297.000 + 360.000 = 954.000đ`.

Khoảng 900.000–954.000đ là tiền hàng theo quyền đã xác nhận, chưa gồm mã và phí giao. Việc đăng nhập không tự chọn vùng Bắc. Nếu kiểm tra M90 còn chưa hoàn tất, tiếp tục tách khoản có thể giảm khỏi khoản đã xác nhận.

Nếu sau đó kiểm tra mã thành công cho đúng giỏ và quyền hiện tại, tiền hàng sau mã có thể thể hiện 810.000–864.000đ, kèm phạm vi chưa gồm giao. Kết quả mã phải gắn với giỏ G1, lượng hai A/một B và nhóm hiện tại; không được tái dùng sau khi các dữ kiện ấy thay đổi mà không đánh giá lại.

### 6.4. Chốt vùng Bắc thông thường và nhận đơn

Khách chọn địa chỉ đủ chi tiết thuộc Bắc thông thường. Hệ thống xác nhận giao được, giá thành viên còn hiệu lực, mã M90 hợp lệ và phí giao cả giỏ là 30.000đ. Báo giá Q1 của phiên bản G1-v3 như sau:

| Thành phần | Dòng A: lượng 2 | Dòng B: lượng 1 | Tổng |
|---|---:|---:|---:|
| Tiền hàng trước mã | 540.000đ | 360.000đ | 900.000đ |
| Giảm M90 phân bổ | 54.000đ | 36.000đ | 90.000đ |
| Tiền hàng sau mã | 486.000đ | 324.000đ | 810.000đ |
| Phí giao cả giỏ | Không gán lại thành giá SKU | Không gán lại thành giá SKU | 30.000đ |
| Tổng phải trả | | | **840.000đ** |

Dòng A có hai đơn vị đồng giá, mỗi đơn vị thực trả tiền hàng 243.000đ. Khách xác nhận Q1; tại điểm nhận đơn, đủ tồn và mọi điều kiện vẫn đạt. Đơn D1 lưu nhóm, vùng, giá từng dòng, lượng, mã và phân bổ, phí, tổng cùng bằng chứng xác nhận. Sau đó giao dịch tiền được xác nhận thu thành công đúng 840.000đ một lần.

Khoảng tiền của màn hình ban đầu không phải căn cứ nhận 840.000đ. Căn cứ là Q1 đầy đủ, còn phù hợp ở điểm chấp nhận và được khách xác nhận.

### 6.5. Trả một A sau giao trong nhánh D1

D1 đã giao đủ. Khách trả một A, được tiếp nhận và chấp thuận theo chính sách mẫu; chưa có hoàn trước đó, phí giao không hoàn. Nghĩa vụ hoàn tiền hàng của đơn vị A là **243.000đ**, không phải giá công khai 300.000đ, không phải giá vùng hiện tại và không phải tiền hàng trước mã 270.000đ.

Sau khi bên thanh toán xác nhận khoản hoàn RF1 thành công:

| Khoản | Số tiền |
|---|---:|
| Đã thu D1 | 840.000đ |
| Đã hoàn cho một A | 243.000đ |
| Một A giữ lại | 243.000đ |
| B giữ lại | 324.000đ |
| Phí giao giữ lại theo giả định | 30.000đ |
| Thu ròng sau hoàn | 597.000đ |

Đối chiếu: `243.000 + 243.000 + 324.000 + 30.000 = 840.000đ`. Cùng kết quả RF1 đến hai lần vẫn chỉ có một khoản hoàn thành công 243.000đ. Lập yêu cầu hoàn chưa phải đã hoàn.

Hệ thống không lấy giỏ giả định còn một A/một B để xét lại ngưỡng M90 rồi truy thu ưu đãi cũ. Đó là một giao dịch đã cam kết; chính sách mẫu bảo lưu phần giữ lại. Đổi chính sách cho đơn mới không tự viết lại D1.

### 6.6. Bộ quy tắc và bằng chứng đầu ra hoàn chỉnh

Bảng sau là hợp đồng bàn giao cho cùng ca G1/D1; các nhánh đổi giỏ ở mục 7 không được cộng vào D1. Mỗi hàng phải đối chiếu được nhãn trên màn hình với dữ kiện và tác động thật.

| Mã | Given — dữ kiện | When — sự kiện | Then — đầu ra và bằng chứng cần giữ |
|---|---|---|---|
| HT-01 | G1 hai A/một B, chưa xác thực nhóm/vùng, M90 chưa kiểm tra | Mở giỏ | Hiện khoảng tiền hàng công khai 1.000.000–1.060.000đ; phí/tổng chưa xác định, không giữ tồn hoặc thu; lưu loại thông tin và tập vùng đã xét |
| HT-02 | Đã xác thực thành viên, giỏ chưa đổi, M90 chưa có kết quả | Tính lại trước chọn vùng | Khoảng hàng 900.000–954.000đ, không trừ mã; nhãn phân biệt với tổng, dữ kiện nhóm gắn đúng phiên bản giỏ |
| HT-03 | Thành viên Bắc, M90 đạt, chưa có kết quả phí | Yêu cầu báo giá đầy đủ | Tiền hàng sau mã 810.000đ, phí/tổng chưa xác định; chưa có xác nhận cho tổng 840.000đ và chưa thu theo 810.000đ |
| HT-04 | G1-v3, Bắc thông thường, phí 30.000đ, quyền/mã/tồn đạt | Khách xác nhận Q1 còn hiệu lực, điểm chấp nhận giữ được đủ hai A và một B | Nhận D1 tổng 840.000đ, A thực trả 486.000đ/B 324.000đ/phí 30.000đ; lưu căn cứ xác nhận, lượng giữ và một tham chiếu tiền; chỉ ghi đã thu khi có kết quả thành công |
| HT-05 | R1 đã thành D1, giá hiện hành đã đổi | Cùng R1 và cùng nội dung gửi lại | Nối đúng D1 và trạng thái thực tế, không tạo đơn/giữ/thu mới; R1 đổi địa chỉ bị xử lý xung đột, không áp Q1 cho nơi nhận mới |
| HT-06 | D1 đã thu 840.000đ và giao đủ, một A được chấp thuận trả theo mục 6.5 | Lập RF1 rồi nhận xác nhận thành công hai lần | Một nghĩa vụ và một kết quả hoàn 243.000đ; trước xác nhận chưa gọi đã hoàn; thu ròng 597.000đ, không sửa giá trị B hoặc tự xét lại M90 |

**Vì sao chọn các quyết định này?**

1. **Nhãn là một phần của hợp đồng tiền:** HT-01/HT-03 tách phần đã biết khỏi tổng còn thiếu, nên một con số đúng không bị dùng sai để thu tiền. Kiểm thử phải đối chiếu cả chữ và số.
2. **Quyền áp giá phải có nguồn xác thực:** HT-02 chỉ thay tập ứng viên sau khi nhóm được xác nhận; giá thành viên được giới thiệu riêng không trở thành quyền mua của mọi khách.
3. **Xác nhận gắn với phiên bản ngữ cảnh:** HT-04/HT-05 giữ Q1 của G1-v3 cùng vùng và lượng. Thứ tự phản hồi tới màn hình không được thay lựa chọn hiện hành hoặc tái tạo giao dịch đã nhận.
4. **Tiền sau mua có căn cứ khác giỏ đang xem:** HT-06 dùng 486.000đ cho hai A đã trả, không dùng giá mới hoặc giá công khai. Nghĩa vụ, yêu cầu hoàn và kết quả thực tế tách riêng để không hoàn trùng.

**Nhánh ngoại lệ có đầu ra cụ thể:** Trước nhận D1, khách chọn địa bàn đặc biệt thuộc Bắc nhưng dịch vụ phí trả lỗi. Giá thành viên hàng 900.000đ và mã đã kiểm tra cho đúng G1 có thể vẫn hiện thành tiền hàng sau mã 810.000đ, nếu quyền còn hiệu lực; phí ghi “Chưa tính được phí cho địa bàn đã chọn”, tổng chưa xác định. Không dùng phí 30.000đ của Bắc thông thường, không gọi lỗi là miễn phí, không nhận/thu theo Q1 cũ. Khi tính lại thành công phải kiểm lại mọi điều kiện bị ảnh hưởng, trình tổng mới để khách xác nhận rồi mới đến điểm chấp nhận. Nếu kết quả thay vì lỗi là không giao được, hành động chuyển thành đổi địa chỉ/phương án hoặc chủ động mua phần phù hợp, không ép khách thử lại vô hạn.

## 7. Biến động trước khi nhận đơn: tính lại khoản nào, xác nhận lại điều gì

### 7.1. Đổi vùng nhận

Từ Q1, nếu khách đổi sang Nam thông thường **trước khi D1 được nhận**, báo giá Q1 không còn đại diện ngữ cảnh mới. Với giá thành viên Nam, giỏ hai A/một B có tiền hàng `594.000 + 360.000 = 954.000đ`; M90 nếu kiểm lại đạt giảm 90.000đ; phí giao 60.000đ; tổng mới **924.000đ**.

Màn hình cần chỉ rõ ít nhất hai nguyên nhân: giá vùng của A tăng 54.000đ và phí giao tăng 30.000đ. Tổng tăng 84.000đ so với 840.000đ. Không gom toàn bộ chênh lệch thành “Phụ phí giao hàng”, vì như vậy sai bản chất dòng giá.

Khách phải có cơ hội xem và xác nhận tổng mới. Không tiếp tục thu 924.000đ chỉ vì họ đã đồng ý 840.000đ ở vùng Bắc.

### 7.2. Giảm lượng làm mất ưu đãi

Trong một nhánh độc lập trước nhận đơn, khách ở Bắc là thành viên nhưng giảm A từ hai xuống một. Tiền hàng mới `270.000 + 360.000 = 630.000đ`, thấp hơn ngưỡng 900.000đ. M90 không còn áp dụng. Phí giao theo giả định vẫn 30.000đ; tổng mới **660.000đ**.

Không lấy `840.000 − 243.000 = 597.000đ` làm tổng mới. Số 243.000đ là tiền thực trả của một A trong **đơn đã nhận có phân bổ**, không phải số phải trừ khi sửa giỏ chưa cam kết. Cũng không trừ 270.000đ khỏi tổng cũ rồi giữ nguyên M90, vì ngưỡng đã thay đổi.

### 7.3. Đăng xuất hoặc quyền nhóm hết hiệu lực

Trước nhận đơn, chuyển khỏi nhóm thành viên khiến nguồn giá thay đổi. Với Bắc và giỏ hai A/một B, giá công khai cho tiền hàng 1.000.000đ. Nếu M90 kiểm lại vẫn đạt cho khách hiện tại, tổng là `1.000.000 − 90.000 + 30.000 = 940.000đ`; nếu mã không còn quyền thì phải hiển thị kết quả tương ứng thay vì mặc định giữ giảm.

Cần xác định thời điểm xác thực quyền nhóm và chính sách với báo giá còn hạn. Nếu cửa hàng có cam kết giữ giá nhóm theo một báo giá đã phát hành, phải mô tả rõ điều kiện. Trong bài mẫu, thay quyền trước nhận đơn làm tính lại; sau nhận đơn không tự sửa D1.

### 7.4. Địa chỉ đủ tỉnh nhưng chưa đủ tính phí

Tỉnh có thể đủ chọn bảng giá Bắc nhưng chưa đủ xác nhận địa bàn thông thường hay đặc biệt. Khi đó có thể chốt tiền hàng theo vùng, còn phí và tổng vẫn chưa xác định. Hành động tiếp theo là bổ sung địa bàn cần thiết hoặc chọn phương án giao, không phải mặc định giao miễn phí để cho qua bước thanh toán.

Nếu địa bàn đầy đủ cho kết quả không giao được, đừng tiếp tục hiện “Đang tính phí”. Đó là kết quả không đáp ứng, cần để khách đổi địa chỉ hoặc chọn phần hàng/phương án khác theo chính sách. Mỗi thay đổi có thể tác động lại giá, ưu đãi và tổng.

## 8. Giữ nhất quán khi phản hồi đến muộn hoặc nhiều người mua cùng lúc

### 8.1. Phản hồi giá cũ không được thắng ngữ cảnh mới

Khách chọn Bắc, hệ thống gửi yêu cầu tính Q-Bac; ngay sau đó khách đổi Nam, tạo Q-Nam. Nếu Q-Nam trả trước rồi Q-Bac trả sau, giao diện không được quay về 840.000đ trong khi địa chỉ vẫn là Nam. Cần nhận diện kết quả thuộc phiên bản ngữ cảnh nào; chỉ kết quả khớp lựa chọn hiện tại mới được dùng để xác nhận.

Cùng nguyên tắc áp dụng khi khách thay số lượng, đăng nhập, đổi mã hoặc đổi nhà bán. Không chỉ riêng địa chỉ mới làm báo giá cũ mất giá trị.

### 8.2. Lỗi tính phí khác với không có phí

Nếu phép tính phí lỗi sau khi tiền hàng đã có, giữ phần tiền hàng có căn cứ và đánh dấu phí chưa tính được. Có thể cho thử lại hoặc lưu giỏ theo phạm vi cửa hàng hỗ trợ. Không tự dùng phí của lần tính cho địa chỉ khác. Không hiển thị “Miễn phí” bằng cách thay dữ kiện thiếu thành 0.

Một giá trị từ lần trước chỉ được dùng như ước tính nếu chính sách cho phép, còn đủ tương thích và nhãn nói rõ. Không để báo giá ước tính tự chuyển thành nghĩa vụ thu mà khách không thấy bước xác nhận kết quả thật.

### 8.3. Hai khách nhìn cùng một giá của chiếc cuối

Giả sử biến thể A còn một chiếc có thể giữ ở Bắc. Hai khách đều đã có giá đầy đủ cho một A và cùng bấm xác nhận. Giá hợp lệ không có nghĩa cả hai được nhận hàng. Chỉ tối đa một quyền giữ hợp lệ được tạo cho chiếc đó; yêu cầu thua không tạo đơn thành công, không thu theo tổng cũ và không giữ lặp.

Nếu giỏ thua còn B và cửa hàng cho mua phần hợp lệ, phải tính lại tiền hàng, ngưỡng mã, phí và tổng cho phần còn lại. Khách chọn mua tiếp mới được tạo giao dịch mới. Không tự bỏ A để thu tổng B hoặc âm thầm chuyển nhà bán đắt hơn.

### 8.4. Khách gửi lại yêu cầu nhận đơn

Một yêu cầu đã thành công với mã R1 và nội dung xác nhận Q1 không được tạo đơn/giữ/thu lần hai khi được gửi lại, kể cả lúc bảng giá đã đổi. Kết quả trả về phải nối đúng D1 và trạng thái hiện tại của D1 theo chính sách, không tính lại giá cho cùng ý định cũ.

Nếu cùng R1 nhưng đổi địa chỉ sang Nam hoặc đổi số lượng, đó là nội dung xung đột. Hệ thống không coi đây là một lần gửi lại hợp lệ rồi thu thêm phần chênh. Cần trả kết quả xung đột và đưa khách vào một lần xác nhận mới với mã phù hợp.

### 8.5. Tiền đến khi báo giá hoặc quyền giữ đã kết thúc

Một báo giá từng hợp lệ không bảo đảm giữ tồn vô hạn. Chính sách phải chỉ rõ xử lý khi quyền nhận/giữ đã kết thúc nhưng tiền về sau đó. Không tự phục hồi đơn, dùng một địa chỉ mới để đổi giá hay mua lại thay khách.

Cần ghi nhận khoản tiền thực đến, liên kết tham chiếu và theo dõi nghĩa vụ xử lý theo quyết định đã chốt. Nếu phải hoàn thì chỉ báo đã hoàn khi có kết quả thành công. Thông báo tiền lặp không tạo thêm nghĩa vụ cho cùng một khoản thực thu.

## 9. Bảng quyết định và dữ liệu cần lưu để giải thích một con số

### 9.1. Bảng quyết định hiển thị

| Mã | Tình trạng đầu vào | Kết quả được phép hiển thị | Hành động tiếp theo |
|---|---|---|---|
| HG-01 | Chưa chọn SKU; sản phẩm có nhiều biến thể công khai | Khoảng hoặc “từ” của tập có căn cứ, nêu điều kiện | Chọn SKU; không dùng giá cha làm giá dòng mua |
| HG-02 | Chọn A, chưa biết nhóm và vùng | Giá công khai theo vùng hoặc yêu cầu chọn vùng | Không đưa giá thành viên vào số đang áp dụng |
| HG-03 | Nhóm đã xác thực, chưa biết vùng | Khoảng hàng theo đúng nhóm; phí còn thiếu | Chọn vùng, rồi bổ sung địa bàn nếu cần |
| HG-04 | Biết vùng nhưng địa bàn chưa đủ tính phí | Tiền hàng đúng vùng; phí/tổng chưa xác định | Bổ sung dữ kiện đúng mức cần tính |
| HG-05 | Mã tồn tại nhưng quyền/lượt dùng chưa rõ | Mô tả cơ hội giảm riêng; chưa khấu trừ | Kiểm tra mã trên đúng phiên bản giỏ |
| HG-06 | Đủ ngữ cảnh, phí và mã đã có kết quả | Báo giá tách dòng và tổng đầy đủ | Cho khách xác nhận; kiểm lại tại điểm nhận |
| HG-07 | Đổi địa chỉ, lượng, nhóm hoặc chào bán | Hủy hiệu lực sử dụng báo giá không còn tương thích | Tính lại và nêu chênh lệch trước nhận |
| HG-08 | Phí lỗi hoặc dữ liệu giá xung đột | Phần đã biết vẫn có nhãn; phần lỗi không thành 0 | Thử lại/khắc phục; chưa thu theo tổng thiếu |
| HG-09 | Địa chỉ được xác nhận không giao được | Nêu không đáp ứng, không giả là đang tính | Khách chọn địa chỉ/phương án/phần hàng khác |
| HG-10 | D1 đã nhận rồi giá hoặc nhóm thay đổi | Giá và quyền lợi lịch sử của D1 | Thay đổi sau nhận phải có quy trình riêng |
| HG-11 | Cùng R1 và cùng nội dung đã thành công | Kết quả D1, không tạo thêm cam kết | Giữ liên kết ý định cũ; không tính lại như đơn mới |
| HG-12 | Trả một phần D1 được chấp thuận | Khoản hoàn từ lượng và thực trả lịch sử | Theo dõi nghĩa vụ, yêu cầu và kết quả hoàn riêng |

### 9.2. Hồ sơ báo giá và hồ sơ đơn không thay thế nhau

Báo giá cần đủ dữ kiện để tái hiện: các dòng/chào bán, lượng, khu vực và mức đầy đủ địa chỉ đã dùng, nhóm xác thực, phiên bản quy tắc, mã và kết quả kiểm tra, thành phần tiền, thời điểm, hạn hiệu lực nếu có, trạng thái ước tính hay đầy đủ. Không cần sao chép dữ liệu cá nhân thừa vào nhật ký chỉ để ghi giá.

Đơn đã được nhận cần lưu căn cứ đã cam kết và phân bổ theo dòng/lượng, không chỉ tham chiếu một bảng giá có thể sửa. Phần sau mua còn cần lượng đã hủy/trả, nghĩa vụ hoàn, số đã hoàn, số đang xử lý và tham chiếu liên quan. Từ đó mới giải thích được vì sao khách từng thấy 1.000.000–1.060.000đ, sau xác thực đã trả 840.000đ và sau trả một A còn thu ròng 597.000đ.

Bằng chứng hiển thị nên lưu cả nhãn hoặc loại thông điệp đã dùng, không chỉ số. Con số 810.000đ có thể đúng nếu gọi là tiền hàng sau mã nhưng sai nếu gọi là tổng phải trả.

## 10. Tiêu chí nghiệm thu có thể quan sát

1. **Không lộ giá nhóm chưa có quyền:** Với khách chưa đăng nhập, cùng A và vùng Bắc, giá áp dụng không phải 270.000đ. Nếu giới thiệu giá thành viên, điều kiện và hành động kiểm tra phải tách khỏi giá đang áp dụng.
2. **Giá theo đúng SKU:** Chọn màu/cỡ cụ thể làm giá hoặc khoảng theo đúng SKU. Giá rẻ của SKU khác không được dùng để giữ nhãn thấp.
3. **Khoảng hàng đúng phạm vi:** Với G1 chưa biết nhóm/vùng, khoảng công khai là 1.000.000–1.060.000đ, không gọi là tổng gồm giao và không đưa mã chưa được kiểm tra vào phép tính.
4. **Không bịa cận trên phí:** Địa bàn đặc biệt chưa có phí không được gán mức 60.000đ hoặc dùng mức này chứng minh trần tổng thanh toán.
5. **Không yêu cầu thừa dữ kiện:** Nếu tỉnh đủ chọn bảng giá, khách xem được giá hàng vùng sau chọn tỉnh mà chưa phải nhập số nhà. Giao diện vẫn yêu cầu dữ kiện tiếp theo khi cần tính phí thực tế.
6. **Phí thiếu không thành miễn phí:** Với tiền hàng sau mã 810.000đ nhưng phí chưa biết, tổng phải trả chưa xác định; phí không hiển thị 0đ và thao tác thu không dùng 810.000đ như tổng chốt.
7. **Báo giá đầy đủ đúng tiền:** Thành viên Bắc, G1, M90 hợp lệ và phí 30.000đ cho Q1 có tổng 840.000đ; A/B sau mã lần lượt 486.000đ và 324.000đ.
8. **Đổi vùng có giải thích đúng:** Đổi sang Nam trước nhận tạo tổng 924.000đ nếu mọi quyền còn đạt; phần tăng gồm giá A 54.000đ và phí 30.000đ; cần xác nhận mới.
9. **Đổi lượng xét lại ngưỡng:** Nhánh một A/một B ở Bắc có tiền hàng 630.000đ, M90 không áp dụng và tổng 660.000đ. Không dùng khoản hoàn lịch sử để sửa giỏ.
10. **Quyền nhóm đổi đúng thời điểm:** Mất nhóm trước nhận làm tính lại theo chính sách; thay nhóm sau D1 không tự sửa tổng hay khoản hoàn lịch sử.
11. **Phản hồi cũ không ghi đè:** Q-Bac đến muộn sau Q-Nam không thay số hiện tại của địa chỉ Nam và không trở thành báo giá được xác nhận.
12. **Lỗi và không đáp ứng khác nhau:** Lỗi tính phí cho trạng thái chưa tính được; kết quả không giao được cho hành động đổi phương án phù hợp, không giả làm lỗi tạm hoặc phí 0.
13. **Chiếc cuối không bán hai lần:** Hai xác nhận hợp lệ về giá tranh một A chỉ tạo tối đa một quyền giữ cho A. Yêu cầu thua không thu theo tổng cũ.
14. **Mua phần còn lại cần tính và chọn lại:** Bỏ A vì hết hàng không tự giữ M90 hoặc tự nhận đơn B; giá, ngưỡng, phí, tổng và xác nhận phải khớp phần còn lại.
15. **Gửi lại không đổi giá đã nhận:** R1 cùng nội dung trả đúng D1, không tạo đơn, giữ tồn hay khoản thu mới kể cả khi giá hiện hành đã đổi.
16. **Cùng mã nhưng khác nội dung:** R1 đổi địa chỉ hoặc lượng bị phát hiện xung đột; không trả kết quả thành công cũ như thể áp cho nội dung mới.
17. **Hoàn đúng lượng lịch sử:** D1 trả một A được chấp thuận tạo nghĩa vụ 243.000đ; chỉ ghi đã hoàn sau kết quả thành công, không hoàn 270.000đ/300.000đ hay xét lại ngưỡng M90.
18. **Hoàn lặp và đối chiếu:** RF1 được báo thành công hai lần vẫn hoàn 243.000đ một lần; đã hoàn cộng phần giữ và phí bằng 840.000đ. Hàng trả chưa qua quyết định tồn không tự trở thành hàng được bán lại.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả trong hành trình mua | Cách đặc tả lại |
|---|---|---|
| Gọi mọi số là “Giá” hoặc “Tổng” | Khách không biết số nào còn thiếu phí | Gắn nhãn đúng thành phần và mức chắc chắn ngay cạnh số |
| Lấy giá thành viên để quảng bá như áp dụng cho mọi người | Kỳ vọng sai, giỏ tăng bất ngờ sau xác thực | Tách giá áp dụng và cơ hội có điều kiện; không khấu trừ trước quyền |
| Lấy vùng thiết bị làm địa chỉ nhận chắc chắn | Giá và khả năng giao sai khi mua tặng | Dùng để đề xuất ngữ cảnh xem, cho khách nhận biết và đổi trước mua |
| Đưa phí thiếu hoặc lỗi thành 0đ | Thu thiếu, gây cảm giác bị thêm phí cuối cùng | Dùng trạng thái chưa xác định/chưa tính được, không dùng số không thay dữ kiện |
| Cộng các giá thấp nhất không cùng điều kiện | Giỏ ước tính không có giao dịch nào thực hiện được | Tính theo cùng SKU, nhóm, vùng, lượng và chào bán có căn cứ |
| Báo khoảng tổng khi chỉ biết khoảng tiền hàng | Cận trên bị phá bởi phí chưa biết | Chỉ gọi đúng khoảng hàng; nêu tổng chưa xác định |
| Tái dùng báo giá sau khi đổi lượng hoặc địa chỉ | Mã sai ngưỡng, phí sai vùng, thu sai tổng | Gắn kết quả với phiên bản ngữ cảnh và kiểm lại tương thích |
| Phản hồi về sau luôn thắng | Giá Bắc có thể hiện cùng địa chỉ Nam | Chỉ nhận kết quả khớp ngữ cảnh hiện tại, không dựa thứ tự tới |
| Cho rằng có giá nghĩa là có tồn | Hai người cùng nhận chiếc cuối | Kiểm và giữ lượng ở điểm tạo cam kết; xử lý rõ bên không được nhận |
| Đổi tổng giỏ trước nhận giống hoàn tiền sau mua | Giữ sai ưu đãi hoặc thu hồi ưu đãi đã cam kết | Tách tính lại trước nhận khỏi phân bổ lịch sử sau nhận |
| Gửi lại yêu cầu tạo lần tính/thu mới | Nhân đơn, nhân giữ hoặc thu hai lần | Nối mã và nội dung tới cùng kết quả; nội dung đổi thì xử lý xung đột |
| Sửa giá hiện hành rồi dùng để hoàn D1 | Khách hoàn thiếu/thừa, không đối chiếu được | Hoàn theo dòng/lượng và thực trả lịch sử, theo dõi lũy kế |

## Bài thực hành

### Bài 1. Viết hợp đồng hiển thị cho bốn trạng thái

Dữ kiện riêng cho bài: G1 gồm hai A và một B, tiền VND. A công khai Bắc/Nam lần lượt 300.000đ/330.000đ một chiếc, A thành viên 270.000đ/297.000đ. B công khai 400.000đ, thành viên 360.000đ ở cả hai vùng. Giá hàng đã gồm thuế; không có khoản tiền khác ngoài phí giao. M90 giảm 90.000đ khi tiền hàng sau chọn nhóm từ 900.000đ và đúng quyền sử dụng; mã chưa kiểm tra không được tự trừ. Bắc thông thường có phí 30.000đ khi đã xác nhận địa bàn và dịch vụ. Chưa có cam kết đơn hoặc khoản thu. Xét bốn trạng thái độc lập:

- T1: khách chưa đăng nhập, chưa biết vùng; mã M90 chưa kiểm tra.
- T2: thành viên đã xác thực, chưa biết vùng; M90 chưa kiểm tra.
- T3: thành viên Bắc, đủ địa bàn, M90 hợp lệ nhưng dịch vụ tính phí đang lỗi.
- T4: thành viên Bắc, M90 hợp lệ, phí giao được xác nhận 30.000đ.

1. Ghi số tiền hàng hoặc khoảng tiền hàng đúng cho từng trạng thái, không đưa khoản chưa có quyền vào số đang áp dụng.
2. Viết nhãn phí và tổng cho từng trạng thái, phân biệt chưa biết địa chỉ với lỗi tính phí.
3. T1 có được hiện giá thành viên 900.000đ làm giá áp dụng không? T3 có được thu 810.000đ không? Giải thích bằng phạm vi số tiền.
4. Đề xuất đúng hành động tiếp theo cho từng trạng thái. Không yêu cầu địa chỉ nhà chi tiết nếu mới chỉ cần chọn vùng xem giá.

<details>
<summary>Tự đối chiếu bài 1</summary>

1. T1: tiền hàng công khai dự kiến 1.000.000–1.060.000đ. T2: tiền hàng theo nhóm đã xác thực 900.000–954.000đ, chưa trừ M90. T3: tiền hàng 900.000đ, giảm 90.000đ, sau giảm 810.000đ. T4 giống tiền hàng T3, cộng phí 30.000đ để thành tổng 840.000đ.
2. T1/T2 ghi phí cần địa chỉ đủ chi tiết và phương án giao, tổng chưa xác định. T3 ghi phí chưa tính được, có hành động thử lại; tổng chưa xác định, không ghi miễn phí. T4 ghi phí 30.000đ và tổng 840.000đ. Hai loại thiếu không dùng chung một thông báo lỗi.
3. T1 không có quyền dùng giá thành viên nên không được coi 900.000đ là giá áp dụng. Có thể giới thiệu riêng quyền lợi cần xác thực. T3 không được thu 810.000đ như tổng chốt vì đó chỉ là tiền hàng sau giảm, chưa có phí cần thiết của giao dịch mẫu.
4. T1 có thể chọn vùng và đăng nhập kiểm tra quyền; T2 chọn vùng, sau đó bổ sung địa bàn cần tính giao. T3 thử lại tính phí hoặc lưu giỏ; không ép đổi địa chỉ chỉ để tránh lỗi. T4 cho xem đầy đủ và xác nhận, sau đó vẫn kiểm điều kiện nhận đơn và giữ tồn tại điểm cam kết.

</details>

### Bài 2. Phân biệt thay giỏ trước nhận và trả hàng sau mua

Mỗi nhánh độc lập, không cộng dồn. Cả hai dùng giá thành viên Bắc: A 270.000đ/chiếc, B 360.000đ/bộ. M90 giảm 90.000đ khi tiền hàng trước mã từ 900.000đ; phí giao 30.000đ. Không có khoản tiền khác.

- Nhánh X: giỏ đang có hai A/một B, chưa được nhận. Khách bỏ một A rồi xác nhận lại.
- Nhánh Y: D1 hai A/một B đã được nhận, đã thu 840.000đ và giao đủ. Giảm phân bổ A 54.000đ cho hai chiếc, B 36.000đ. Một A được chấp thuận trả; chưa có hoàn trước đó. Chính sách bảo lưu ưu đãi phần giữ, phí giao không hoàn. Giá hiện tại của A đã tăng thành 310.000đ.

1. Tính tổng mới của X và chỉ rõ tình trạng M90.
2. Tính nghĩa vụ hoàn của Y, thu ròng sau hoàn và giá trị phần hàng/phí giữ lại.
3. Vì sao không dùng một phép “trừ giá một A” giống nhau cho X và Y?
4. Nếu RF1 của Y đang xử lý rồi nhận hai lần xác nhận thành công, trạng thái và lũy kế tiền phải thế nào?

<details>
<summary>Tự đối chiếu bài 2</summary>

1. X có tiền hàng 270.000 + 360.000 = 630.000đ, dưới ngưỡng nên M90 không áp dụng; tổng mới 660.000đ. Phải trình bày việc mất mã và xác nhận trước nhận giao dịch mới.
2. Y hoàn 243.000đ cho một A: 270.000 − 54.000/2. Thu ròng 840.000 − 243.000 = 597.000đ, gồm A còn lại 243.000đ, B 324.000đ và phí 30.000đ. Giá hiện tại 310.000đ không tham gia phép hoàn.
3. X chưa có cam kết nên lượng và ngưỡng phải đánh giá lại; Y là thực hiện quyền sau mua trên phân bổ lịch sử với chính sách bảo lưu. Trừ 243.000đ khỏi giỏ X giữ sai lợi ích, còn hoàn 270.000đ hay 310.000đ cho Y làm sai thực trả.
4. Khi chỉ lập RF1/đang xử lý, chưa ghi đã hoàn. Sau xác nhận thành công, lũy kế là 243.000đ một lần. Xác nhận lặp nối cùng RF1 và không làm tổng thành 486.000đ hoặc tạo lượng trả thứ hai.

</details>

### Bài 3. Thiết kế kết quả cho đổi địa chỉ, chiếc cuối và gửi lại

Cửa hàng ở nhánh này có một chiếc A đủ điều kiện giữ tại Bắc; B đủ tồn. Khách K1 và K2 đều là thành viên, giỏ mỗi người gồm một A/một B; M90 không đạt ngưỡng. Giá hàng Bắc là 630.000đ và phí 30.000đ, tổng 660.000đ. Hai khách nhìn báo giá đầy đủ cùng thời điểm. Chính sách yêu cầu đủ cả giỏ mới nhận; nếu không đủ, khách có thể chủ động chuyển sang chỉ mua B sau khi nhận báo giá và xác nhận mới.

Cùng lúc đó, trong một chuỗi giao diện riêng, K3 có giỏ hai A/một B và đổi Bắc sang Nam trước nhận. Q-Nam tổng 924.000đ trả trước, Q-Bac tổng 840.000đ trả sau. Dữ kiện riêng cho K3: giá thành viên A Bắc/Nam 270.000đ/297.000đ một chiếc, B 360.000đ cả hai vùng; M90 giảm 90.000đ từ tiền hàng 900.000đ và còn quyền ở cả hai vùng; phí Bắc/Nam 30.000đ/60.000đ. Cả hai địa bàn thông thường giao được; không có khoản tiền khác. Chuỗi K3 không tranh chiếc A của K1/K2.

1. Viết kết quả cho K1/K2 khi cùng xác nhận, giả sử K1 giữ được A trước. Nêu đơn, giữ tồn và tiền của cả hai, không chỉ thông báo màn hình.
2. Nếu K2 chọn chỉ mua B ở Bắc, giá thành viên B 360.000đ và phí giỏ một B vẫn 30.000đ, tổng mới là bao nhiêu? Có cần chọn/xác nhận lại không?
3. R1 của K1 được gửi lại cùng nội dung sau khi giá công khai đổi. Sau đó lại có một yêu cầu dùng R1 nhưng đổi địa chỉ. Mỗi yêu cầu phải được nhận diện thế nào?
4. Xác định con số K3 được nhìn và được xác nhận sau khi cả hai phản hồi đã đến. Nêu một tiêu chí nghiệm thu chặn phản hồi cũ.

<details>
<summary>Tự đối chiếu bài 3</summary>

1. K1 được nhận một đơn theo tổng 660.000đ và có đúng một quyền giữ A, không giữ hai lần khi chuyển trạng thái. Nếu thanh toán thành công thì ghi một khoản thu đúng tổng. K2 không đủ giỏ nên chưa được nhận, không giữ B treo ngoài chính sách và không phát sinh thu theo 660.000đ. Nếu có tác vụ tạm trước quyết định, phải kết thúc đúng theo nhánh thất bại, không để cam kết mồ côi.
2. K2 có tổng 360.000 + 30.000 = 390.000đ, không có M90. Khách phải chủ động chọn mua B và xác nhận báo giá mới; hệ thống không âm thầm bỏ A rồi thu 390.000đ.
3. R1 cùng nội dung đã thành công nối kết quả cũ của K1 và trạng thái thực tế, không tạo đơn/giữ/thu mới hoặc định giá lại. R1 khác địa chỉ là xung đột nội dung, không áp kết quả cũ cho địa chỉ mới và không tự thu thêm; cần một ý định/xác nhận hợp lệ mới.
4. K3 vẫn thấy địa chỉ Nam và tổng 924.000đ của ngữ cảnh hiện tại; Q-Bac đến muộn không thay giá. Tiêu chí mẫu: Cho Q-Nam đã hiển thị cho phiên bản địa chỉ hiện hành, khi Q-Bac của phiên bản cũ đến, số tiền và đối tượng được xác nhận không đổi; bằng chứng lưu kết quả bị loại cùng phiên bản liên quan, không chứa dữ liệu cá nhân thừa.

</details>

### Bài 4. Thiết kế hợp đồng khi quyền giảm phụ thuộc vùng chưa chọn

Dữ kiện độc lập với G1/D1: nhà bán S2 công khai giỏ gồm một M và hai N, VND, giá đã gồm thuế. M giá công khai vùng X/Y là 500.000đ/550.000đ, giá thành viên 400.000đ/440.000đ. N công khai 125.000đ/chiếc, thành viên 100.000đ/chiếc ở cả hai vùng. X/Y là toàn bộ tập vùng tính giá hàng, không được ghép giá từ nhà bán khác. Phí cả giỏ ở địa bàn thông thường đã kiểm chứng là X 20.000đ, Y 40.000đ; tỉnh đủ chọn giá hàng nhưng cần mã địa bàn để xác nhận phí và giao được. Địa bàn đặc biệt chưa có cận trên phí.

Mã G80 giảm 80.000đ khi tiền hàng sau chọn nhóm từ 640.000đ; quyền, lượt và thời gian phải được kiểm tra cho giỏ tương ứng. Khi đề nêu quyền mã hợp lệ thì chỉ ngưỡng tiền còn phụ thuộc vùng; khi đề nêu G80 đạt thì mọi điều kiện đã được kiểm tra. Giảm phân bổ theo giá trị từng dòng; hoàn sau mua bảo lưu ưu đãi phần giữ, không hoàn phí giao. Không có khoản hay nguồn trả khác; tồn đủ khi nhận đơn. Mỗi yêu cầu dưới xét đúng giai đoạn được nêu, không cộng các nhánh địa bàn.

1. Khách chưa xác thực nhóm, chưa chọn vùng, G80 chưa kiểm tra. Viết khoảng tiền hàng công khai và hai nhãn phí/tổng; có được hiện 600.000đ như tiền đang áp dụng không?
2. Khách đã là thành viên nhưng chưa biết vùng. Tính tiền hàng X/Y và cho biết vì sao không được trừ G80 khỏi cả hai mức, dù quyền mã hợp lệ. Đề xuất cách hiển thị không gây hiểu nhầm.
3. Khách chọn Y, đủ địa bàn thông thường, G80 đạt. Tính báo giá đầy đủ; sau đó phản hồi phí X của ngữ cảnh cũ đến muộn. Viết một tiêu chí Given–When–Then bảo vệ tổng được xác nhận.
4. Đơn Y đã được nhận đúng báo giá ở câu 3, thu thành công và giao đủ; một N được chấp thuận trả, chưa có hoàn nào. Tính phân bổ M/N, tiền hoàn một N và thu ròng sau xác nhận hoàn thành công. Nêu cách xử lý một yêu cầu gửi lại khi khoản hoàn chưa rõ kết quả.

<details>
<summary>Đáp án gợi ý bài 4</summary>

1. Công khai X là 500.000 + 2 × 125.000 = 750.000đ; Y là 550.000 + 250.000 = 800.000đ. Hiện “Tiền hàng công khai dự kiến 750.000–800.000đ tùy vùng”; phí cần địa bàn, tổng chưa xác định. 600.000đ thuộc quyền thành viên X chưa được xác thực nên không được gắn là giá áp dụng.
2. Thành viên X: 400.000 + 200.000 = 600.000đ, dưới ngưỡng; Y: 440.000 + 200.000 = 640.000đ, đạt ngưỡng. Có quyền dùng mã chưa có nghĩa mọi ngữ cảnh đạt điều kiện lượng/tiền. Có thể hiện tiền hàng trước mã 600.000–640.000đ, kèm G80 chỉ áp dụng khi đủ ngưỡng và yêu cầu chọn vùng; hoặc trình hai phương án tách biệt X 600.000đ không mã/Y 560.000đ sau mã nếu cả kết quả kiểm tra đều đầy đủ. Không gọi 520.000–560.000đ là khoảng sau mã, không gọi khoảng hàng là tổng có phí.
3. Y: 640.000 − 80.000 + 40.000 = 600.000đ. Given địa bàn Y hiện hành đã có báo giá đúng giỏ và G80, When phản hồi phí 20.000đ thuộc X cũ đến, Then Y vẫn có phí 40.000đ/tổng 600.000đ, kết quả X không được dùng cho xác nhận. Bằng chứng gồm phiên bản ngữ cảnh và khoản phí, không chỉ ảnh tổng.
4. M được giảm 80.000 × 440.000/640.000 = 55.000đ, thực trả 385.000đ. Hai N giảm tổng 25.000đ, thực trả 175.000đ, mỗi N 87.500đ. Hoàn một N là 87.500đ; thu ròng 512.500đ = M 385.000 + N còn lại 87.500 + phí 40.000. Không tính lại ngưỡng trên giỏ còn giữ. Khi kết quả hoàn chưa rõ, theo dõi/đối soát cùng nghĩa vụ và tham chiếu; không ghi đã hoàn, không tạo yêu cầu tiền mới độc lập chỉ vì gửi lại. Sau thành công, kết quả lặp không tăng hoàn lũy kế.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “chưa tính được phí” khác “phí đã xác nhận bằng 0”, dù màn hình đều chưa có khoản phải cộng thêm?
2. Khi nào khoảng min–max của các mức giá có thể dùng hữu ích, và khi nào phải yêu cầu thêm dữ kiện thay vì tự tạo khoảng?
3. Một người dùng vừa đăng nhập có đủ căn cứ để dùng giá thành viên và địa chỉ mặc định cho đơn đang mua không?
4. Vì sao báo giá đủ thành phần tiền vẫn có thể thất bại tại điểm nhận đơn?
5. Nếu người mua đổi khu vực xem sau khi D1 đã được nhận, có nên dùng vùng mới tính lại tiền hoàn cho D1 không?
6. Cần lưu thêm gì ngoài con số tổng để chứng minh thông báo giá và quyết định thu là đúng?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Chưa tính được là thiếu kết quả hợp lệ hoặc lỗi, chưa có số để chốt tổng; 0 là kết quả nghiệp vụ xác nhận miễn/không thu phí cho đúng giỏ và địa bàn. Thay trạng thái chưa biết bằng 0 làm sai kỳ vọng và có thể thu sai.
2. Tập ứng viên phải đủ, được công bố và cùng SKU/chào bán, đơn vị, tiền tệ cùng quyền có thể áp dụng. Nếu thiếu cận phí, trộn nhóm không có quyền hoặc khác đơn vị/thuế, khoảng gây hiểu nhầm; chỉ nêu phần có căn cứ hoặc hỏi đúng đầu vào còn thiếu.
3. Không tự động. Cần xác thực nhóm còn hiệu lực và xác định địa chỉ đang chọn theo hợp đồng mua; tài khoản có địa chỉ lưu không chứng minh đó là nơi nhận lần này. Giá tính lại phải gắn ngữ cảnh hiện hành.
4. Báo giá không đồng nghĩa quyền giữ tồn, không bảo đảm điều kiện vẫn đạt hay khách không sửa giỏ. Điểm chấp nhận kiểm tương thích, hiệu lực và giữ được lượng; nếu thất bại phải giải thích và có lựa chọn/xác nhận mới, không tự nhận phần còn lại.
5. Không. Khu vực xem mới phục vụ khám phá hoặc giao dịch mới; D1 và nghĩa vụ hoàn dựa trên giá, phân bổ cùng quyền đã cam kết, trừ thay đổi giao dịch được xử lý riêng theo chính sách.
6. Giữ loại/nhãn tiền, SKU/chào bán/lượng, mức đầy đủ địa bàn, quyền nhóm, kết quả mã/phí, phiên bản giỏ/quy tắc, hiệu lực và bằng chứng xác nhận. Sau mua bổ sung phân bổ, lượng trả, nghĩa vụ và tham chiếu kết quả tiền; không sao chép dữ liệu cá nhân thừa.

</details>

## Checklist nghiệm thu

- [ ] Mỗi số giá có SKU/chào bán, lượng, tiền tệ và tập điều kiện áp dụng đối chiếu được; giá của lựa chọn khác không lấp dữ kiện thiếu.
- [ ] Tách được chưa xác định, không đủ điều kiện và lỗi; chỉ hiển thị 0đ khi có kết quả xác nhận đúng phạm vi.
- [ ] Giá công khai và giá theo nhóm chưa xác thực không bị trộn thành giá đang áp dụng hoặc cận dưới giả.
- [ ] Khoảng hàng có tập ứng viên đủ và cùng cơ sở; không biến phí chưa biết thành cận trên tổng thanh toán.
- [ ] Chỉ hỏi mức địa chỉ cần cho thành phần đang tính; khu vực xem, địa chỉ lưu và địa chỉ mua được phân biệt.
- [ ] Nhãn tiền hàng, giảm, phí và tổng đúng phạm vi ngay cạnh số; thông báo chờ/lỗi hoặc tính lại tiếp cận được qua công nghệ hỗ trợ.
- [ ] Mã và bậc lượng kiểm theo giỏ hiện hành; sửa lượng, nhóm, vùng hay nhà bán làm đánh giá lại phần chịu ảnh hưởng.
- [ ] Phản hồi của ngữ cảnh cũ không thắng lựa chọn hiện tại; dữ kiện đổi vô hiệu hóa xác nhận chưa tương thích.
- [ ] Tổng tăng/giảm trước nhận được giải thích đúng thành phần và khách xác nhận lại, không tự thu theo tổng chưa hoàn chỉnh.
- [ ] Tranh chiếc cuối có đối chứng tổng lượng giữ, kết quả bên thua và không phát sinh thu/giữ treo ngoài chính sách.
- [ ] Cùng mã/cùng nội dung nối kết quả cũ; khác nội dung được phát hiện và không nhân đơn, giữ tồn hoặc khoản tiền.
- [ ] Hoàn từng phần dùng thực trả lịch sử và lượng trả; phân biệt nghĩa vụ với thành công, kiểm chống lặp và đối chiếu tổng đã thu.

## Kết luận và gói bàn giao

Giá khi thiếu địa chỉ hoặc điều kiện mua phải được thiết kế như một lời giải thích có phạm vi, không phải một con số đẹp kèm cảnh báo chung. Phần đã biết cần được dùng hữu ích; phần chưa biết phải được gọi đúng tên và có hành động tiếp theo. Một giá thấp có điều kiện không tự trở thành quyền của người đang xem.

Gói bàn giao cần thể hiện được các trạng thái chưa biết/không áp dụng/lỗi, tập đối tượng dùng để chọn giá, đầu vào tối thiểu từng thành phần, nhãn ở từng bước, cách làm mới khi ngữ cảnh đổi và bằng chứng xác nhận tổng đầy đủ. Cùng bộ ca phải chứng minh giá không thay thế quyền giữ tồn, gửi lại không nhân giao dịch và hoàn một phần vẫn bám thực trả đã phân bổ của đơn cũ. Khi làm được điều đó, người mua hiểu vì sao con số thay đổi và đội thực hiện có thể kiểm chứng từng chuyển trạng thái thay vì tự đoán từ giao diện.

## Tài liệu tham khảo

Các nguồn sau dùng để đối chiếu mô hình ngữ cảnh, mức ước tính và cách truyền đạt. Giá vùng, M90/G80, chính sách nhận đơn và bảo lưu ưu đãi trong bài là thiết kế giả định, không phải mặc định hay cam kết của các nền tảng được dẫn.

1. [Shopify Storefront API — CartCost](https://shopify.dev/docs/api/storefront/latest/objects/cartcost) — Tra cứu các thành phần chi phí giỏ và cờ cho biết subtotal/total còn là ước tính, không đánh đồng số có sẵn với tổng đã chốt.
2. [Shopify Storefront API — CartBuyerIdentity](https://shopify.dev/docs/api/storefront/latest/objects/CartBuyerIdentity) — Tra cứu vai trò quốc gia, khách hàng và công ty mua trong ngữ cảnh giỏ; dùng làm đối chiếu khi xác định giá theo quyền và nơi nhận.
3. [W3C WAI — Understanding SC 3.3.2: Labels or Instructions](https://www.w3.org/WAI/WCAG22/Understanding/labels-or-instructions) — Tra cứu cách nêu mục đích và hướng dẫn đầu vào để người mua biết cần bổ sung dữ kiện địa chỉ hoặc điều kiện nào.
4. [W3C WAI — Understanding SC 4.1.3: Status Messages](https://www.w3.org/WAI/WCAG21/Understanding/status-messages) — Tra cứu việc công nghệ hỗ trợ nhận biết thông báo kết quả, chờ hoặc lỗi không lấy tiêu điểm; áp dụng khi phí/giá được tính lại.
