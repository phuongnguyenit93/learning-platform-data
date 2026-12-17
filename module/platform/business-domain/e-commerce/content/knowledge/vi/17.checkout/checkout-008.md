# Lưu nội dung chính sách và cam kết mà khách đã chấp nhận

> **Trọng tâm bài học:** Thiết kế hồ sơ nối đúng nội dung đã cung cấp, sự chấp thuận của khách và kết quả nhận đơn với từng dòng hàng, khoản thu và quyền hoàn. **Nguyên tắc cốt lõi:** Bản chính sách hiện hành, một ô đã tích hoặc tổng tiền không đổi đều không thay thế được căn cứ bất biến của giao dịch đã nhận; mọi điều chỉnh ảnh hưởng quyền khách cần có phạm vi và sự chấp thuận phù hợp.

## Mục tiêu học tập

- Phân biệt nội dung công bố, bản đề nghị mua, sự chấp thuận của khách và kết quả nhận đơn của cửa hàng bằng các sự kiện quan sát được.
- Thiết kế bộ liên kết nội dung, phiên bản, ngôn ngữ, phạm vi dòng hàng và hành động chấp thuận đủ để đọc lại một giao dịch cũ.
- Xác định trường hợp phải xác nhận lại khi hàng, phân bổ giảm, quyền quà, nơi nhận hoặc điều kiện sau mua thay đổi dù tổng tiền bằng nhau.
- Tính toán tiền phải trả và tiền hoàn từng đơn vị từ bản tiền đã nhận, đồng thời phân biệt nghĩa vụ hoàn với khoản hoàn thành công.
- Kiểm chứng hồ sơ qua các ca gửi lại, hàng cuối, tiền đến muộn, điều chỉnh còn chờ và truy xuất nội dung lịch sử bị thiếu.

## 1. Bản chấp nhận là căn cứ của giao dịch, không phải một ô đã tích

Khách xác nhận một đơn khi màn hình ghi giao trong hai ngày, được dùng mã giảm 100.000đ và có thể trả từng món theo chính sách đang áp dụng. Sáng hôm sau, trang chính sách được sửa, thời gian giao trên danh mục thay đổi và mã giảm hết hạn. Nếu đơn chỉ lưu `accepted = true` cùng đường dẫn tới trang hiện tại, cửa hàng không còn giải thích được khách đã chấp nhận điều gì. Khi khách trả một món, cả người xử lý và khách có thể đang đọc một chính sách không thuộc giao dịch đó.

Bài toán không phải lưu thật nhiều ảnh màn hình. Cần xác định **nội dung nào hình thành cam kết, phiên bản nào khách đã nhìn và chấp nhận, cửa hàng đã chấp nhận giao dịch nào, và dữ kiện nào tiếp tục được dùng khi thực hiện hoặc điều chỉnh đơn**. Một hồ sơ tốt phải nối được từ tập hàng khách chọn đến từng dòng đơn, khoản thu, quyền quà, lượng giữ và tiền hoàn, không chỉ chứng minh đã có một lần bấm nút.

Trong bài này, “bản chấp nhận” là hồ sơ nghiệp vụ của một đề nghị mua cụ thể và kết quả xử lý tương ứng. Đây là cách thiết kế yêu cầu, không phải kết luận rằng một thao tác giao diện luôn đủ hình thành hợp đồng trong mọi thị trường. Những yêu cầu bắt buộc về điều khoản, chứng từ, thời hạn lưu và quyền của khách phải được người phụ trách pháp lý xác định theo phạm vi kinh doanh; không được tự dùng cấu hình hệ thống để làm mất quyền bắt buộc.

Ba câu hỏi cần trả lời được sau nhiều tháng:

- Khách đã đồng ý đúng hàng, tiền, cách nhận và chính sách nào?
- Cửa hàng đã nhận cam kết nào, hay mới chỉ nhận một yêu cầu còn đang xử lý?
- Khi có giao thiếu, tiền đến muộn hoặc trả một phần, quyết định dựa vào bản nào và đã thực hiện phần nào?

### 1.1. Phân biệt bốn đối tượng

| Đối tượng | Ý nghĩa nghiệp vụ | Không được suy thành |
|---|---|---|
| Nội dung công bố hiện tại | Chính sách hoặc thông tin đang được website trình bày cho lần truy cập này | Chính sách của mọi đơn cũ |
| Bản đề nghị xác nhận | Tập hàng, tiền, phương án và điều khoản cụ thể có thể được khách đồng ý | Đơn đã được cửa hàng nhận |
| Sự chấp thuận của khách | Hành động gắn với đúng bản đề nghị và đúng phạm vi | Thu tiền thành công hoặc giữ hàng thành công |
| Kết quả chấp nhận của cửa hàng | Kết quả nhận hoặc từ chối đề nghị theo điều kiện đã công bố | Mọi nghĩa vụ đã được thực hiện xong |

Một khách có thể đã đồng ý Q81 nhưng cửa hàng không nhận được đủ hàng để chấp nhận đơn. Hồ sơ vẫn cần giải thích lần đồng ý và lý do không nhận, nhưng không được gắn nhãn “đã xác nhận giao đủ”. Ngược lại, khi đã có đơn O81 được nhận hợp lệ, việc Q81 hết hạn sau đó không tự làm mất cam kết của O81.

## 2. Xác định phạm vi nội dung phải được lưu

Không có một tệp “điều khoản chung” nào thay thế toàn bộ dữ kiện giao dịch. Chính sách có thể nằm ở nhiều nơi: trang sản phẩm, lựa chọn biến thể, chương trình mã, phần giao hàng, chính sách trả hàng và màn hình xác nhận. Phân tích cần đi theo **quyết định mà khách chấp nhận**, thay vì chỉ theo vị trí văn bản trên website.

### 2.1. Nhóm nội dung theo hậu quả đối với khách

| Nhóm | Nội dung cần tái dựng | Ví dụ phải phân biệt |
|---|---|---|
| Hàng mua | Nhà bán, mã chào bán, cấu hình, đơn vị, lượng, phần chọn | Một bình thường khác một bình có khắc tên |
| Tiền | Giá và từng lớp giảm, phí, tiền phải trả, đơn vị tiền | Giá danh mục khác tiền thực trả sau mã |
| Quyền lợi | Điều kiện mã, quà, hỗ trợ giao, điểm đổi và hạn mức liên quan | Quà dự kiến khác quà đã được cam kết |
| Nhận hàng | Người hoặc vai trò nhận, nơi nhận, phương án, khoảng giao đã hứa | Dự kiến giao khác bảo đảm mốc giao |
| Thanh toán | Cách trả, số cần trả theo nguồn, hạn chờ và điều kiện thực hiện | Chọn chuyển khoản khác thực thu |
| Hủy, trả, hoàn | Phạm vi được hủy/trả, điều kiện, nền tính, phí và nhánh quà | Hoàn theo từng món khác hoàn toàn đơn |
| Đặc thù | Hàng đặt làm, dịch vụ đi kèm, lựa chọn thay thế được phép | Đồng ý khắc tên không phải đồng ý mọi cách thay hàng |

Cần lưu đủ nội dung có liên quan để hiểu bản chấp nhận. Không tự bổ sung những điều khoản chưa từng công bố cho khách chỉ vì chúng tiện cho vận hành. Nếu một quy tắc nội bộ ảnh hưởng trực tiếp đến tiền hoặc quyền khách nhưng chưa có cách công bố/chấp thuận phù hợp, đó là yêu cầu còn thiếu cần được xử lý trước khi nhận giao dịch theo quy tắc ấy.

### 2.2. Phạm vi theo dòng, nhóm và toàn lần mua

Một mã toàn giỏ có thể chỉ giảm hàng của một nhà bán. Một nhóm giao có thể nhận hỗ trợ phí nhưng không phải nhóm nào cũng được hỗ trợ. Một món quà có thể phụ thuộc hai dòng hàng mua. Vì vậy, mỗi nội dung cần có phạm vi rõ:

- **Cấp lần xác nhận:** tập hàng được chọn, tổng cần trả, chính sách chấp nhận toàn bộ hoặc một phần.
- **Cấp nhà bán/đơn nghiệp vụ:** bên chịu nghĩa vụ, điều kiện hủy, chứng từ và kênh xử lý.
- **Cấp nhóm nhận hàng:** nơi nhận, dịch vụ, phí và khoảng giao của nhóm.
- **Cấp dòng hoặc đơn vị:** cấu hình, giá phân bổ, điều kiện trả, hàng đặt làm và dịch vụ.
- **Cấp quyền lợi:** nguồn chương trình, điều kiện xét, tập nhận giảm/quà, lượng và trạng thái cam kết.

Dữ liệu không liên quan không nên được nhân vào mọi bản chấp nhận. Ví dụ, phần C đang bỏ chọn không thuộc tập mua A/B và không được ngầm chuyển thành nghĩa vụ đơn. Có thể giữ liên kết tới phiên bản lựa chọn để giải thích, nhưng không cần sao chép toàn bộ lịch sử duyệt giỏ nếu không phục vụ mục đích đã xác định.

## 3. Biểu diễn phiên bản sao cho nội dung cũ thực sự còn đọc được

Một URL có thể giữ nguyên trong khi nội dung bên trong đổi. Một mã `RET-v3` cũng chưa đủ nếu kho tài liệu cho phép sửa trực tiếp v3. Bản chấp nhận cần liên kết tới **nội dung bất biến có thể truy xuất**, hoặc chứa chính phần nội dung đã được cung cấp, cùng dữ liệu giao dịch có cấu trúc.

### 3.1. Kết hợp ba lớp thông tin

1. **Nội dung chính sách có phiên bản:** văn bản, bảng hoặc quy tắc được công bố; mã phiên bản, ngôn ngữ và phạm vi áp dụng. Bản đã được dùng phải còn đọc lại được.
2. **Bản dữ kiện của giao dịch:** hàng, lượng, cấu hình, từng lớp tiền, phân bổ, nơi nhận, phương án và các lựa chọn. Đây là nơi trả lời “đơn này cụ thể là gì”.
3. **Sự kiện chấp thuận và kết quả nhận:** ai trong vai trò nào chấp thuận bản nào, lúc nào, qua kênh nào; đề nghị được nhận, từ chối hay còn chưa rõ kết quả.

Không dùng riêng ảnh chụp để thay dữ liệu theo dòng. Ảnh hữu ích cho cách trình bày, nhưng thường khó tính lại số được hoàn. Cũng không chỉ lưu dữ liệu có cấu trúc mà bỏ văn bản giải thích phạm vi bảo lưu, phí không hoàn hoặc điều kiện quà đã cung cấp cho khách.

### 3.2. Mã băm không thay thế nội dung

Mã băm giúp phát hiện một nội dung có thay đổi so với bản đã ghi nhận hay không. Nếu chỉ còn mã băm mà không còn nội dung gốc, người xử lý không thể đọc chính sách từ mã ấy. Hồ sơ cần có nơi lưu nội dung thật, định danh bất biến và khả năng truy xuất; mã kiểm tra chỉ là một thành phần hỗ trợ tính toàn vẹn.

Một cấu trúc khái niệm có thể như sau:

```text
Bản đề nghị Q81
  Tập mua đã chọn và bản tiền theo đơn vị
  Bộ chính sách: SALE-3 / SHIP-4 / RETURN-7 / GIFT-2
  Ngôn ngữ: vi
  Cách trình bày: mẫu xác nhận XN-5 + dữ kiện Q81
  Hiệu lực đề nghị: [09:00, 09:10)

Sự kiện đồng ý CA81
  Vai trò: người mua của giao dịch Q81
  Đối tượng: Q81 và bộ chính sách nêu trên
  Hành động: xác nhận nội dung mua
  Mốc nhận sự kiện và định danh ý định I81

Kết quả cửa hàng AR81
  I81 -> O81 được nhận lúc 09:04
  Cam kết hàng/quà/phí và hạn chờ thu riêng
  Liên kết tới CA81 và nội dung Q81 bất biến
```

Đây là mô hình bàn giao nghiệp vụ, không áp đặt tên cột hay công nghệ lưu trữ. Phải chứng minh được mối quan hệ, không chỉ tạo đủ số lượng bảng.

### 3.3. Ngôn ngữ và cách trình bày cũng là một phần ngữ cảnh

Nếu khách đọc tiếng Việt, không thể chỉ giữ bản tiếng Anh hiện tại rồi khẳng định đó là nguyên văn khách đã xem. Lưu mã ngôn ngữ và đúng phiên bản nội dung của ngôn ngữ đó. Khi cùng một bộ quy tắc có cách tóm tắt trên màn hình, cần biết bản tóm tắt nào được dùng và cách truy cập phần chi tiết đã cung cấp.

Không suy rằng khách đã mở mọi liên kết chi tiết nếu chỉ có dữ kiện liên kết đã hiển thị. Phân biệt rõ “đã cung cấp”, “đã mở”, “đã chọn” và “đã chấp thuận”; chỉ ghi nhận sự kiện thực sự có căn cứ. Nếu kênh bán yêu cầu hình thức chấp thuận cụ thể, thiết kế sự kiện phù hợp cho kênh ấy thay vì gán nhãn từ một hành vi không tương đương.

## 4. Chọn mốc chốt và kiểm soát sự đồng ý đúng phiên bản

Một trang xác nhận có thể còn mở sau khi giá, địa chỉ hoặc ưu đãi thay đổi. Mốc lưu bản chấp nhận phải gắn với dữ kiện thực sự được đề nghị và sự kiện được hệ thống xử lý, không dùng một ảnh chụp tùy tiện trước hay sau thao tác.

### 4.1. Trình tự nghiệp vụ cần quan sát được

1. Dựng Q từ tập mua và ngữ cảnh hiện hành hoặc phạm vi bảo lưu hợp lệ.
2. Trình bày các điều kiện, giá và quyền quan trọng để khách ra quyết định.
3. Khi khách xác nhận, đối chiếu đúng mã/nội dung Q và quyền của người thực hiện.
4. Kiểm tra Q còn được phép dùng; phân xử nguồn lực và điều kiện cần thiết để nhận đề nghị.
5. Ghi kết quả của ý định đặt I gắn với bản khách đã đồng ý và các cam kết được nhận.
6. Trả kết quả rõ ràng; nếu chưa rõ thì giữ trạng thái đối chiếu cùng I, không hướng khách tạo giao dịch mới một cách mù quáng.

Thứ tự kỹ thuật có thể khác, nhưng không được tạo trạng thái “đã nhận đơn theo Q2” trong khi khách chỉ đồng ý Q1. Cũng không được hứa đã nhận đủ hàng khi kết quả giữ vẫn chưa được biết.

### 4.2. Khi nào phải đề nghị khách xác nhận lại?

Cần xác định trong chính sách sản phẩm các thay đổi ảnh hưởng đến đề nghị mua. Những thay đổi sau không nên bị bỏ qua chỉ vì tổng tiền không tăng:

| Thay đổi | Vì sao tổng tiền chưa đủ quyết định |
|---|---|
| Đổi nhà bán nhưng cùng SKU và giá | Bên thực hiện nghĩa vụ và chứng từ có thể khác |
| Đổi cấu hình hoặc lượng mua | Khách nhận hàng khác dù tiền bằng nhau |
| Đổi phân bổ giảm giữa A và B | Quyền hoàn từng món thay đổi |
| Đổi phương án nhận, phí hoặc khoảng giao | Chi phí và lời hứa giao không còn như trước |
| Mất quà hoặc đổi quà | Quyền nhận hiện vật thay đổi |
| Thay điều kiện hủy/trả quan trọng | Khả năng xử lý sau mua thay đổi |

Ngược lại, không cần biến mọi thay đổi nội bộ thành một lần xin đồng ý mới. Ví dụ đổi kho nội bộ nhưng vẫn đáp ứng nguyên hàng, phí, mốc nhận và các điều kiện đã hứa có thể chỉ là thay đổi phương án thực hiện. Phải có tiêu chí xác định rõ trường hợp đó; không dùng nhãn “nội bộ” để che một thay đổi thực sự ảnh hưởng quyền khách.

### 4.3. Quy tắc biên thời gian

Trong các ví dụ của bài, Q còn hiệu lực trong khoảng `[bắt đầu, kết thúc)`: tại đúng mốc kết thúc, không nhận một đề nghị mua mới theo Q. Mốc dùng để phân xử phải do hệ thống xác định nhất quán, không phụ thuộc đồng hồ trình duyệt. Một yêu cầu đã được nhận hợp lệ trước biên nhưng phản hồi tới sau biên vẫn trả kết quả của chính yêu cầu ấy; nó không biến thành một lần đặt mới.

Không dùng chung hạn báo giá, hạn giữ và hạn chờ thu. Hết hạn nguồn Q không tự giải phóng hàng của O đã được nhận. Khi đã thu đủ và chuyển thực hiện theo chính sách, tác vụ hết hạn chờ thu cũ không được tước cam kết đó.

## 5. Ví dụ hoàn chỉnh: bản Q81 và các cam kết của O81

Các quy tắc sau là **giả định học tập của riêng tình huống**. Chúng không được trình bày như chính sách chung của mọi nhà bán hay như giới hạn quyền bắt buộc của khách.

### 5.1. Dữ kiện được cung cấp trước xác nhận

Nhà bán An bán cùng một lần mua:

| Dòng | Hàng và lượng chọn | Giá trước mã | Ghi chú |
|---|---|---:|---|
| L1 | Bình A màu đen, 750 ml, 2 chiếc | 600.000đ | 300.000đ mỗi chiếc |
| L2 | Túi B, 1 chiếc | 400.000đ | Không thay thế tự động |
| L3 | Quà G, 1 chiếc | 0đ | Có khi hàng ròng sau mã từ 800.000đ |

Mã M100 giảm 100.000đ trên A và B, phân bổ theo tỷ trọng giá hàng trước mã. Phí giao tiêu chuẩn 30.000đ; chương trình hỗ trợ 20.000đ cho lần mua, khách trả 10.000đ phí. Không có khoản thuế hay phụ phí bổ sung ngoài dữ kiện này.

Q81 được lập 09:00, còn hiệu lực đến trước 09:10 cùng ngày. Khách chọn trả trước bằng chuyển khoản. Cửa hàng chỉ nhận cả tập A:2/B:1/G:1 khi giữ đủ hàng và suất quà. Hạn chờ thu là 15 phút từ lúc nhận đơn; nếu chưa thu và không còn kết quả chưa rõ, hết hạn thì kết thúc và giải phóng đúng phần chưa thực hiện. Thu thành công trong hạn chuyển sang thực hiện, không tiếp tục chịu tác vụ hết chờ thu.

Nội dung giao được cung cấp: giao tiêu chuẩn đến vùng Z1, khoảng dự kiến hai ngày từ mốc xác nhận đủ tiền theo lịch phục vụ đã công bố. Đây là **khoảng dự kiến**, không được xuất lại hồ sơ thành “cam kết chắc chắn trước 18:00 ngày thứ hai” nếu khách chưa hề được cung cấp một bảo đảm như vậy.

Bộ chính sách dùng trong Q81 gồm:

- `SALE-3`: nhận cả tập đã xác nhận, không tự thay nhà bán, cấu hình hoặc hàng khác.
- `SHIP-4`: phí và hỗ trợ như trên; trong ca trả một phần sau giao, 10.000đ phí khách đã trả không được hoàn theo giả định của bài.
- `RETURN-7`: với ca B bị lỗi được chấp nhận trả trong phạm vi chính sách, bảo lưu giá ròng của A; hoàn đúng tiền B đã trả. Quy trình cụ thể và các quyền bắt buộc vẫn do chính sách áp dụng xác định, không suy từ một nhãn lỗi tùy ý.
- `GIFT-2`: quà giá 0; trong ca lỗi bên bán của bài, miễn thu hồi G khi trả B và ghi rõ quyết định miễn. G không phát sinh khoản hoàn tiền riêng.

### 5.2. Bản tiền phải có trước khi khách đồng ý

```text
Hàng trước mã              = 600.000 + 400.000 = 1.000.000đ
Giảm cho hai A             = 100.000 × 600.000 / 1.000.000 = 60.000đ
Giảm cho B                 = 40.000đ
A-1, A-2                   = 270.000đ mỗi chiếc
B-1                        = 360.000đ
Hàng ròng                  = 900.000đ
Phí khách trả              = 30.000 − 20.000 = 10.000đ
Tổng phải trả              = 910.000đ
```

Hàng ròng 900.000đ đạt ngưỡng quà 800.000đ. Quyền G phải được nhận cùng tập mua khi đủ nguồn lực. Màn hình chỉ hiển thị tổng 910.000đ nhưng không có căn cứ phân bổ theo đơn vị sẽ gây khó khi trả một A hoặc B. Vì vậy, bản tiền gắn với Q81 phải giữ cả dữ liệu dòng và quy tắc phân bổ; không tính lại bằng giá danh mục tại ngày xử lý hoàn.

### 5.3. Khách đồng ý và cửa hàng nhận đơn

Lúc 09:04, khách xác nhận đúng Q81; hệ thống nhận sự kiện CA81 thuộc ý định I81. Kết quả giữ A:2/B:1/G:1 và điều kiện chương trình đều hợp lệ. Cửa hàng nhận O81 theo Q81 và bộ chính sách trên. Hạn chờ thu của O81 là 09:19, không phải 09:10.

Hồ sơ cần nối được:

| Thành phần | Giá trị trong ca chính | Mục đích đối chiếu |
|---|---|---|
| Phạm vi mua | A-1, A-2, B-1 và quyền G-1 | Không nhầm với phần giỏ bỏ chọn |
| Nội dung Q | Q81, ngôn ngữ vi, bản tiền 910.000đ | Khách đồng ý bản nào |
| Bộ chính sách | SALE-3/SHIP-4/RETURN-7/GIFT-2 | Đọc lại nội dung thực tế đã dùng |
| Sự kiện khách | CA81 gắn Q81/I81 lúc hệ thống tiếp nhận | Không gán đồng ý Q82 từ Q81 |
| Kết quả nhận | AR81 nhận O81 lúc 09:04 | Phân biệt đồng ý với đã nhận đơn |
| Nguồn cam kết | A:2/B:1/G:1, các định danh giữ và mốc chuyển | Giải thích một lần cam kết |
| Hạn liên quan | Q hết 09:10; chờ thu hết 09:19 | Không áp nhầm đồng hồ |
| Tiền theo đơn vị | A 270.000/270.000; B 360.000; G 0 | Tính quyền hoàn chính xác |

Đây không phải yêu cầu lưu mọi thông tin thiết bị. Chỉ thu thập bằng chứng hành động, vai trò và kênh phù hợp với mục đích; các dấu vết mở rộng cần có lý do, quyền truy cập và thời hạn lưu riêng.

### 5.4. Gửi lại sau hết hạn báo giá

Trình duyệt mất phản hồi. Lúc 09:12, khách gửi lại đúng I81 và đúng nội dung. Hệ thống phải trả O81 cùng trạng thái hiện tại, không từ chối chỉ vì Q81 hết hạn 09:10, không tạo O82 và không giữ thêm A/B/G. Nếu I81 được gửi lại nhưng đổi thành Q82 hoặc lượng A:3, đó là xung đột nội dung, không phải cùng yêu cầu để tự trả kết quả theo bản mới.

Nếu kết quả của I81 thực sự chưa rõ, phản hồi cần cho biết đang đối chiếu chính I81. Không cho phép một lần nhấn lại tự đi theo đường nhận đơn mới vì như vậy có thể nhân cả nghĩa vụ giao, lượt mã và khoản thu.

### 5.5. Thu, giao và trả B theo bản đã nhận

O81 được thu đủ 910.000đ lúc 09:06 rồi giao đủ theo ca chính. Tác vụ 09:19 không giải phóng hàng đã chuyển thực hiện chỉ vì nó còn giữ lịch cũ.

Sau giao, B-1 được nhận trả hợp lệ vì lỗi thuộc nhánh đã mô tả. Hồ sơ R81-B dùng RETURN-7 và quyết định miễn G theo GIFT-2, không dùng chính sách đang hiển thị sau đó. Số tiền:

```text
Tiền B đã trả                         = 360.000đ
Khoản điều chỉnh quà trong ca này     = 0đ, có căn cứ miễn thu hồi
Tiền hoàn B được duyệt                = 360.000đ
Sau khi hoàn thành công:
  Tiền thực thu ròng                  = 910.000 − 360.000 = 550.000đ
  Hàng A khách giữ                    = 270.000 + 270.000 = 540.000đ
  Phí đã thực hiện khách trả          = 10.000đ
  Đối chiếu                          = 540.000 + 10.000 = 550.000đ
```

Khoản hoàn đang chờ vẫn chiếm quyền hoàn B-1 tương ứng; không duyệt thêm một khoản 360.000đ cho hồ sơ trùng. Hai thông báo thành công của cùng khoản hoàn không làm tổng hoàn thành 720.000đ. Nhận B về khu kiểm tra không có nghĩa B đã trở thành hàng có thể hứa bán lại; quyết định tồn và quyết định tiền có liên quan nhưng không thay thế nhau.

### 5.6. Nhánh ngoại lệ độc lập: tiền đến sau kết thúc

Nhánh này thay ca thu 09:06, không cộng vào ca trả B. Giả sử O81 chưa thu, hết chờ hợp lệ 09:19, được kết thúc và giải phóng; B cuối đã được nhận cho người khác. Lúc 09:22 phát sinh thực thu muộn 910.000đ. Theo chính sách nhánh này, cửa hàng không tiếp tục đơn thiếu hàng.

Hồ sơ cần ghi khoản thực nhận muộn và một nghĩa vụ hoàn toàn bộ 910.000đ, đồng thời bảo toàn Q81/CA81/AR81 và lý do kết thúc. Không xóa lịch sử nhận O81, không “hồi sinh” giữ cũ, không lấy B đã cam kết cho người khác, không cộng thêm khoản hoàn B 360.000đ của ca có giao hàng. Thông báo thu hoặc hoàn lặp chỉ cập nhật cùng giao dịch theo trạng thái hợp lệ, không nhân tiền.

### 5.7. Vì sao thiết kế như vậy và sản phẩm bàn giao hoàn chỉnh

Bộ hồ sơ mẫu phải đủ để một người không tham gia lần bán vẫn giải thích được ca từ xác nhận đến hoàn B. Bốn lựa chọn thiết kế cần được bảo vệ khi rà soát:

1. **Tách Q81, CA81 và AR81:** khách đồng ý không bảo đảm cửa hàng giữ đủ B/G. Tách ba đối tượng giúp ghi đúng lần chấp thuận ngay cả khi đề nghị không được nhận, thay vì hứa một đơn không thể thực hiện.
2. **Giữ bản tiền đến đơn vị cùng nội dung chính sách đọc được:** tổng 910.000đ hoặc mã băm không cho biết riêng B đã trả bao nhiêu và điều kiện nào cho phép miễn thu hồi G. Hai phần dữ liệu phải cùng truy về căn cứ đã nhận để tính đúng 360.000đ.
3. **Tách hạn Q khỏi hạn chờ thu và trạng thái I:** Q hết 09:10 không xóa O81 đã nhận 09:04. Nhờ đó lần gửi lại 09:12 không tạo thêm đơn, còn tác vụ chờ thu 09:19 không giải phóng cam kết đã chuyển thực hiện sau thu 09:06.
4. **Tách ca trả B khỏi ca tiền muộn:** chỉ ca đã giao mới có quyền hoàn B 360.000đ. Ca kết thúc rồi mới nhận tiền có nghĩa vụ hoàn thực thu 910.000đ; gộp hai ca sẽ làm hoàn vượt nguồn và tạo lịch sử nhận hàng không có thật.

Sản phẩm đầu ra dưới đây là bảng quyết định nghiệp vụ cho hồ sơ Q81/O81, dùng kèm bản tiền ở mục 5.2 và nội dung chính sách ở mục 5.1. Mỗi hàng là một tình huống; hai hàng cuối thuộc hai nhánh độc lập.

| Điều kiện được quan sát | Quyết định và nội dung hồ sơ | Tiền, lượng và kết quả phải đối chiếu |
|---|---|---|
| Q81 đúng bản, CA81 hợp lệ, đủ nguồn và nhận lúc 09:04 | Ghi AR81 nhận O81; nối Q81–CA81–I81–AR81–O81 và bộ chính sách tiếng Việt | Một cam kết A:2/B:1/G:1; nghĩa vụ 910.000đ; chờ thu đến 09:19 |
| I81 đã nhận, gửi lại đúng nội dung lúc 09:12 | Trả O81 và trạng thái hiện tại; không tạo sự chấp thuận cho Q khác | Không thêm đơn, giữ, lượt mã hoặc khoản thu |
| O81 đã thu 09:06, tác vụ chờ thu cũ chạy 09:19 | Giữ diễn biến đã chuyển thực hiện, không ghi hết chờ như chưa thu | Một thực thu 910.000đ; không giải phóng phần phục vụ giao O81 |
| Ca chính đã giao; B-1 được nhận trả theo RETURN-7/GIFT-2 | R81-B nối dòng B-1, bản tiền và quyết định miễn thu hồi G; lệnh hoàn/trạng thái tách biệt | Quyền hoàn 360.000đ; khi thành công ròng 550.000đ; gửi lặp không nhân hoàn |
| Nhánh thay thế đã kết thúc, thiếu B; thực thu muộn lúc 09:22 | Giữ lịch sử nhận và kết thúc, ghi khoản thu muộn cùng nghĩa vụ hoàn; không tiếp tục đơn | Hoàn toàn bộ 910.000đ một lần; không cộng 360.000đ, không khôi phục giữ cũ |

Khi bàn giao, mỗi quyết định cần được truy xuất cùng nội dung thật và kết quả thực tế, không chỉ xuất một ảnh của bảng này. Nếu thiếu RETURN-7, hồ sơ phải báo thiếu căn cứ và chuyển đối chiếu theo thẩm quyền; bảng mẫu không cho phép tự thay bằng chính sách mới rồi kết luận khách đã đồng ý.

## 6. Bảo toàn bản cũ khi chính sách hoặc giao dịch thay đổi

Bản chấp nhận cần bất biến để giải thích lịch sử. Điều này không có nghĩa mọi dữ liệu vận hành bị khóa mãi. Cần tách **căn cứ đã được nhận** khỏi **diễn biến thực hiện** và **thỏa thuận thay đổi sau đó**.

### 6.1. Nội dung công bố mới không viết đè giao dịch cũ

Lúc 10:00, RETURN-8 được công bố cho giao dịch mới với điều kiện khác RETURN-7. O81 vẫn liên kết RETURN-7 đã dùng. Khi người xử lý mở đơn, cần nhìn thấy căn cứ lịch sử và biết nó khác bản hiện hành, không chỉ thấy một liên kết “chính sách trả hàng” dẫn tới RETURN-8.

Nếu phát hiện nội dung RETURN-7 được lưu sai do lỗi hệ thống, không sửa thầm nội dung rồi giữ nguyên mã v7. Cần ghi nhận sai lệch, bảo toàn bản đã ghi và có quy trình xác định nội dung thực tế đã cung cấp cùng cách khắc phục phù hợp. Không dùng quyền sửa dữ liệu để biến một lịch sử thiếu bằng chứng thành một lịch sử chắc chắn giả tạo.

### 6.2. Thay đổi sau chấp nhận là một hồ sơ có phạm vi

Khách đổi nơi nhận, cửa hàng đề nghị giao chậm hơn hoặc hai bên chấp thuận thay cấu hình. Hồ sơ điều chỉnh cần nêu:

- Bản gốc và phần điều khoản/dòng bị tác động.
- Người có quyền đề nghị, người cần đồng ý và cách xác định kết quả.
- Nội dung trước/sau cùng chênh lệch tiền, quyền, lịch và nguồn hàng.
- Mốc hiệu lực; phần đã thực hiện giữ nguyên hay xử lý thế nào.
- Trạng thái đề nghị, đang chờ, được chấp nhận hoặc bị từ chối.
- Liên kết tới khoản thu/hoàn hoặc thay giữ thực sự phát sinh.

Một yêu cầu đổi địa chỉ chưa được nhận không được xuất thành “địa chỉ khách đã đồng ý sau cùng”. Khi cần chấp thuận mới, phải giữ cả hồ sơ gốc và hồ sơ thay đổi, không chỉ giữ hàng cuối cùng trong một ô địa chỉ.

### 6.3. Ví dụ cùng tổng nhưng quyền hoàn khác

Trước khi nhận đơn, Q82 có cùng tổng 910.000đ với Q81 nhưng phân bổ A-1/A-2/B-1 thành 280.000/280.000/340.000đ và phí 10.000đ. Tổng vẫn đúng, nhưng quyền hoàn B giảm 20.000đ. Không thể tự ghi khách đồng ý Q82 vì họ vừa bấm một tổng bằng Q81.

Nếu Q82 là bản thay thế hợp lệ, phải làm rõ thay đổi và nhận sự đồng ý đúng bản trước khi dùng nó nhận đơn. Nếu O81 đã được nhận theo Q81 thì báo giá Q82 không được dùng để giảm quyền hoàn B của O81 xuống 340.000đ.

## 7. Gửi lại, đồng thời và kết quả chưa rõ

Hồ sơ chấp thuận dễ sai nhất tại điểm hai màn hình hoặc hai tiến trình cùng xử lý một ý định. Chỉ thêm thời gian bấm nút không đủ giải quyết.

### 7.1. Hai tab với hai bản khác nhau

Tab điện thoại giữ Q81; tab máy tính vừa đổi nơi nhận và phát hành Q82. Cần định nghĩa rõ Q81 còn được dùng theo phạm vi bảo lưu hay đã bị thay thế. Nếu đã thay thế, tab cũ phải nhận thông báo và bản cần xem lại. Không chọn Q mới nhất sau khi nhận một lần đồng ý Q cũ rồi gán sự đồng ý ấy cho Q mới.

Khi một bản đã được nhận thành đơn, tab còn lại không được tạo thêm đơn cho cùng phần mua chỉ vì nó chưa thấy kết quả. Phải đọc trạng thái ý định/phần mua đã chuyển sang đơn, thay vì chỉ kiểm tra trạng thái màn hình.

### 7.2. Cạnh tranh hàng cuối và suất quà cuối

Q có thể còn hiệu lực về giá nhưng không kèm giữ tồn. Hai khách đồng ý cùng thấy B cuối không có nghĩa cả hai có quyền nhận B. Kết quả chấp nhận phải phản ánh phân xử nguồn thực tế. Nếu điều kiện nhận cả tập thất bại, không nhận riêng A nhưng vẫn lưu hồ sơ như khách đã mua đủ A/B/G.

Nếu chính sách cho phép nhận một phần, đó phải là phạm vi mà khách được cung cấp và chấp thuận phù hợp. Không lấy một câu “có thể thay đổi” quá chung để tự chọn tập hàng, giá và quà mới mà khách chưa hề được xem.

### 7.3. Quy tắc không nhân hồ sơ có hậu quả

- Cùng ý định và cùng nội dung: đọc hoặc tiếp tục đúng kết quả đang có.
- Cùng ý định nhưng nội dung khác: trả xung đột, không tự thay nội dung đã ghi.
- Ý định khác nhưng cùng phần mua đã chuyển sang đơn: phân xử quyền đặt mới, không tạo trùng nghĩa vụ.
- Kết quả thu/hoàn lặp: gắn cùng giao dịch, chuyển trạng thái hợp lệ một lần.
- Hủy hoặc hết hạn cũ đến sau thu thành công: kiểm tra trạng thái và điều kiện thực tế trước khi giải phóng.
- Nội dung tài liệu đến sau sự kiện: không dùng thời điểm đồng bộ làm thời điểm khách đã được cung cấp.

Các quy tắc này phải thể hiện được bằng tình huống nghiệm thu, không chỉ bằng câu “hệ thống chống trùng”.

## 8. Dữ liệu, truy xuất và giới hạn sử dụng bằng chứng

Lưu được nội dung chưa chắc đã dùng được. Người hỗ trợ cần tìm đúng bản; người đối soát cần theo đúng tiền; khách cần đọc lại nội dung của chính đơn. Nhưng không vì vậy mà mọi vai trò đều có quyền xem mọi dữ kiện cá nhân hoặc sửa bằng chứng.

### 8.1. Bộ dữ liệu tối thiểu theo mục đích

| Nhóm dữ liệu | Cần trả lời | Giới hạn cần ghi trong yêu cầu |
|---|---|---|
| Định danh và liên kết | Q, sự kiện khách, I, kết quả nhận và O nối thế nào? | Không dùng tên hiển thị làm định danh duy nhất |
| Nội dung và phiên bản | Đọc được điều kiện nào đã cung cấp? | Không trỏ sang bản hiện hành có thể sửa |
| Dữ kiện theo dòng | Hàng, lượng, cấu hình, giá và phân bổ nào? | Không suy giá lịch sử từ danh mục mới |
| Thời gian và kết quả | Sự kiện được nhận khi nào, nhận hay còn chưa rõ? | Phân biệt mốc hành động, tiếp nhận và xử lý |
| Vai trò và kênh | Ai có vai trò chấp thuận trong lần mua này? | Chỉ giữ thông tin cần cho mục đích đã xác định |
| Điều chỉnh | Nội dung nào được thay, ai đồng ý, mốc nào có hiệu lực? | Không xóa căn cứ trước điều chỉnh |
| Thực hiện | Thu, giao, nhận trả, hoàn và quyền đã thực hiện bao nhiêu? | Dùng trạng thái thực tế, không ghi “đã hoàn” khi mới đề nghị |

Không lưu thông tin thanh toán nhạy cảm ngoài nhu cầu và cơ chế được phép. Trong hồ sơ nội dung chấp thuận, mã giao dịch và mô tả nguồn trả phù hợp thường phục vụ đối soát tốt hơn việc sao chép các thông tin thẻ không cần thiết. Yêu cầu cụ thể phải dựa trên thiết kế thanh toán và quy định áp dụng.

### 8.2. Quyền đọc, sửa và xuất

Vai trò hỗ trợ có thể cần đọc chính sách lịch sử và dòng tiền liên quan nhưng không cần thấy mọi dữ kiện xác minh tài khoản. Vai trò quản trị nội dung được phát hành phiên bản mới không đồng nghĩa được sửa bản đã gắn với đơn cũ. Xuất hồ sơ cho khách cần đúng phạm vi đơn của họ, tránh kéo theo thông tin nhà bán nội bộ, người khác nhận hàng hoặc các hồ sơ không liên quan.

Thời hạn lưu phải được cấu hình và phê duyệt theo loại dữ liệu, mục đích, thị trường và nghĩa vụ thực tế; bài không tự đặt một số năm chung. Nếu có yêu cầu hạn chế/xóa dữ liệu và nghĩa vụ bảo toàn hồ sơ giao dịch, cần quy trình giải quyết rõ phạm vi thay vì xóa dây chuyền toàn bộ bằng chứng hoặc giữ mọi thứ vô thời hạn.

### 8.3. Tình trạng không có đủ bằng chứng

Nếu không tìm được nội dung chính sách lịch sử, hệ thống không nên lặng lẽ thay bằng bản mới rồi hiển thị “khách đã chấp nhận”. Cần đánh dấu thiếu căn cứ, phạm vi ảnh hưởng, nguồn có thể đối chiếu và người có quyền quyết định cách xử lý. Một liên kết hỏng là lỗi vận hành quan trọng nếu nó khiến người xử lý không còn đọc được điều kiện đã dùng để ra quyết định tiền hoặc quyền.

## 9. Luồng nghiệp vụ và đầu ra bàn giao

```mermaid
flowchart TD
    A["Khách yêu cầu xác nhận bản Q"] --> B{"Ý định I đã có kết quả?"}
    B -->|"Có, cùng nội dung"| C["Trả kết quả và căn cứ đã lưu"]
    B -->|"Có, khác nội dung"| D["Báo xung đột, không ghi đè"]
    B -->|"Chưa rõ"| E["Đối chiếu chính I, không tạo mới"]
    B -->|"Chưa xử lý"| F{"Q còn được dùng và đúng phạm vi?"}
    F -->|"Không"| G["Giải thích thay đổi, đề nghị xem lại"]
    F -->|"Có"| H{"Đủ điều kiện và nguồn lực để nhận?"}
    H -->|"Không"| I["Ghi lý do không nhận, xử lý phần giữ phù hợp"]
    H -->|"Có"| J["Lưu liên kết nội dung, đồng ý và kết quả nhận"]
    J --> K["O theo dõi thu, giao và quyền từng dòng"]
    K --> L["Điều chỉnh hoặc trả: dùng căn cứ lịch sử và phần đã thực hiện"]
```

Sơ đồ mô tả kết quả nghiệp vụ, không khẳng định các bước lưu và giữ nằm trong một giao dịch kỹ thuật duy nhất. Dù triển khai thế nào, phải có cách phát hiện và khắc phục kết quả chưa rõ, không báo nhận thành công khi hồ sơ cam kết hoặc nguồn lực chưa được xác định đủ.

Đầu ra bàn giao nên có:

1. Danh mục nội dung theo phạm vi lần mua, nhà bán, nhóm và dòng.
2. Quy tắc phát hành/đọc lại phiên bản bất biến, ngôn ngữ và bản trình bày.
3. Quy tắc xác nhận đúng nội dung, hiệu lực và điều kiện nhận.
4. Ma trận khi cần đồng ý lại và khi chỉ cập nhật thực hiện.
5. Sổ liên kết Q–CA–I–AR–O–điều chỉnh–thu/hoàn.
6. Bộ tình huống cạnh tranh, gửi lại, tiền muộn và trả từng phần.
7. Quyền truy cập, thời hạn lưu và cách báo thiếu căn cứ đã được phê duyệt.

## 10. Kiểm tra khả năng đối soát xuyên suốt

Một hồ sơ đúng phải giúp hai bộ phận đọc cùng một giao dịch nhưng trả lời câu hỏi khác nhau mà không mâu thuẫn. Bộ phận nội dung biết RETURN-7 là bản nào; bộ phận kho biết A/B/G đã giữ, xuất và nhận trả bao nhiêu; bộ phận thanh toán biết 910.000đ đã thu và 360.000đ đã hoàn; hỗ trợ khách biết tại sao vẫn giữ G.

### 10.1. Các phép đối chiếu cần giữ

```text
Tiền theo đơn vị hàng + phí khách chịu = nghĩa vụ tiền đã nhận
Tổng giảm phân bổ = tổng khoản giảm được chấp nhận
Lượng đã xuất + nghĩa vụ giao còn lại không vượt lượng được nhận
Hoàn thành công + hoàn đang xử lý không vượt quyền hoàn tương ứng
Bản dùng tính quyền sau mua phải truy về bản đã nhận hoặc điều chỉnh hợp lệ
```

Phép đối chiếu tiền hoàn cần xét đúng phạm vi và nguồn thực thu; không mặc định mọi giảm nghĩa vụ đều là tiền đã có thể hoàn. Với COD chưa thu, hủy hàng có thể chỉ làm giảm số cần thu. Với khoản thu muộn không tiếp tục, nghĩa vụ hoàn gắn khoản thực nhận muộn, không phải gắn một món chưa từng giao như ca trả hàng.

### 10.2. Báo cáo không được biến dữ liệu thiếu thành chắc chắn

Một báo cáo có thể thể hiện `đã có sự kiện đồng ý`, `đã đọc được nội dung`, `đã có kết quả nhận` và `đã đối soát các liên kết` thành các trạng thái riêng. Không gộp chúng thành “đầy đủ bằng chứng” chỉ vì một trường boolean là true. Nếu một bản chính sách không truy xuất được, phải nêu đúng bản và các đơn liên quan để xử lý, không tự suy mọi đơn đều mất hiệu lực hay mọi yêu cầu hoàn đều sai.

## 11. Ma trận tiêu chí nghiệm thu theo kết quả quan sát được

Các ca AC01–AC16 dùng ca Q81/O81 nếu không nêu khác. Các ca ngoại lệ là nhánh độc lập, không cộng tiền hay tồn vào ca chính.

| Mã | Tình huống | Kết quả phải kiểm chứng |
|---|---|---|
| AC01 | Đọc lại O81 sau khi chính sách hiện hành đã đổi | Vẫn mở được nguyên nội dung SALE-3/SHIP-4/RETURN-7/GIFT-2 đã gắn Q81 |
| AC02 | URL chính sách hiện tại giữ nguyên nhưng nội dung mới | O81 không tự chuyển phiên bản; có liên kết nội dung bất biến |
| AC03 | Chỉ còn mã kiểm tra nhưng nội dung gốc không truy xuất được | Báo thiếu nội dung, không hiển thị như đã đọc đủ điều kiện lịch sử |
| AC04 | Khách xác nhận Q81 tiếng Việt | Hồ sơ giữ đúng ngôn ngữ, bản tiền và phạm vi Q81; không thay bản ngôn ngữ khác |
| AC05 | Q81 nhận lúc 09:04 | Gắn CA81/I81/AR81/O81 và đủ A:2/B:1/G:1, tổng 910.000đ |
| AC06 | Khách chỉ xem trang, chưa có hành động chấp thuận theo thiết kế | Không tạo sự kiện đồng ý chỉ từ lượt xem |
| AC07 | Đồng ý Q81 nhưng giữ B thất bại trước nhận đơn | Không ghi O được nhận đủ; nêu đúng lý do và trạng thái phần giữ |
| AC08 | Gửi lại I81 cùng nội dung lúc 09:12, O81 đã được nhận | Trả cùng O81; Q hết hạn không tạo đơn mới hoặc nhân giữ |
| AC09 | Gửi lại I81 nhưng đổi Q82 hoặc lượng | Trả xung đột, không ghi đè nội dung hay cam kết cũ |
| AC10 | Q81 chưa được xử lý, yêu cầu mới tại đúng 09:10 | Không nhận theo Q81 theo quy ước khoảng kết thúc mở của bài |
| AC11 | I81 chưa rõ kết quả sau mất kết nối | Đối chiếu cùng I81; chưa kết luận thất bại và tạo ý định mới tự động |
| AC12 | O81 thu đủ 09:06 rồi tới 09:19 | Không giải phóng nghĩa vụ đã chuyển thực hiện bởi tác vụ chờ thu cũ |
| AC13 | B-1 trả hợp lệ theo nhánh lỗi bên bán đã giao | Dùng RETURN-7/GIFT-2; duyệt 360.000đ, miễn thu hồi G có căn cứ |
| AC14 | Khoản hoàn B còn chờ, cùng hồ sơ hoặc hồ sơ khác xin trùng B | Không cấp thêm 360.000đ; khoản đang xử lý chiếm quyền |
| AC15 | Cùng xác nhận hoàn B thành công đến hai lần | Hoàn lũy kế 360.000đ, ròng 550.000đ; G không sinh tiền hoàn riêng |
| AC16 | B về khu kiểm tra khi xử lý hoàn | Chưa tự tăng khả dụng hứa bán; trạng thái tồn độc lập với tiền |
| AC17 | Q82 cùng tổng 910.000đ nhưng B ròng 340.000đ | Không lấy sự đồng ý Q81 để nhận Q82; nêu thay đổi theo dòng |
| AC18 | Điều chỉnh nơi nhận được đề nghị nhưng còn chờ | Bản gốc vẫn là căn cứ; không xuất nơi mới thành đã được nhận |
| AC19 | Điều chỉnh được chấp thuận hợp lệ | Giữ liên kết bản gốc, phạm vi trước/sau, sự đồng ý và kết quả thực hiện |
| AC20 | Nhân viên phát hành chính sách mới | Không có quyền sửa âm thầm nội dung bất biến đang gắn đơn cũ |
| AC21 | Hai khách cùng xác nhận Q còn giá hợp lệ với B cuối | Chỉ cam kết lượng nguồn cho phép; bên không đủ không bị nhận đơn thiếu ngoài phạm vi đồng ý |
| AC22 | Nhánh tiền muộn 910.000đ sau kết thúc và thiếu B | Ghi thực nhận cùng một nghĩa vụ hoàn toàn bộ; không hồi sinh hàng hoặc cộng ca hoàn B |
| AC23 | Xuất hồ sơ cho khách O81 | Đúng nội dung của đơn và quyền truy cập; không kéo hồ sơ người khác hoặc dữ kiện không cần |
| AC24 | Đối chiếu kết thúc ca chính | 270.000 + 270.000 + 360.000 + 10.000 = 910.000; sau hoàn B còn 550.000; đọc được căn cứ lịch sử |

Không tuyên bố các ca này đã chạy trên hệ thống thật. Đây là đặc tả đầu ra để nhóm xây dữ liệu, chuẩn bị bước thử và thu bằng chứng nghiệm thu.

## 12. Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả có thể quan sát | Cách sửa yêu cầu |
|---|---|---|
| Chỉ lưu `accepted=true` | Không biết khách đồng ý hàng, tiền hay chính sách nào | Gắn sự kiện với bản nội dung và phạm vi cụ thể |
| Chỉ lưu URL hiện tại | Nội dung đơn cũ đổi theo website | Lưu nội dung có phiên bản bất biến và đọc lại được |
| Chỉ lưu mã băm | Không thể đọc nội dung từ mã kiểm tra | Bảo toàn nội dung thật cùng cơ chế kiểm tra toàn vẹn |
| Dùng ảnh thay sổ tiền | Không tính được hoàn từng đơn vị hoặc phần dư | Giữ dữ liệu có cấu trúc và căn cứ hiển thị bổ trợ |
| Dùng bản tiếng khác để chứng minh khách đã đọc | Sai ngữ cảnh cung cấp nội dung | Giữ ngôn ngữ và phiên bản thực tế của kênh |
| Lấy lượt xem làm chấp thuận | Ghi một hành động không xảy ra | Phân biệt cung cấp, xem, chọn và đồng ý |
| Tự gán đồng ý Q1 sang Q2 cùng tổng | Quyền hoàn, hàng hoặc cách nhận đổi không có căn cứ | Xác nhận đúng phiên bản và giải thích thay đổi thực chất |
| Đồng ý là nhận đơn thành công | Hứa hàng chưa giữ hoặc điều kiện chưa đủ | Tách sự kiện khách với kết quả nhận của cửa hàng |
| Mọi hạn dùng chung một đồng hồ | Xóa cam kết đã nhận khi Q nguồn hết hạn | Tách hạn Q, giữ và chờ thu, kiểm tra trạng thái thực tế |
| Yêu cầu lặp tạo sự kiện mua mới | Nhân đơn, mã, giữ và thu | Đối chiếu ý định cùng nội dung trước đường xử lý mới |
| Sửa đè điều khoản đã gắn đơn | Không còn lịch sử tin cậy để giải thích | Phiên bản mới và hồ sơ điều chỉnh có phạm vi, giữ bản gốc |
| Hoàn theo giá hoặc chính sách hiện tại | Hoàn B sai 360.000đ hoặc thu hồi quà ngoài ca đã nhận | Theo bản tiền, chính sách lịch sử và điều chỉnh hợp lệ |
| Lưu mọi dữ kiện thiết bị vô thời hạn | Tăng rủi ro truy cập và dữ liệu không phục vụ mục đích | Tối thiểu hóa, phân quyền và thời hạn lưu được phê duyệt |
| Thông báo “đã hoàn” khi chỉ duyệt | Khách nghĩ tiền đã về, hạn mức có thể bị cấp lại | Tách quyền, lệnh đang xử lý và kết quả thành công |

## 13. Bài thực hành

Mỗi bài độc lập với Q81 và các bài khác. Tự ghi giả định, tập dữ kiện cần giữ và kết quả tiền trước khi mở phần tự đối chiếu. Không cần thiết kế cơ sở dữ liệu vật lý để trả lời đúng bài.

### Bài 1. Đường dẫn cũ, nội dung mới và một lần trả hàng

Ngày 02/06, Q11 tiếng Việt có hai món U và V, cùng nhà bán: U trước giảm 500.000đ, V trước giảm 300.000đ; mã giảm 80.000đ theo tỷ trọng hai món; phí giao khách trả 20.000đ. Khách xác nhận Q11, cửa hàng nhận O11, thu và giao đủ. Chính sách R3 áp dụng ca lỗi bên bán: trả từng món được chấp nhận thì bảo lưu giá ròng món giữ, không hoàn phí đã thực hiện, không có quà.

Ngày 04/06, trang cùng URL được thay bằng R4; nội dung mới không dùng cho O11. Ngày 05/06, V được chấp nhận trả hợp lệ. Hệ thống cũ chỉ giữ URL và `agreed=true`; hệ thống được thiết kế lại phải đọc được R3.

Yêu cầu:

1. Tính tiền ròng U, V, tổng thu và tiền hoàn V.
2. Nêu bộ nội dung/liên kết tối thiểu cần giữ để giải thích lần chấp thuận và lần trả.
3. Nêu cách hiển thị khi R3 không còn truy xuất được trong hệ thống cũ; có được tự coi R4 là bản khách đã đồng ý không?
4. Mô tả kết quả khi cùng hồ sơ trả V được gửi lại lúc khoản hoàn còn chờ, rồi thông báo thành công tới hai lần.

<details>
<summary>Tự đối chiếu bài 1</summary>

1. Giảm U = 50.000đ, V = 30.000đ. U ròng 450.000đ, V ròng 270.000đ; hàng ròng 720.000đ, tổng thu 740.000đ. Hoàn V 270.000đ; sau thành công ròng 470.000đ = U 450.000đ + phí 20.000đ.
2. Q11 với tập mua và bản tiền; nội dung R3 tiếng Việt có thể đọc lại; các chính sách tiền/phí liên quan; sự kiện khách gắn Q11; ý định, kết quả nhận và O11; nguồn thực thu; hồ sơ nhận trả V và nghĩa vụ hoàn. Giữ đủ cách hiểu nội dung đã cung cấp, không chỉ danh sách mã.
3. Phải đánh dấu thiếu căn cứ R3 và chuyển quy trình đối chiếu/khắc phục có thẩm quyền. Không được thay R4 rồi khẳng định khách O11 đã đồng ý R4. Việc thiếu hồ sơ không tự quyết định toàn bộ kết quả tranh chấp; cần xử lý theo căn cứ thực tế và yêu cầu áp dụng.
4. Khoản đang chờ chiếm quyền V 270.000đ. Gửi lại trả cùng hồ sơ/trạng thái, không tạo khoản mới; hai xác nhận cùng giao dịch chỉ ghi thành công 270.000đ một lần. Ròng vẫn 470.000đ.

</details>

### Bài 2. Cùng tổng nhưng phân bổ và nơi nhận khác

Q20 lập 10:00, hiệu lực đến trước 10:10, gồm P × 2 và T × 1. Bản tiền Q20: P-1/P-2 là 180.000đ mỗi chiếc, T là 240.000đ, phí khách trả 10.000đ; tổng 610.000đ. Khách đồng ý Q20 lúc 10:04 nhưng cửa hàng chưa nhận đơn, chưa giữ hàng, chưa thu.

Lúc 10:05, tab khác đổi từ giao đến nhà sang nhận tại điểm. Q21 thay thế Q20 theo chính sách đã công bố; bản mới: P-1/P-2 190.000đ mỗi chiếc, T 230.000đ, phí 0đ; tổng vẫn 610.000đ. Không có quà. Q21 hiệu lực đến trước 10:15. Tab cũ gửi đề nghị mới I20 theo Q20 lúc 10:06. Khách sau đó xem thay đổi, đồng ý Q21 và gửi I21; I21 được nhận O21 lúc 10:08, thu và giao đủ. Chính sách ca trả T bảo lưu tiền các món giữ và không có khoản điều chỉnh khác.

Yêu cầu:

1. I20 có thể được nhận theo Q21 chỉ vì tổng giống nhau không? Cần lưu kết quả gì cho I20?
2. Nêu dữ kiện phải có để chứng minh O21 theo đúng lựa chọn đã được đồng ý.
3. Tính tiền hoàn T của O21 và tiền ròng sau hoàn; so với quyền hoàn nếu một đơn khác đã được nhận theo Q20 trước khi bị thay thế.
4. Nếu I21 được gửi lại sau 10:15, nêu kết quả khi O21 đã được nhận và nội dung giống hệt. Nếu cùng I21 đổi lượng P thì sao?

<details>
<summary>Tự đối chiếu bài 2</summary>

1. Không. Theo dữ kiện, Q20 bị thay thế và I20 là đề nghị chưa được nhận. Cần trả không còn được dùng theo Q20, giải thích nơi nhận/phí/phân bổ thay đổi và yêu cầu xem Q21. Không gán sự đồng ý Q20 thành Q21. Hồ sơ I20 phải phân biệt với O21, không xuất thành một đơn đã nhận.
2. Tập P:2/T:1, nơi nhận tại điểm, bản tiền 190.000/190.000/230.000đ và phí 0, Q21 cùng bộ nội dung chính sách/ngôn ngữ, sự kiện đồng ý Q21, I21, kết quả nhận lúc 10:08 và O21. Cần liên kết thay thế Q20–Q21 để giải thích, không xóa bản Q20.
3. O21 hoàn T 230.000đ, ròng 380.000đ = hai P 190.000đ. Một đơn độc lập đã được nhận hợp lệ theo Q20 sẽ dùng T 240.000đ, ròng 370.000đ = hai P 180.000đ + phí 10.000đ. Không trộn hai ca hoặc dùng Q21 để giảm quyền của đơn đã nhận Q20.
4. Gửi lại cùng I21 và nội dung trả O21/trạng thái hiện tại, không tạo đơn hoặc cam kết mới dù Q21 hết hạn. Cùng I21 đổi P là xung đột nội dung; không tự sửa O21 hoặc trả kết quả như đã chấp thuận lượng mới.

</details>

### Bài 3. Món cuối, hai hạn và một khoản thu muộn

Q30 có X × 2 và Y × 1: X trước mã 250.000đ mỗi chiếc, Y trước mã 500.000đ. Mã giảm 100.000đ trên cả X/Y theo tỷ trọng; phí khách trả 30.000đ. Không có quà. Q30 hiệu lực `[14:00, 14:08)`. Lúc 14:06, khách đồng ý và I30 được nhận O30 sau khi giữ đủ X:2/Y:1; Y là món cuối. Cửa hàng cho chờ thu 12 phút từ mốc nhận đơn. Hết chờ khi chưa thu và đã đối chiếu không còn kết quả chưa rõ thì kết thúc, giải phóng. Không tiếp tục đơn nếu sau đó thiếu Y.

Nhánh A: thu đủ lúc 14:10 rồi giao đủ; sau đó Y nhận trả hợp lệ, bảo lưu giá X, không hoàn phí đã thực hiện.

Nhánh B độc lập thay nhánh A: chưa thu, hết chờ và kết thúc hợp lệ; Y được nhận cho người khác. Khoản thực thu đủ đến lúc 14:20 với hai thông báo cùng giao dịch.

Yêu cầu:

1. Tính tiền theo đơn vị, tổng cần thu và hạn chờ thu O30.
2. Nêu kết quả khi I30 cùng nội dung gửi lại 14:09 và tác vụ chờ thu cũ chạy sau khi nhánh A đã thu đủ.
3. Tính quyền hoàn Y và tiền ròng nhánh A; nêu căn cứ chính sách/tiền cần đọc lại.
4. Mô tả hồ sơ nội dung, cam kết, thực thu và hoàn của nhánh B; có xóa bản nhận O30 hay cộng thêm khoản hoàn Y của nhánh A không?
5. Viết ba tiêu chí Given–When–Then tập trung vào bản đồng ý, gửi lại và giới hạn tiền hoàn.

<details>
<summary>Tự đối chiếu bài 3</summary>

1. X tổng 500.000đ và Y 500.000đ nên mỗi nhóm nhận giảm 50.000đ. X-1/X-2 225.000đ mỗi chiếc; Y 450.000đ; hàng ròng 900.000đ, tổng thu 930.000đ. Chờ thu từ 14:06 thêm 12 phút, kết thúc 14:18; không phải hạn Q30 14:08.
2. I30 đã được nhận trước biên, gửi lại 14:09 cùng nội dung trả O30, không áp đường đề nghị mới theo Q hết hạn. Nhánh A thu 14:10 trong hạn và chuyển thực hiện; tác vụ chờ thu 14:18 không giải phóng Y đang phục vụ O30.
3. Hoàn Y 450.000đ một lần; ròng 480.000đ = hai X tổng 450.000đ + phí 30.000đ. Đọc lại bản tiền Q30/O30, chính sách trả/phí đã cung cấp và bất kỳ điều chỉnh hợp lệ; không dùng giá mới hoặc chỉ lấy hiệu hai báo giá hiện tại.
4. Giữ nguyên bản Q30, sự kiện đồng ý, kết quả nhận O30 và sự kiện kết thúc 14:18. Ghi một khoản thực thu muộn 930.000đ cùng một nghĩa vụ hoàn 930.000đ theo nhánh không tiếp tục; trạng thái chưa hoàn/đang hoàn/thành công phải rõ. Không hồi sinh giữ hoặc lấy Y của người khác, không xóa lịch sử đã nhận, không cộng thêm 450.000đ ca trả Y vì nhánh B chưa giao hàng. Hai thông báo cùng thu không tạo hai khoản thực nhận.
5. Ví dụ: (a) Given Q30 được đồng ý và nhận 14:06, When Q hết 14:08, Then bản O30 vẫn truy đúng nội dung đã nhận và có hạn chờ riêng 14:18; (b) Given I30 đã có O30, When cùng nội dung được gửi lại 14:09, Then trả O30 và chỉ một giữ X:2/Y:1; (c) Given nhánh B có một thực thu muộn 930.000đ, When tạo hoàn và nhận kết quả lặp, Then một nghĩa vụ tối đa 930.000đ, không cộng ca trả Y và không nhân số hoàn theo số thông báo.

</details>

### Bài 4. Thiết kế hồ sơ điều chỉnh có chênh lệch tiền và quyền hoàn

Q40 tiếng Việt có S × 2 giá 240.000đ mỗi chiếc và D × 1 giá 320.000đ. Mã giảm 80.000đ phân bổ theo tỷ trọng giá trước mã trên cả ba đơn vị; phí giao khách trả 20.000đ, không có quà hay phụ phí khác. Cửa hàng nhận O40 đúng Q40, giữ đủ hàng và đã thu đủ. Chính sách R5 đã cung cấp quy định trong ca D lỗi bên bán được chấp nhận trả thì giữ nguyên giá ròng S, hoàn đúng tiền D đã trả, không hoàn phí giao đã thực hiện.

Trước giao, khách đề nghị AM40 đổi từ vùng Z1 sang Z2. Phương án mới cần thêm 30.000đ phí và đổi khoảng giao dự kiến từ hai thành bốn ngày tính theo cùng mốc phục vụ; AM40 còn chờ, chưa được chấp thuận. Cửa hàng chỉ nhận điều chỉnh nếu khách đồng ý đúng phương án mới và thu đủ phần thêm; nếu khách từ chối thì tiếp tục đúng phương án gốc còn thực hiện được. Nội dung này đã được công bố trong quy trình điều chỉnh. R6 vừa được phát hành cho giao dịch mới, không thay R5 của O40.

Xét ba kết quả của AM40: còn chờ; bị khách từ chối; hoặc được khách đồng ý, cửa hàng nhận điều chỉnh và thu thêm đủ trước khi giao. Ba kết quả là các nhánh độc lập. Trong nhánh điều chỉnh đã nhận, giao đủ tới Z2 rồi D được nhận trả hợp lệ theo R5; toàn bộ phí giao 50.000đ đã thực hiện không hoàn theo giả định của bài.

Yêu cầu đầu ra:

1. Tính giá ròng từng đơn vị, tổng đã thu ban đầu, tổng thu sau điều chỉnh được nhận và quyền hoàn D ở nhánh này.
2. Lập ma trận ba kết quả AM40, chỉ rõ bản nơi nhận/lịch/phí có hiệu lực và có được thu thêm hay chưa.
3. Thiết kế danh mục hồ sơ nối nội dung gốc, nội dung đề nghị, hai bên chấp thuận, kết quả nhận điều chỉnh và khoản thu/hoàn; xác định dữ kiện nào không được viết đè.
4. Viết bốn tiêu chí Given–When–Then: AM40 còn chờ; cùng AM40 gửi lại sau khi được nhận; mở O40 sau khi có R6; cùng khoản hoàn D nhận hai thông báo thành công. Nêu số tiền ròng sau hoàn để tự đối chiếu.

<details>
<summary>Tự đối chiếu bài 4</summary>

1. Hàng trước mã 800.000đ; hai S nhận giảm 48.000đ, D nhận 32.000đ. Mỗi S ròng 216.000đ, D ròng 288.000đ; hàng ròng 720.000đ. Thu ban đầu 740.000đ; nhánh điều chỉnh đã nhận thu thêm 30.000đ, tổng 770.000đ. D có quyền hoàn 288.000đ, không tính lại theo R6 hoặc chia đều mã cho ba đơn vị.
2. Ma trận cần tách rõ như sau, vì một đề nghị chưa thành công không thể biến thành cam kết mới:

| Kết quả AM40 | Căn cứ thực hiện | Hậu quả tiền |
|---|---|---|
| Còn chờ | O40 gốc: Z1, dự kiến hai ngày, phí 20.000đ; ghi rõ đề nghị Z2 chưa có hiệu lực | Đã thu 740.000đ; chưa ghi phải thu/đã thu thêm như điều chỉnh đã nhận |
| Khách từ chối | O40 gốc tiếp tục theo dữ kiện có thể thực hiện; lưu kết quả từ chối | Không thu thêm 30.000đ; giữ lịch sử đề nghị và từ chối |
| Khách đồng ý, cửa hàng nhận và thu đủ phần thêm | O40 gốc cộng AM40 có hiệu lực: Z2, dự kiến bốn ngày, tổng phí 50.000đ | Một khoản thêm 30.000đ, tổng thu 770.000đ; lần gửi lại không thu lại |

3. Cần Q40, bộ chính sách R5/nội dung tiền–giao tiếng Việt và bản tiền gốc; sự kiện khách đồng ý Q40, ý định đặt, kết quả nhận O40, các giữ và thực thu ban đầu. AM40 nối O40, phạm vi trước/sau Z1→Z2, hai→bốn ngày, phí 20.000→50.000đ, nội dung đã trình bày, vai trò/hành động đồng ý, kết quả nhận, mốc hiệu lực và khoản thực thu thêm. Hồ sơ trả D nối đúng đơn vị, R5, giá 288.000đ, quyết định trả, quyền và lệnh hoàn. Không ghi đè nội dung gốc, sự đồng ý gốc, bản phí gốc hay lịch sử đề nghị/từ chối; hiển thị trạng thái hiện tại phải cho truy lại được lịch sử.
4. Bốn tiêu chí mẫu:
   - Given AM40 chưa được chấp thuận, When hỗ trợ xuất cam kết hiện hành, Then hiện Z1/hai ngày/phí 20.000đ và tách AM40 ở trạng thái chờ, không khẳng định khách đã nhận Z2.
   - Given AM40 đã nhận và thu thêm 30.000đ thành công, When gửi lại đúng AM40 và nội dung, Then trả cùng kết quả điều chỉnh, không tạo chấp thuận mới hoặc thu thêm lần nữa.
   - Given O40 theo R5 và AM40 chỉ đổi giao/phí, When R6 được phát hành, Then hồ sơ vẫn đọc được R5 và bản gốc cộng AM40, không coi thay đổi giao là đồng ý toàn bộ R6.
   - Given một khoản hoàn D 288.000đ thuộc nhánh đã giao Z2, When hai thông báo thành công cùng giao dịch đến, Then tổng hoàn thành công là 288.000đ; ròng 482.000đ = hai S 432.000đ + phí đã thực hiện 50.000đ. Không cộng nhánh AM40 bị từ chối vào cùng sổ tiền.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao mã phiên bản và mã băm vẫn chưa đủ nếu không truy xuất được nội dung chính sách thực tế?
2. “Đã cung cấp liên kết”, “khách đã mở liên kết” và “khách chấp thuận” khác nhau thế nào khi mô tả bằng chứng?
3. Một hành động đổi kho có nhất thiết cần khách đồng ý lại không? Cần kiểm tra điều gì trước khi kết luận?
4. Vì sao không thể dùng báo giá mới cùng tổng tiền để chứng minh quyền hoàn từng dòng của đơn cũ?
5. Hồ sơ chấp thuận có cần sao chép mọi dấu vết thiết bị và thông tin thanh toán để trở nên đáng tin hơn không?
6. Nếu màn hình mất phản hồi sau xác nhận, vì sao phải tách kết quả chưa rõ khỏi kết quả đã từ chối?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Mã phiên bản giúp định danh, mã băm hỗ trợ kiểm tra toàn vẹn; cả hai không tái dựng được câu chữ từ nội dung đã mất. Cần giữ văn bản có thể đọc và dữ kiện giao dịch, nếu không phải báo thiếu căn cứ thay vì khẳng định đã chứng minh đủ.
2. Cung cấp liên kết chỉ cho biết nội dung có thể được tiếp cận theo cách đã thiết kế; mở liên kết là một hành vi xem; chấp thuận là hành động có phạm vi và đối tượng riêng. Chỉ ghi từng sự kiện có căn cứ, không suy hành động mạnh hơn từ hành động yếu hơn.
3. Không nhất thiết. Phải kiểm tra hàng, bên chịu nghĩa vụ, cấu hình, phí, khoảng giao, quyền sau mua và điều kiện đã cung cấp có bị thay đổi hay không. Nếu vẫn đáp ứng nguyên cam kết và không đổi quyền khách, đổi kho có thể là diễn biến thực hiện nội bộ; nếu ảnh hưởng cam kết thì xử lý đúng phạm vi cần đồng ý lại.
4. Tổng bằng nhau có thể che việc chuyển giảm giữa các dòng, thay phí hoặc đổi quyền quà; khách trả một món sẽ chịu kết quả khác. Cần bản tiền theo đơn vị của giao dịch đã nhận cùng điều chỉnh hợp lệ, không chỉ một con số tổng mới.
5. Không. Độ tin cậy đến từ đúng nội dung, liên kết, sự kiện, quyền truy cập và khả năng đối chiếu, không phải lượng dữ liệu thu gom. Chỉ giữ dữ liệu cần cho mục đích có căn cứ và thời hạn được phê duyệt; không sao chép dữ liệu thanh toán nhạy cảm không cần thiết.
6. Chưa rõ có thể là đơn đã nhận nhưng phản hồi bị mất; từ chối là kết quả đã xác định theo điều kiện cụ thể. Nếu xử lý hai trạng thái như nhau và tự tạo ý định mới, có thể nhân đơn, giữ, lượt mã hoặc thu; phải đối chiếu cùng ý định trước khi quyết định bước tiếp theo.

</details>

## 15. Checklist nghiệm thu

- [ ] Mở được nội dung chính sách bất biến của một đơn cũ sau khi sửa trang hiện hành, đúng phiên bản và ngôn ngữ đã cung cấp.
- [ ] Từ một đơn truy được Q, sự kiện khách, ý định đặt và kết quả nhận; không lấy lượt xem hoặc một ô boolean làm bằng chứng thay thế.
- [ ] Bản tiền có tập mua, lượng và phân bổ đến đơn vị; tổng hàng ròng cộng phí khớp nghĩa vụ đã nhận và nguồn thực thu.
- [ ] Quyền quà, điều kiện trả/hoàn và phạm vi miễn thu hồi gắn đúng dòng/nhóm; tính được B của O81 là 360.000đ mà không dùng giá hiện hành.
- [ ] Các thay đổi nhà bán, cấu hình, phân bổ, giao, quà hoặc điều kiện sau mua được phân loại lại dù tổng tiền không đổi; trường hợp cần đồng ý lại không tự gán từ bản cũ.
- [ ] Cùng ý định/cùng nội dung trả cùng kết quả; cùng ý định/khác nội dung báo xung đột; trạng thái chưa rõ có đường đối chiếu riêng.
- [ ] Ca hai khách mua B cuối chỉ nhận cam kết trong nguồn cho phép; không tự nhận thiếu A/B/G ngoài phạm vi khách đã chấp thuận.
- [ ] Hạn Q, hạn giữ và hạn chờ thu được kiểm tra riêng; lần gửi lại sau hạn Q không nhân đơn, tác vụ cũ không giải phóng phần đã chuyển thực hiện.
- [ ] Điều chỉnh còn chờ không thay căn cứ gốc; điều chỉnh đã nhận có nội dung trước/sau, sự đồng ý, mốc hiệu lực và liên kết thu/hoàn riêng.
- [ ] Hoàn thành công cộng hoàn đang xử lý không vượt quyền tương ứng; thông báo lặp không nhân tiền; ca trả hàng và ca thu muộn không bị cộng dồn.
- [ ] Đường dẫn hoặc nội dung lịch sử bị mất được báo đúng phạm vi và chuyển đối chiếu; không tự thay chính sách mới hay giả tạo thời điểm chấp thuận.
- [ ] Xuất hồ sơ đúng người/đúng đơn, hạn chế dữ liệu không cần thiết; vai trò phát hành phiên bản mới không được sửa thầm bản đã gắn đơn cũ, thời hạn lưu có phê duyệt.

## 16. Ghi nhớ

Lưu nội dung chấp nhận là giữ được **nghĩa của giao dịch theo thời gian**. Chỉ khi nội dung, sự đồng ý, kết quả nhận và các điều chỉnh nối được với hàng cùng tiền thực tế, hồ sơ mới giúp người mua và vận hành giải thích cùng một đơn thay vì mỗi bên đọc một phiên bản khác nhau.

## 17. Tài liệu tham khảo

1. [Shopify Help Center — Adding store policies](https://help.shopify.com/en/manual/checkout-settings/refund-privacy-tos): Tra cứu các loại chính sách, quản lý nội dung/ngôn ngữ và chức năng xuất phiên bản cũ của Shopify. Chức năng sản phẩm không tự chứng minh một khách đã đồng ý đúng phiên bản hoặc thay thế yêu cầu lưu hồ sơ của từng thị trường.
2. [Adobe Commerce — Terms and conditions for checkout](https://experienceleague.adobe.com/en/docs/commerce-admin/stores-sales/point-of-purchase/checkout/terms-and-conditions): Tra cứu nội dung điều khoản, phạm vi Store View và lựa chọn chấp thuận thủ công ở checkout. Dùng để đối chiếu điểm trình bày/chấp thuận, không suy rằng cấu hình giao diện đã bảo đảm hồ sơ lịch sử bất biến.
3. [W3C WAI — Understanding SC 3.3.4: Error Prevention (Legal, Financial, Data)](https://www.w3.org/WAI/WCAG22/Understanding/error-prevention-legal-financial-data.html): Tra cứu giải thích tiêu chí hỗ trợ người dùng kiểm tra, xác nhận, sửa hoặc đảo ngược thao tác quan trọng, gồm ví dụ xác nhận đơn. Đây là tài liệu giải thích khả năng tiếp cận, không phải kết luận về hiệu lực pháp lý của một hợp đồng cụ thể.
