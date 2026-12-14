# Dữ liệu, trạng thái và môi trường kích hoạt hành vi sai

## 1. Mục tiêu: hiểu vì sao lỗi chỉ xuất hiện trong một số điều kiện

Có những lỗi khiến tester bối rối: cùng một chức năng, người A chạy thì **Pass**, người B chạy thì **Fail**; sáng hôm qua xảy ra, hôm nay không tái hiện được; API trả đúng dữ liệu trên máy lập trình viên nhưng sai trên staging. Điều này không nhất thiết có nghĩa lỗi “tự biến mất”. Hành vi phần mềm còn phụ thuộc vào **dữ liệu đầu vào**, **trạng thái đã tích lũy** và **môi trường thực thi** tại thời điểm thao tác.

Trong chương **Sai sót và khiếm khuyết** của module **VALIDATION_TESTING_FUNDAMENTALS**, ta tiếp tục nền tảng từ *error, defect, failure* đến thiết kế test case, chuẩn bị dữ liệu/môi trường, thực thi thủ công hoặc tự động, ghi nhận lỗi và đánh giá kiểm thử theo rủi ro. Bài này tập trung vào câu hỏi thực hành: **Điều kiện nào kích hoạt một khiếm khuyết để tạo ra hành vi sai có thể quan sát được?**

Sau bài học, bạn có thể:

1. Giải thích tại sao một **defect** có thể tồn tại từ lâu nhưng chỉ tạo **failure** trong điều kiện cụ thể.
2. Phân tích riêng ba nhóm điều kiện: **dữ liệu**, **trạng thái/lịch sử thao tác**, **môi trường/cấu hình**.
3. Dùng phân vùng tương đương, giá trị biên, bảng trạng thái, bảng quyết định và kiểm thử kết hợp để tìm điều kiện kích hoạt.
4. Thiết kế test case có **precondition**, dữ liệu, chuỗi hành động, môi trường và **expected result** đủ rõ để lặp lại.
5. Tái hiện lỗi, thu hẹp điều kiện tối thiểu, thu thập bằng chứng và phân biệt lỗi sản phẩm với lỗi thiết lập kiểm thử.
6. Ưu tiên thử các tổ hợp có rủi ro cao mà không phải duyệt mọi giá trị hay mọi môi trường.

> **Tình huống xuyên suốt (giả định cho học tập):** Một ứng dụng đặt hàng cho phép áp mã **SAVE10** giảm 10% tiền hàng đủ điều kiện, tối đa 100.000 VND, nếu tiền hàng **từ 500.000 VND trở lên**. Phí vận chuyển không được cộng vào ngưỡng; đơn hàng không được áp cùng mã hai lần. Các quy tắc này là **đặc tả minh họa**, không phải chính sách mặc định của hệ thống thương mại điện tử nào.

## 2. Từ khiếm khuyết tiềm ẩn đến hành vi sai quan sát được

### 2.1. Error, defect và failure có liên hệ nhưng không đồng nhất

| Khái niệm | Bản chất | Ví dụ |
| --- | --- | --- |
| **Error (sai sót con người)** | Một quyết định, thao tác hoặc suy luận sai khi phân tích, thiết kế, lập trình hay vận hành | Lập trình viên hiểu nhầm “tổng tiền hàng” thành “tổng tiền hàng cộng phí vận chuyển” |
| **Defect (khiếm khuyết, bug)** | Sai sót đã nằm trong hiện vật, như yêu cầu, thiết kế, mã nguồn hoặc cấu hình | Điều kiện trong code dùng `subtotal + shipping >= 500000` để xét ngưỡng |
| **Failure (hành vi sai khi thực thi)** | Kết quả thực tế lệch khỏi hành vi đúng đã xác định | Giỏ có hàng 490.000 VND và phí vận chuyển 20.000 VND vẫn được giảm 49.000 VND |

Một defect **không nhất thiết biểu hiện ở mọi lần chạy**. Với giỏ có hàng 600.000 VND, cả logic đúng và logic sai ở trên đều coi đủ điều kiện. Chỉ khi tiền hàng dưới 500.000 VND nhưng tổng hàng cộng vận chuyển đạt ngưỡng, sai sót mới trở nên quan sát được.

Có thể hình dung chuỗi phát sinh hành vi sai:

~~~mermaid
flowchart TD
    A["Sai sót trong phân tích/thiết kế/lập trình"] --> B["Defect tồn tại trong sản phẩm"]
    B --> C{"Điều kiện thực thi có kích hoạt defect?"}
    C -- "Không" --> D["Lần chạy có thể vẫn đúng"]
    C -- "Có" --> E["Tạo trạng thái trung gian sai"]
    E --> F{"Sai lệch có lan tới kết quả quan sát?"}
    F -- "Không / bị che khuất" --> G["Chưa thấy failure ở bề mặt quan sát"]
    F -- "Có" --> H["Failure: kết quả lệch yêu cầu"]
~~~

Sơ đồ nhấn mạnh ba ý:

- **Kích hoạt (*activation*)**: luồng chạy phải đi qua phần có defect trong điều kiện phù hợp.
- **Lan truyền (*propagation*)**: sự sai lệch nội bộ cần ảnh hưởng đến đầu ra, dữ liệu lưu, trạng thái hoặc hành vi mà người kiểm thử có thể quan sát.
- **Quan sát (*observation*)**: test phải có **oracle** và điểm kiểm tra đủ phù hợp; nếu chỉ quan sát thông báo “Thành công” mà không kiểm tra số tiền, một failure về tiền vẫn có thể bị bỏ sót.

Trong thực tế còn có sự cố do cấu hình hoặc hạ tầng; chưa thể quy mọi failure về một dòng code. Quan hệ nhân quả cần được điều tra, không chỉ dựa trên việc hai sự kiện xảy ra gần nhau.

### 2.2. Cùng đầu vào chưa chắc cùng kết quả

Một mô hình tư duy hữu ích:

\[
\text{ObservedResult}=F(\text{Input},\text{InitialState},\text{ActionSequence},\text{Environment},\text{Timing})
\]

Trong đó:

- **Input:** giá trị được nhập, request, tệp, bản ghi dữ liệu.
- **InitialState:** trạng thái hệ thống trước khi bắt đầu, kể cả dữ liệu lưu và cache.
- **ActionSequence:** thứ tự thao tác, số lần gửi yêu cầu, điều hướng hoặc đăng nhập.
- **Environment:** phiên bản ứng dụng, cấu hình, hệ điều hành, trình duyệt, mạng, dịch vụ phụ thuộc.
- **Timing:** thời điểm, khoảng cách giữa thao tác, tác vụ nền, lịch xử lý và tương tranh.

Đây là **mô hình phân tích**, không phải cam kết rằng kết quả luôn hoàn toàn tất định. Các luồng chạy đồng thời, độ trễ và dịch vụ bên ngoài có thể tạo kết quả khác nhau ngay cả khi các thông số nhìn thấy giống nhau; khi ấy cần bổ sung thông tin quan sát và kiểm soát biến.

## 3. Nhóm điều kiện thứ nhất: dữ liệu kích hoạt hành vi sai

Dữ liệu là phần dễ thấy nhất của test case nhưng cũng thường bị mô tả thiếu. Một dữ liệu “gần giống” có thể chạy qua nhánh khác và khiến lỗi không xuất hiện.

### 3.1. Những đặc tính của dữ liệu cần xem xét

| Đặc tính | Câu hỏi kiểm thử | Ví dụ |
| --- | --- | --- |
| **Miền hợp lệ** | Giá trị nằm trong hay ngoài miền được cho phép? | Số lượng hàng 1, 0, -1 hoặc vượt giới hạn |
| **Giá trị biên** | Quy tắc đổi hành vi tại điểm nào? | 499.999, 500.000, 500.001 VND |
| **Kiểu và định dạng** | Đầu vào có đúng kiểu, dấu phân cách và cấu trúc? | Số nguyên 500000, chuỗi `"500000"`, `null`, JSON thiếu trường |
| **Độ dài và kích thước** | Dữ liệu rất ngắn/dài có tạo vấn đề? | Tên người nhận rỗng, 256 ký tự, ký tự đặc biệt |
| **Giá trị đặc biệt** | Có phân biệt rỗng, không tồn tại, 0, khoảng trắng? | `""`, `null`, field bị bỏ qua, `0` |
| **Tổ hợp trường** | Các trường hợp lệ riêng lẻ nhưng kết hợp sai? | Tiền hàng 490.000 + ship 20.000 không đủ ngưỡng |
| **Quan hệ dữ liệu** | Khóa, định danh, liên kết giữa bản ghi có đúng? | Mã giảm giá tồn tại nhưng không thuộc chương trình hiện hành |
| **Dữ liệu thời gian** | Mốc hiệu lực, múi giờ và thời điểm xử lý ra sao? | Mã hết hiệu lực lúc 00:00 theo giờ Việt Nam |
| **Dữ liệu lịch sử** | Bản ghi đã chỉnh sửa, nhập khẩu hoặc tạo từ phiên bản cũ? | Đơn hàng cũ thiếu trường mà bản mới luôn có |
| **Mã hóa/ngôn ngữ** | Hệ thống xử lý Unicode, dấu tiếng Việt và locale? | Tên “Đặng”, ký tự ghép, dấu phân cách thập phân |

Không phải mọi đầu vào “lạ” đều bắt buộc được chấp nhận. Điều cần xác minh là **hệ thống xử lý đúng theo hợp đồng**: chấp nhận, chuyển đổi có kiểm soát, hoặc từ chối với kết quả phù hợp và không gây hỏng dữ liệu.

### 3.2. Phân vùng tương đương và giá trị biên

Với ngưỡng tiền hàng 500.000 VND:

- **Vùng A — Không đủ điều kiện:** tiền hàng dưới 500.000 VND.
- **Vùng B — Đủ điều kiện:** tiền hàng từ 500.000 VND trở lên.
- **Biên quan trọng:** ngay dưới, đúng tại và ngay trên ngưỡng.

| Test ID | Tiền hàng (VND) | Phí vận chuyển (VND) | Dự kiến khi SAVE10 hợp lệ | Rủi ro muốn phát hiện |
| --- | ---: | ---: | ---: | --- |
| D-01 | 499.999 | 0 | Không giảm | Sai điều kiện `>=` / `>` |
| D-02 | 500.000 | 0 | Giảm 50.000 | Sai tại đúng ngưỡng |
| D-03 | 500.001 | 0 | Giảm 50.000 nếu làm tròn xuống VND | Sai cách tính và làm tròn |
| D-04 | 490.000 | 20.000 | Không giảm | Lấy nhầm phí ship vào ngưỡng |
| D-05 | 1.000.000 | 0 | Giảm 100.000 | Sai tại đúng mức trần |
| D-06 | 1.200.000 | 0 | Giảm 100.000 | Không giới hạn mức trần |

Ví dụ D-04 đặc biệt hữu ích: nó phân biệt được **logic đúng** với defect dùng sai tổng tiền. Với dữ liệu tiền hàng 600.000 VND, defect ấy có thể không lộ ra. Đây là lý do cần chọn dữ liệu theo **điều kiện kích hoạt**, thay vì chỉ tạo “một đơn hàng hợp lệ”.

### 3.3. Một lỗi tính ngưỡng minh họa bằng mã

Mã sau **cố ý chứa defect** nhằm minh họa. Phần mềm thực tế cần có đặc tả và chữ ký hàm riêng:

~~~python
def eligible_for_save10(subtotal_vnd: int, shipping_vnd: int) -> bool:
    # SAI: tính phí vận chuyển vào ngưỡng tiền hàng.
    return subtotal_vnd + shipping_vnd >= 500_000
~~~

Kiểm thử có khả năng phát hiện defect:

~~~python
def test_shipping_does_not_make_cart_eligible():
    actual = eligible_for_save10(
        subtotal_vnd=490_000,
        shipping_vnd=20_000,
    )
    assert actual is False  # Theo đặc tả: chỉ tính tiền hàng.
~~~

Với hàm lỗi ở trên, kết quả thực tế là `True`, nên assertion thất bại. Nếu thay đầu vào bằng `subtotal_vnd=600_000`, `shipping_vnd=20_000`, test có thể Pass dù defect vẫn tồn tại. Test chỉ có giá trị phát hiện nếu **dữ liệu buộc hệ thống đi qua hành vi sai**.

### 3.4. Cẩn thận với dữ liệu được làm sạch hoặc chuyển đổi

Nhiều hệ thống có lớp xử lý đầu vào: bỏ khoảng trắng, chuẩn hóa mã, đổi múi giờ, parse số. Test API gửi `"500000"` dạng chuỗi có thể được lớp chuyển đổi hợp lệ thành số, hoặc bị từ chối vì sai kiểu; kết quả đúng tùy **hợp đồng API**. Tester cần xác nhận:

1. Hợp đồng nói gì về kiểu, khoảng giá trị và dữ liệu thiếu?
2. Dữ liệu sau chuẩn hóa có còn tương đương đầu vào dự kiến?
3. Có kiểm tra kết quả **sau** parse/validation hay chỉ kiểm tra thông báo UI?
4. Dữ liệu không hợp lệ có bị từ chối trước khi thay đổi trạng thái không?

Một ca không kiểm soát bước chuẩn hóa dễ dẫn tới kết luận sai về điều kiện kích hoạt.

## 4. Nhóm điều kiện thứ hai: trạng thái và lịch sử thao tác

Dữ liệu đầu vào hiện tại không cho biết toàn bộ câu chuyện. Một yêu cầu giống hệt có thể được xử lý khác nhau vì trước đó đã có hành động làm thay đổi hệ thống.

### 4.1. Trạng thái nằm ở nhiều lớp

| Lớp trạng thái | Ví dụ | Rủi ro |
| --- | --- | --- |
| **Giao diện / client** | Mã đang nhập, nút disabled, giỏ trong local state | UI hiển thị dữ liệu cũ sau khi người dùng chỉnh giỏ |
| **Phiên và quyền** | Đã đăng nhập, quyền người dùng, token hết hạn | Đăng xuất nhưng tác vụ nền vẫn sử dụng phiên cũ |
| **Máy chủ** | Đơn ở trạng thái Draft, Confirmed, Paid, Cancelled | Áp lại mã khi đơn đã chốt hoặc đã thanh toán |
| **Cơ sở dữ liệu** | Số lần áp mã, tồn kho, version bản ghi | Request lặp tạo hai bản ghi hoặc cập nhật mất dữ liệu |
| **Cache / queue** | Cache số tiền, message chờ xử lý | Đọc tổng tiền cũ hoặc xử lý cùng sự kiện nhiều lần |
| **Dịch vụ ngoài** | Payment Pending, Succeeded, Failed | Thanh toán thành công nhưng dịch vụ đặt hàng chưa ghi nhận |

Trạng thái có thể **ẩn** với người kiểm thử. Ví dụ, UI hiện “Mã chưa được áp”, nhưng máy chủ đã ghi một lần áp mã. Lần bấm tiếp theo có thể kích hoạt defect cộng dồn hoặc bị từ chối bất thường.

### 4.2. Mô hình trạng thái cho mã giảm giá

Giả sử mỗi đơn hàng có ba trạng thái minh họa:

~~~mermaid
stateDiagram-v2
    [*] --> ChuaAp
    ChuaAp --> DaAp: Áp SAVE10 hợp lệ
    ChuaAp --> ChuaAp: Mã sai hoặc chưa đủ ngưỡng
    DaAp --> DaAp: Gửi lại cùng thao tác / không giảm thêm
    DaAp --> DaHuy: Hủy mã theo quy tắc
    DaHuy --> DaAp: Áp lại nếu được phép
~~~

Sơ đồ chỉ là ví dụ. Một sản phẩm thật có thể không cho hủy mã, không cho áp lại hoặc có nhiều mã đồng thời; cần chốt quy tắc trước khi viết oracle.

**Điều kiện kích hoạt có thể nằm ở chuyển trạng thái**, chẳng hạn:

- Lần đầu áp mã: **Chưa áp → Đã áp**; kết quả đúng.
- Người dùng làm mới trang rồi gửi lại yêu cầu: **Đã áp → Đã áp**; hệ thống lỗi nếu giảm thêm lần nữa.
- Người dùng sửa số lượng hàng sau khi áp mã: giá trị cần tính lại theo quy tắc cập nhật giỏ; nếu cache không được làm mới, khoản giảm có thể sai.
- Người dùng thanh toán cùng lúc có job nền hết hạn mã: kết quả phải theo quy tắc về **thời điểm đánh giá hiệu lực** đã được xác nhận.

Để phát hiện các defect này, chỉ đặt `code=SAVE10` và `subtotal=500000` là chưa đủ; phải mô tả **trạng thái ban đầu và chuỗi thao tác**.

### 4.3. Các chuỗi thực thi nên nghĩ tới

| Chuỗi thao tác | Dữ liệu giống nhau? | Trạng thái khác nhau? | Khả năng phát hiện |
| --- | --- | --- | --- |
| Mở giỏ mới → áp mã một lần | Có | Chưa áp | Luồng cơ bản |
| Áp mã → áp mã lần nữa | Có | Đã áp | Lỗi cộng dồn |
| Áp mã → reload trang → áp lại | Có | Có thể client mất trạng thái, server giữ | Lỗi không đồng bộ client/server |
| Áp mã → đổi số lượng hàng → xem lại giá | Mã giữ nguyên, tổng thay đổi | Cache có thể cũ | Lỗi không tính lại |
| Áp mã → thanh toán → dùng nút Back → gửi lại | Request có thể trùng | Đơn đã chốt | Lỗi chuyển trạng thái |
| Gửi hai yêu cầu áp mã gần đồng thời | Có | Hai request cùng đọc trạng thái ban đầu | Race condition, cập nhật trùng |

Hai request “gần đồng thời” không tương đương với việc nhấn hai lần tuần tự. Nếu hệ thống có xử lý bất đồng bộ, cả hai request có thể cùng nhìn thấy trạng thái “chưa áp” trước khi request nào ghi “đã áp”. Đây là điều kiện đặc biệt để kiểm tra **tính nguyên tử**, **idempotency** và cơ chế xử lý yêu cầu trùng.

### 4.4. State leakage giữa các test case

Một test có thể Pass khi chạy một mình nhưng Fail khi chạy sau test khác vì **trạng thái bị rò rỉ**:

- Test A tạo mã và áp vào đơn; test B dùng lại đơn đó mà không reset.
- Test A bật feature flag; test B giả định flag tắt.
- Test A điền cache; test B nhìn thấy tổng tiền cũ.
- Test A đổi đồng hồ mô phỏng nhưng không hoàn nguyên.
- Test A ghi cùng một email/tài khoản thử nghiệm, làm test B gặp dữ liệu trùng.

Cách giảm nhiễu: dùng fixture có thể tạo lại, khóa định danh test hoặc tạo ID độc lập, reset trạng thái theo cơ chế được hỗ trợ, ghi rõ trạng thái ban đầu và cleanup đáng tin cậy. Không nên “sửa” lỗi bằng cách bỏ test chạy trước nếu vấn đề thực sự là dữ liệu dùng chung hoặc hệ thống không xử lý trạng thái đúng.

## 5. Nhóm điều kiện thứ ba: môi trường thực thi

Một defect có thể lộ ra ở staging nhưng không lộ ở local vì **cấu hình hoặc hạ tầng khác nhau**. Cũng có khi không có defect chức năng: môi trường kiểm thử cấu hình sai làm test thất bại. Người kiểm thử phải phân biệt bằng bằng chứng.

### 5.1. Những chiều môi trường đáng ghi lại

| Chiều môi trường | Ví dụ thay đổi | Hành vi sai có thể kích hoạt |
| --- | --- | --- |
| **Build và phiên bản** | Commit, release, migration, phiên bản API khác nhau | Hai môi trường thực chất chạy hai phiên bản logic |
| **Feature flag / config** | Ngưỡng chiết khấu, cờ tính năng, cấu hình làm tròn | Cùng input nhưng logic sử dụng quy tắc khác |
| **Hệ điều hành / runtime** | Phiên bản JDK/Python/Node, thư viện hệ thống | Xử lý số, thời gian hoặc tương thích phụ thuộc |
| **Trình duyệt / thiết bị** | Chrome, Safari, WebView, kích thước màn hình | Nút không hoạt động, form không gửi, UI cache |
| **Locale / múi giờ** | `vi-VN`, `en-US`, `Asia/Ho_Chi_Minh`, UTC | Parse tiền sai, mã hết hạn tại mốc thời gian sai |
| **Cơ sở dữ liệu** | Schema/migration, collation, isolation level, dữ liệu seed | Query chọn sai bản ghi, cập nhật mất dữ liệu |
| **Mạng** | Latency cao, mất gói, timeout, offline/online | Retry, gửi lặp, trạng thái chờ không kết thúc |
| **Tải và đồng thời** | Nhiều người dùng cùng thao tác | Race condition, nghẽn hàng đợi, giới hạn tài nguyên |
| **Dịch vụ phụ thuộc** | Sandbox và production có hợp đồng API hoặc phản hồi khác | Xử lý sai lỗi, payload, timeout |
| **Quyền và bí mật cấu hình** | Quyền tài khoản, token, chứng chỉ hết hạn | Lỗi xác thực, gọi dịch vụ không thành công |

**Không phải cứ lỗi chỉ thấy ở staging thì là “lỗi môi trường”.** Cần so sánh yêu cầu và cấu hình được hỗ trợ. Nếu sản phẩm được cam kết chạy đúng trên staging/production nhưng code chỉ hoạt động ở local, đó vẫn có thể là defect của sản phẩm hoặc quy trình triển khai.

### 5.2. Ví dụ múi giờ: một thời điểm, hai biểu diễn

Giả sử yêu cầu đã chốt rằng mã khuyến mại **hết hiệu lực từ 00:00 ngày 01/01/2027 theo giờ Việt Nam (UTC+07:00)**. Thời điểm đó tương đương:

\[
\text{2027-01-01 00:00 +07:00} = \text{2026-12-31 17:00 UTC}
\]

| Thời điểm kiểm tra (giờ Việt Nam) | Kỳ vọng |
| --- | --- |
| 31/12/2026 23:59:59 | Còn hiệu lực |
| 01/01/2027 00:00:00 | Hết hiệu lực |
| 01/01/2027 00:00:01 | Hết hiệu lực |

Nếu code so sánh ngày giờ **không mang múi giờ** và mặc nhiên coi dữ liệu là UTC, lỗi có thể chỉ xuất hiện quanh ranh giới ngày. Test chạy trưa hôm trước hoàn toàn có thể Pass.

Để tái hiện có ý nghĩa, cần ghi **thời điểm tuyệt đối**, múi giờ, cách lưu expiry trong database, thời gian máy chủ, giả định đồng bộ đồng hồ và cách đặt/freeze thời gian trong môi trường test. Không thay đồng hồ hệ thống dùng chung một cách tùy tiện, vì việc đó có thể gây nhiễu cho các test khác.

### 5.3. Ví dụ mạng chậm: thời điểm là một biến kích hoạt

Trong luồng thanh toán:

1. Người dùng nhấn **Thanh toán**.
2. Máy chủ gửi yêu cầu cho đối tác, nhưng phản hồi về chậm.
3. Người dùng nhấn lần nữa hoặc client tự retry.
4. Nếu thiếu cơ chế chống thực thi trùng, có thể phát sinh nhiều giao dịch hoặc nhiều đơn.

Ở môi trường local kết nối nhanh, bước 3 có thể hầu như không xảy ra. Muốn thử trường hợp này cần mô phỏng **độ trễ và lỗi có kiểm soát** rồi quan sát request ID, idempotency key, giao dịch phía máy chủ và trạng thái cuối. Chỉ thấy hai spinner không đủ để kết luận đã có giao dịch trùng.

Những thử nghiệm gây lỗi mạng, thời gian hay tải nên thực hiện trong **môi trường được cấp quyền**, dùng dữ liệu thử nghiệm và có cách khôi phục.

## 6. Tương tác giữa dữ liệu, trạng thái và môi trường

Phần khó nhất không nằm ở một yếu tố riêng rẽ mà ở **tổ hợp** của chúng.

Ví dụ, defect cộng dồn mã chỉ xuất hiện khi:

- **Dữ liệu:** mã SAVE10 hợp lệ, giỏ đủ ngưỡng.
- **Trạng thái:** mã đã được áp vào đơn.
- **Chuỗi thao tác:** client gửi hai request cùng nội dung.
- **Môi trường/thời điểm:** mạng chậm khiến hai request đến đủ gần để cùng đọc trạng thái cũ.

Nếu thay một yếu tố, failure có thể không xuất hiện. Đây là lý do việc “em thử rồi, máy em vẫn đúng” không đủ bác bỏ bug report có bước tái hiện rõ.

### 6.1. Ma trận điều kiện kích hoạt minh họa

| ID | Tiền hàng | Trạng thái trước | Thao tác | Môi trường | Kỳ vọng |
| --- | ---: | --- | --- | --- | --- |
| C-01 | 500.000 | Chưa áp | Áp một lần | Mạng ổn định | Giảm 50.000 VND |
| C-02 | 500.000 | Đã áp | Áp lại tuần tự | Mạng ổn định | Tổng giảm vẫn 50.000 VND |
| C-03 | 500.000 | Chưa áp | Gửi hai yêu cầu gần đồng thời | Mạng trễ có kiểm soát | Chỉ một lần giảm được ghi nhận |
| C-04 | 490.000 | Chưa áp | Áp SAVE10 | Ship 20.000 VND | Không giảm |
| C-05 | 500.000 | Chưa áp | Áp tại đúng thời điểm mã hết hạn | Đồng hồ cố định ở mốc expiry đã chốt | Không giảm |
| C-06 | 500.000 | Đã áp | Reload, áp lại | Trình duyệt xóa state giao diện | Tổng giảm vẫn 50.000 VND |

Dòng C-03 cần biết **điểm đọc/ghi trạng thái** trên máy chủ; dòng C-05 cần đặc tả **mốc hiệu lực chính xác**. Mỗi ca chỉ có oracle hoàn chỉnh khi quy tắc liên quan đã được xác nhận.

### 6.2. Vì sao không thử mọi tổ hợp?

Giả sử có 6 giá trị tiền hàng × 3 trạng thái mã × 4 loại thao tác × 3 cấu hình mạng × 2 múi giờ = **432 tổ hợp**. Thêm trình duyệt, trạng thái đăng nhập và build sẽ làm số ca tăng nhanh.

Cách chọn có cơ sở:

1. **Ưu tiên rủi ro cao:** sai tiền, mất dữ liệu, lộ thông tin, thao tác không thể phục hồi.
2. **Chọn ca cơ sở:** một lần chạy với dữ liệu và môi trường bình thường.
3. **Đổi một yếu tố có chủ đích:** tìm điểm biên và điều kiện khác biệt.
4. **Kết hợp các yếu tố nghi ngờ tương tác:** ví dụ mã đã áp × retry × mạng chậm.
5. **Dùng pairwise hoặc tổ hợp có ràng buộc** nếu nhiều tùy chọn độc lập có thể tương tác; bổ sung ca đặc biệt cho logic 3 chiều hoặc nhiều chiều khi có bằng chứng/rủi ro.
6. **Ghi phần chưa bao phủ:** không coi số lượng ca nhiều là bằng chứng đã thử mọi trạng thái.

Pairwise đảm bảo mỗi **cặp giá trị của hai yếu tố** xuất hiện trong tập ca đã tạo, nếu được thiết kế đúng và tôn trọng ràng buộc; nó **không bảo đảm** phát hiện mọi lỗi chỉ xuất hiện khi ba hay nhiều yếu tố kết hợp.

## 7. Từ điều kiện kích hoạt đến test case thực thi được

Một test case có thể tái hiện phải cho biết **trạng thái bắt đầu, dữ liệu cụ thể, môi trường, chuỗi hành động, kết quả kỳ vọng và nơi quan sát**.

### 7.1. Mẫu test case cho tình huống phụ thuộc nhiều điều kiện

| Trường | Câu hỏi cần trả lời |
| --- | --- |
| **ID / Risk / Requirement** | Ca này truy vết quy tắc hay rủi ro nào? |
| **Build và môi trường** | Phiên bản nào, feature flag nào, DB/locale/mạng nào? |
| **Preconditions** | Giỏ, mã, tài khoản, trạng thái đơn, cache, quyền hiện tại? |
| **Test data** | Giá trị cụ thể; nguồn tạo dữ liệu và cách reset? |
| **Steps / Timing** | Thao tác theo thứ tự nào; có đợi, retry, đồng thời hay không? |
| **Expected result / Oracle** | Kết quả đúng theo tài liệu nào; kiểm tra UI, API hay DB? |
| **Actual / Evidence** | Kết quả thực tế, thời điểm, request ID, log, ảnh chụp? |
| **Postconditions / Cleanup** | Trạng thái sau test và cách trả môi trường về trạng thái ban đầu? |
| **Result** | Pass, Fail, Blocked, Not Run theo tiêu chí đã xác định |

Trước khi chạy, **Actual** để trống; không ghi giả định của bản thân thành bằng chứng thật.

### 7.2. Test case mẫu: lỗi cộng dồn sau reload

**TC-STATE-REAPPLY-01 — Không giảm tiền hai lần khi mã đã áp và người dùng reload**

- **Yêu cầu minh họa:** Một đơn hàng không được nhận giảm giá hai lần bởi cùng mã SAVE10.
- **Môi trường:** staging-test, build được ghi lại; một tài khoản thử nghiệm; không có các khoản giảm khác.
- **Dữ liệu:** đơn hàng có tiền hàng 500.000 VND, phí giao hàng 20.000 VND; mã SAVE10 còn hiệu lực; đơn ban đầu chưa áp mã.
- **Preconditions:** trạng thái mã trên máy chủ là **Chưa áp**, DB/giỏ đã reset; có quyền quan sát khoản giảm và trạng thái đơn qua API hoặc log được phép.
- **Bước 1:** Mở giỏ và xác nhận tiền hàng là 500.000 VND.
- **Bước 2:** Áp SAVE10 lần đầu; ghi nhận số tiền giảm và mã đơn hàng.
- **Bước 3:** Tải lại trang (reload); không tạo đơn hàng khác.
- **Bước 4:** Thử áp lại cùng mã theo luồng UI/API được sản phẩm hỗ trợ.
- **Bước 5:** Kiểm tra tổng mức giảm và trạng thái cuối ở cả giao diện và nguồn dữ liệu có thẩm quyền.
- **Expected:** chỉ ghi nhận **một** lần giảm 50.000 VND; tổng thanh toán, nếu không có khoản khác, là **470.000 VND** (500.000 + 20.000 − 50.000). Phản hồi lần áp lại có thể là “đã áp” hoặc kết quả idempotent, tùy đặc tả; không tăng mức giảm.
- **Postcondition:** dọn dữ liệu/đánh dấu đơn thử nghiệm theo quy trình an toàn.
- **Status khi mới thiết kế:** **Not Run**.

Một test case khác cần được tạo riêng cho **hai request đồng thời**. Nếu chỉ chạy TC-STATE-REAPPLY-01 thành công, ta mới biết hệ thống xử lý tốt chuỗi tuần tự có reload; chưa đủ chứng minh an toàn trước *race condition*.

## 8. Tái hiện và cô lập failure

“Không tái hiện được” thường là dấu hiệu **thiếu thông tin về điều kiện**, không phải bằng chứng failure ban đầu không có thật.

### 8.1. Quy trình tái hiện có hệ thống

1. **Khóa kỳ vọng:** xác nhận hành vi nào được xem là đúng qua yêu cầu, hợp đồng API hoặc người phụ trách nghiệp vụ.
2. **Bảo toàn chứng cứ:** lấy request ID, mã đơn giả lập, input, timestamp kèm timezone, build, môi trường, log/response/ảnh chụp cần thiết.
3. **Lập lại trạng thái:** tạo đúng tài khoản, đơn hàng, dữ liệu seed, cache và điều kiện phụ thuộc.
4. **Chạy đúng chuỗi thao tác:** giữ thứ tự, số lần lặp, khoảng chờ, mạng và phiên đăng nhập nếu liên quan.
5. **So sánh với trường hợp đối chứng:** thay một biến nghi ngờ, chẳng hạn phí giao hàng 20.000 → 0, hoặc áp lần hai → không áp lần hai.
6. **Thu hẹp điều kiện tối thiểu:** giữ lại những yếu tố thực sự cần để failure xuất hiện, bỏ các thao tác thừa nếu bằng chứng cho phép.
7. **Ghi mức độ tái hiện:** ví dụ “3/5 lần trên build X, mạng mô phỏng 1.000 ms” thay vì khẳng định “lúc nào cũng bị”.
8. **Bàn giao và xác minh:** báo defect rõ ràng; sau sửa thì *retest* đúng điều kiện kích hoạt, rồi *regression test* những luồng liên quan.

Với lỗi không ổn định, cần ghi những **biến chưa kiểm soát**: thời điểm job nền chạy, thứ tự xử lý message, tải hệ thống, bộ nhớ cache, thời gian mạng. Thử nhiều lần giúp ước lượng khả năng lộ ra nhưng không thay thế phân tích nguyên nhân.

### 8.2. Thu nhỏ ca kiểm thử: dữ liệu nào thật sự cần?

Giả sử failure xảy ra khi một giỏ có 10 sản phẩm, nhiều địa chỉ giao hàng và mã SAVE10. Đừng mặc nhiên đưa cả giỏ lớn vào mọi lần thử. Hãy kiểm tra:

- Giảm còn **một sản phẩm** và giữ đúng subtotal có lộ lỗi?
- Bỏ **phí vận chuyển** đi thì có hết lỗi?
- Dùng **mã khác** hoặc không nhập mã thì sao?
- Giữ dữ liệu nhưng **reset trạng thái đơn** có thay đổi kết quả?
- Giữ dữ liệu và trạng thái nhưng chuyển từ **mạng trễ** sang mạng bình thường có khác?

Nếu failure chỉ xuất hiện khi subtotal=490.000 và shipping=20.000, đầu mối nghi ngờ là quy tắc tính ngưỡng. Nếu nó chỉ xuất hiện sau reload và lần áp thứ hai, đầu mối có thể nằm ở logic trạng thái. Những phép so sánh này **gợi ý vị trí điều tra**, chưa tự chứng minh nguyên nhân gốc.

### 8.3. Bug report minh họa

Giả sử trong môi trường học tập có quan sát giả lập như sau:

| Trường | Nội dung |
| --- | --- |
| **ID** | BUG-DATA-001 |
| **Tiêu đề** | SAVE10 được chấp nhận khi tiền hàng 490.000 VND và ship 20.000 VND |
| **Yêu cầu / test** | Ngưỡng 500.000 chỉ tính tiền hàng / D-04 |
| **Build / môi trường** | checkout-demo, staging-test, build và config được ghi ở bản chạy |
| **Preconditions** | Giỏ mới, không có mã trước đó; SAVE10 còn hiệu lực |
| **Input** | subtotal=490000 VND; shipping=20000 VND; code=SAVE10 |
| **Steps** | Mở giỏ → kiểm tra subtotal, shipping → nhập SAVE10 → áp mã |
| **Expected** | Không giảm tiền; tổng thanh toán là 510.000 VND nếu không có khoản nào khác |
| **Actual (giả lập)** | Hệ thống giảm 49.000 VND; tổng còn 461.000 VND |
| **Tần suất** | Chưa xác định; cần chạy lại với dữ liệu reset |
| **Evidence cần kèm** | Ảnh UI, API response, request ID, số tiền trước/sau, thời điểm và build |
| **Severity đề xuất** | Cao nếu ảnh hưởng tiền thanh toán; quyết định mức độ theo quy ước dự án |

Thông tin **Actual** trong bảng chỉ là **tình huống giả lập cho mục đích học**, không phải kết quả đã chạy trên sản phẩm thật. Lỗi liên quan tài chính nên ưu tiên tái hiện và kiểm tra tại các lớp xử lý tiền có thẩm quyền.

## 9. Tránh kết luận nhầm khi test thất bại

Không phải mọi kết quả Fail đều do defect sản phẩm. Phân biệt các trường hợp sau:

| Hiện tượng | Câu hỏi xác minh | Hành động |
| --- | --- | --- |
| **Test oracle sai** | Kỳ vọng có dựa trên phiên bản yêu cầu đúng không? | Làm rõ yêu cầu, chỉnh test case; chưa vội mở bug sản phẩm |
| **Dữ liệu đầu vào sai** | Tổng tiền, loại mã, trạng thái và quyền có đúng precondition không? | Tạo lại dữ liệu, ghi sai lệch trong biên bản |
| **Môi trường không sẵn sàng** | Dịch vụ/DB có đang mất kết nối không? | Ghi **Blocked** nếu chưa thực thi được hành vi mục tiêu |
| **Defect sản phẩm** | Với dữ liệu và môi trường hợp lệ, actual có lệch oracle đáng tin cậy? | Ghi defect kèm bằng chứng |
| **Test tự động không ổn định** | Assertion có dựa vào timing, locator hoặc dữ liệu dùng chung không? | Điều tra test và hệ thống; tránh sửa bằng sleep tùy ý |
| **Sai cấu hình triển khai** | Config/migration có đúng bản được yêu cầu không? | Xác định ai sở hữu cấu hình; ghi issue/defect đúng phạm vi |
| **Khác biệt thiết kế có chủ ý** | Hành vi trên mobile/desktop có được đặc tả khác nhau? | So với yêu cầu theo nền tảng, không dựa trên giả định cá nhân |

**Fail, Blocked và Not Run khác nhau:**

- **Fail:** Đã chạy điều kiện cần thiết và quan sát kết quả **không khớp** kỳ vọng hợp lệ.
- **Blocked:** Chưa thể thực thi hoặc đánh giá theo mục đích vì điều kiện cần thiết không sẵn sàng.
- **Not Run:** Chưa chạy; không suy ra đạt hay trượt.

Một kết quả Pass cũng phải giới hạn theo **data + state + environment + build** đã kiểm tra. Không mở rộng kết luận “đã an toàn với mọi retry” từ một ca nhấn nút hai lần tuần tự.

## 10. Chọn kỹ thuật kiểm thử dựa trên loại điều kiện kích hoạt

| Điều kiện nghi ngờ | Kỹ thuật phù hợp | Ví dụ |
| --- | --- | --- |
| Ngưỡng số, độ dài, thời gian | **Boundary value analysis** | 499.999 / 500.000 / 500.001; 1 giây trước/sau expiry |
| Nhóm đầu vào có cùng quy tắc | **Equivalence partitioning** | Mã hợp lệ, mã sai, mã hết hiệu lực |
| Nhiều điều kiện logic kết hợp | **Decision table** | Mã đúng? Đủ ngưỡng? Còn hiệu lực? |
| Kết quả phụ thuộc lịch sử thao tác | **State transition testing** | Chưa áp → Đã áp → Áp lại |
| Vấn đề do thứ tự, retry hoặc đồng thời | **Sequence/concurrency testing** | Gửi 2 request cùng idempotency key |
| Nhiều cấu hình/môi trường | **Configuration / compatibility testing** | Trình duyệt × locale × feature flag |
| Phụ thuộc mạng, thời gian, dịch vụ khác | **Fault injection / resilience testing** | Giả lập timeout, mất kết nối, đồng hồ cố định |
| Không biết trước chỗ lỗi, có dấu hiệu bất thường | **Exploratory testing** | Quan sát và thay điều kiện có chủ đích |

Các kỹ thuật này có thể phối hợp. Ví dụ, một test kiểm tra mã hết hạn cần **giá trị biên thời gian**, **trạng thái mã**, và **môi trường múi giờ**; một test kiểm tra áp mã hai lần cần **chuyển trạng thái** và có thể cần **kiểm thử đồng thời**.

### 10.1. Bảng quyết định nhỏ: các điều kiện đủ để áp mã

Giả định mã còn hiệu lực và chưa áp là yêu cầu bổ sung của ví dụ:

| Mã đúng? | Đủ ngưỡng? | Còn hiệu lực? | Chưa áp mã? | Kết quả |
| --- | --- | --- | --- | --- |
| Có | Có | Có | Có | Giảm theo quy tắc 10%, tối đa 100.000 VND |
| Có | Có | Có | Không | Không cộng dồn tiền giảm |
| Có | Không | Có | Có | Không giảm |
| Có | Có | Không | Có | Không giảm |
| Không | Có | Có | Có | Không giảm |

Bảng này chứa **những ca đại diện**, không liệt kê đủ 16 tổ hợp nhị phân. Nếu các điều kiện có tương tác đặc biệt, hãy hoàn thiện bảng và chỉ định giá trị “không quan trọng” khi đã có cơ sở nghiệp vụ.

### 10.2. Thử tự động theo điều kiện có kiểm soát

Tự động hóa phát huy tác dụng khi có thể **khởi tạo trạng thái chính xác** và **quan sát kết quả ổn định**. Ví dụ pseudo-test API:

~~~python
def test_reapplying_coupon_does_not_double_discount(api, order_factory):
    # Fixture tạo đơn độc lập; trạng thái ban đầu được biết rõ.
    order = order_factory(subtotal_vnd=500_000, shipping_vnd=20_000)

    first = api.apply_coupon(order.id, code="SAVE10")
    second = api.apply_coupon(order.id, code="SAVE10")
    latest = api.get_order(order.id)

    assert first.discount_vnd == 50_000
    # Phản hồi lần hai có thể là idempotent hoặc từ chối: tùy hợp đồng.
    assert latest.discount_vnd == 50_000
    assert latest.amount_due_vnd == 470_000
~~~

Đây là **mã minh họa phụ thuộc fixture/API giả định**, không phải test có thể chạy ngay nếu chưa có `api` và `order_factory`. Assertion về **trạng thái cuối** quan trọng hơn việc chỉ nhìn thông báo của request thứ hai. Test này vẫn chạy **tuần tự**; để kiểm tra race condition phải có kiểm soát cách chạy đồng thời và cơ chế ghi nhận trạng thái sau khi cả hai request kết thúc.

## 11. Thiết kế dữ liệu và môi trường để tái hiện được

### 11.1. Danh mục thông tin cần ghi cho một lần chạy

| Nhóm | Giá trị nên lưu |
| --- | --- |
| **Test/build** | Test ID, requirement ID, version/commit, run ID |
| **Dữ liệu** | Subtotal, shipping, coupon, các tham số thay đổi kết quả; ID dữ liệu giả lập |
| **Trạng thái trước/sau** | Trạng thái mã, đơn, phiên đăng nhập, cache/DB nếu có thể quan sát |
| **Chuỗi thao tác** | Thứ tự, số lần retry, cách reload, tác vụ nền liên quan |
| **Thời gian** | Timestamp ISO 8601 kèm offset hoặc UTC, thời điểm hết hạn |
| **Môi trường** | Local/test/staging, browser, runtime, cấu hình, flag, phiên bản API |
| **Mạng/phụ thuộc** | Latency mô phỏng, timeout, loại phản hồi dịch vụ ngoài |
| **Oracle và quan sát** | Nguồn expected, actual, trạng thái, log/request ID, ảnh/video cần thiết |

Không cần đưa toàn bộ log hoặc database dump vào mọi bug report. Chọn **thông tin tối thiểu đủ tái hiện và phân tích**, tránh ghi bí mật, token, thông tin thanh toán và dữ liệu cá nhân thật. Với dữ liệu thử nghiệm nhạy cảm, tuân theo chính sách truy cập và lưu trữ của tổ chức.

### 11.2. Thiết kế dữ liệu test có khả năng cô lập

- **Dùng seed/fixture có tên và phiên bản:** một dataset để tạo đơn có tiền hàng sát ngưỡng, một dataset cho mã hết hạn.
- **Giữ tính độc lập:** mỗi ca nhận tài khoản/đơn riêng hoặc reset có kiểm chứng.
- **Cố định yếu tố ngẫu nhiên** khi cần tái hiện, đồng thời vẫn có ca chủ đích thay đổi dữ liệu.
- **Cố định thời gian trong phạm vi test** với đồng hồ giả lập/điểm điều khiển của ứng dụng; hoàn nguyên sau khi chạy.
- **Dùng mock đúng mục đích:** mock giúp ép timeout và các phản hồi khó tạo; vẫn cần test hợp đồng và tích hợp thật cho những rủi ro liên quan.
- **Quan sát ở đúng lớp:** lỗi tiền cần so sánh số tiền lưu/được tính trên nguồn có thẩm quyền, không chỉ ảnh giao diện.
- **Ghi giới hạn:** chạy mock thành công chưa chứng minh hoạt động với mọi hành vi của dịch vụ thật.

### 11.3. Vì sao “chạy lại cho Pass” không phải cách xử lý?

Một lần retry làm test Pass có thể là do timing đã đổi, trạng thái cache khác hoặc tải giảm. Khi kết quả không ổn định:

1. Ghi cả lần Pass và Fail cùng điều kiện quan sát.
2. So sánh các biến giữa hai lần.
3. Lưu bằng chứng theo run ID để tránh ghép nhầm dữ liệu.
4. Tìm điểm đồng bộ đáng tin cậy (sự kiện trạng thái, response, job hoàn tất), tránh chờ cố định thiếu cơ sở.
5. Nếu nghi ngờ defect sản phẩm, viết test có cách tạo điều kiện kích hoạt tốt hơn; nếu test script lỗi, sửa fixture/assertion phù hợp.

Số lần chạy lại không làm lỗi biến mất; điều quan trọng là **hiểu vì sao kết quả khác nhau**.

## 12. Thực hành: từ failure mơ hồ đến điều kiện kích hoạt

### 12.1. Tình huống

Một nhóm báo cáo:

> “Khách hàng đôi lúc được giảm giá hai lần khi mạng yếu, nhưng trên máy developer thử lại thì không thấy.”

Yêu cầu nghiệp vụ giả định: một đơn hàng đủ điều kiện chỉ nhận **một** mức giảm SAVE10; retry cùng yêu cầu không làm tăng tiền giảm. Người kiểm thử có staging và API tạo đơn thử nghiệm, có quyền xem số tiền cuối của đơn, và có công cụ giả lập độ trễ mạng.

**Bài tập:**

1. **Phân loại:** Xác định đâu là *failure quan sát được*, đâu mới là *defect nghi ngờ*. Chưa đủ thông tin để quy nguyên nhân gốc là gì?
2. **Dữ liệu:** Chọn một subtotal đủ ngưỡng và tính khoản giảm kỳ vọng. Chọn thêm một ca dưới ngưỡng để phân biệt vấn đề điều kiện áp dụng.
3. **Trạng thái:** Viết chuỗi hành động cần kiểm tra từ **Chưa áp → Đã áp → Gửi lại**; bổ sung một ca **hai request đồng thời**.
4. **Môi trường:** Liệt kê build, network delay, tài khoản, feature flag và thông tin phụ thuộc cần lưu.
5. **Thiết kế test case:** Viết đầy đủ preconditions, data, steps, expected, actual (để trống trước khi chạy), evidence và cleanup cho một ca.
6. **Cô lập:** Nêu hai phép thử đối chứng để xác định failure phụ thuộc vào trạng thái, thứ tự hay mạng.
7. **Báo lỗi:** Soạn tiêu đề bug, expected/actual, tần suất thử được và những bằng chứng cần đính kèm.
8. **Bao phủ rủi ro:** Giải thích vì sao một ca “nhấn hai lần” Pass chưa đủ kết luận an toàn trước các request đồng thời.

### 12.2. Gợi ý lời giải và tiêu chí tự đánh giá

| Câu hỏi | Gợi ý có thể kiểm chứng |
| --- | --- |
| **Failure** | Một đơn bị ghi khoản giảm lớn hơn mức cho phép hoặc bị trừ giảm hai lần |
| **Defect nghi ngờ** | Thiếu xử lý chống request trùng, cập nhật trạng thái không nguyên tử, cache/đối soát sai; cần điều tra để xác nhận |
| **Dữ liệu** | Subtotal=500.000 VND, ship=20.000 VND; giảm đúng một lần 50.000 VND |
| **Thao tác tuần tự** | Tạo đơn mới → áp mã → reload/gửi lại → kiểm tra trạng thái cuối |
| **Thao tác đồng thời** | Hai request cùng đơn và cùng ý định áp mã; ghi request ID, phản hồi và số tiền cuối |
| **Môi trường** | Build, config, thời gian, mạng giả lập, phiên bản API và trạng thái ban đầu |
| **Oracle** | Sau mọi cách gửi lặp được hỗ trợ, tổng giảm cho đơn không vượt một lần 50.000 VND |
| **Khoảng trống còn lại** | Timeout với đối tác thật, xử lý hàng đợi, giao dịch phục hồi, tải cao, xử lý giữa nhiều phiên bản dịch vụ |

Một câu trả lời đạt yêu cầu khi **người khác có thể tạo lại dữ liệu, tái lập trạng thái, chạy cùng thứ tự/timing và xác định đúng sai từ một nguồn kỳ vọng rõ ràng**. Nếu mới ghi “bấm thử nhiều lần để xem có lỗi không”, test còn thiếu điều kiện kích hoạt và điểm quan sát.

### 12.3. Câu hỏi kiểm tra nhanh

1. **Vì sao code sai nhưng test vẫn Pass?** Vì test có thể chưa kích hoạt defect, sai lệch bị che khuất hoặc assertion chưa quan sát đúng hậu quả.
2. **Cùng input nhưng kết quả khác nhau có nhất thiết là lỗi ngẫu nhiên?** Không. State, action sequence, timing, build hoặc environment có thể khác.
3. **Test chỉ chạy tuần tự có chứng minh chống race condition?** Không. Phải đánh giá các luồng đồng thời có liên quan.
4. **Nếu API không chạy vì staging mất kết nối, nên ghi Fail hay Blocked?** Thường là **Blocked** đối với ca chức năng chưa thể chạy, đồng thời ghi issue môi trường.
5. **Có cần test mọi tổ hợp dữ liệu × trạng thái × môi trường?** Không khả thi trong nhiều dự án; ưu tiên theo rủi ro, giá trị biên, chuyển trạng thái và tương tác quan trọng, đồng thời ghi rõ phần chưa phủ.

## 13. Từ một failure đến năng lực kiểm thử có phương pháp

Khi thấy hành vi sai, đừng dừng ở câu “nó bị lỗi”. Hãy hỏi theo thứ tự:

**Dữ liệu nào? → Trạng thái ban đầu nào? → Thao tác theo thứ tự nào? → Môi trường và thời điểm nào? → Kết quả kỳ vọng lấy từ đâu? → Kết quả nào quan sát được? → Nếu đổi một điều kiện thì chuyện gì thay đổi?**

Việc tìm điều kiện kích hoạt giúp chuyển một báo cáo mơ hồ thành **test case tái hiện được**, giúp developer có hướng điều tra và giúp nhóm biết rủi ro nào đã được kiểm tra. Tuy vậy, không thấy failure trong những ca đã chạy **không chứng minh** sản phẩm không còn defect. Năng lực kiểm thử nằm ở việc lựa chọn điều kiện có ý nghĩa, kiểm soát trạng thái/môi trường, quan sát đúng đầu ra và nêu rõ giới hạn của bằng chứng.
