# Hiển thị một phần dữ liệu: thiết kế che giấu an toàn trên giao diện

> **Chương:** Mã hóa và che giấu dữ liệu  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, thông báo minh bạch và thực hiện quyền của chủ thể dữ liệu đến Privacy by Design, chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Giải thích vì sao chỉ nên **hiển thị phần dữ liệu cần thiết** cho mỗi tác vụ, người dùng và ngữ cảnh.
2. Phân biệt **che giấu khi hiển thị (display masking)** với mã hóa, token hóa, giả danh hóa, ẩn danh hóa và xóa bỏ dữ liệu.
3. Chọn mẫu hiển thị một phần phù hợp cho số điện thoại, email, tài khoản, thẻ thanh toán và các trường nhạy cảm khác, đồng thời hiểu khi nào phải ẩn toàn bộ.
4. Thiết kế luồng **xem thêm có kiểm soát** và bảo đảm thông tin không bị lộ qua API, DOM, thông báo, bản xuất hoặc nhật ký.
5. Đánh giá rủi ro tiết lộ qua các mảnh thông tin, viết tiêu chí kiểm thử và áp dụng Privacy by Design vào sản phẩm.

## 2. Hiển thị một phần dữ liệu là gì?

**Hiển thị một phần dữ liệu** là cách chỉ đưa ra một phần được chọn của giá trị gốc, che các ký tự hoặc đoạn còn lại. Ví dụ, màn hình quản lý liên hệ chỉ ghi **“Số điện thoại kết thúc bằng 4821”** thay vì hiện cả số điện thoại. Người dùng vẫn có thể phân biệt phương thức liên hệ đã lưu mà không cần xem toàn bộ thông tin.

Cơ chế này giải quyết một tình huống quen thuộc: hệ thống cần dùng dữ liệu cá nhân để vận hành, nhưng **người nhìn màn hình không phải lúc nào cũng cần biết toàn bộ giá trị**. Các vị trí thường áp dụng:

- Danh sách khách hàng, tài khoản và giao dịch.
- Trang xác nhận kênh nhận mã bảo mật hoặc thông báo.
- Giao diện nhân viên hỗ trợ đối chiếu một phương thức liên hệ.
- Hóa đơn, biên nhận, thông báo trên màn hình và trang lịch sử.
- Báo cáo hoạt động và ảnh chụp màn hình phục vụ trao đổi nội bộ.

Ví dụ dữ liệu giả định:

| Dữ liệu gốc (chỉ để minh họa) | Hiển thị gợi ý | Lý do |
|---|---|---|
| Số điện thoại \`+84 912 345 678\` | \`Số điện thoại kết thúc bằng 5678\` | Giúp nhận biết số đã đăng ký, giảm tiết lộ phần còn lại. |
| Email \`minh.anh@example.org\` | \`Email đã đăng ký: m•••@e••••••.org\` | Giúp nhận biết tương đối; vẫn có thể lộ manh mối. |
| Thẻ thanh toán giả định \`4111 1111 1111 4821\` | \`Thẻ •••• 4821\` | Phân biệt phương thức thanh toán. |
| Tài khoản thanh toán giả định \`012345678901\` | \`Tài khoản kết thúc bằng 8901\` | Phục vụ chọn tài khoản khi thao tác. |
| Mã định danh cá nhân | \`Đã xác minh\` | Nếu mục đích chỉ là kiểm tra trạng thái, không cần hiển thị ký tự nào. |
| Địa chỉ nhà | \`Địa chỉ giao hàng đã lưu\` hoặc chỉ vùng cần thiết | Tránh lộ địa chỉ chi tiết trong danh sách. |

**Đây là ví dụ thiết kế, không phải quy tắc mặc định áp dụng cho mọi trường dữ liệu.** Ngay cả 3–4 ký tự cuối đôi khi cũng quá nhiều nếu đi cùng tên, vị trí hoặc ngữ cảnh nhạy cảm. Số ký tự giữ lại phải xuất phát từ mục đích xử lý và đánh giá rủi ro.

## 3. Phân biệt các biện pháp dễ bị nhầm lẫn

| Biện pháp | Mục tiêu chính | Dữ liệu gốc có thể còn tồn tại? | Có đủ để kết luận ẩn danh? |
|---|---|---|---|
| **Hiển thị một phần / masking** | Giảm thông tin mà người xem thấy trong một ngữ cảnh. | Có, thường dữ liệu gốc vẫn được xử lý tại hệ thống. | **Không.** |
| **Mã hóa (encryption)** | Bảo vệ tính bí mật của dữ liệu đối với người không có khóa hợp lệ, khi lưu trữ hoặc truyền tải. | Có; bên có quyền/khóa có thể giải mã. | **Không.** |
| **Token hóa** | Thay giá trị bằng token; bảng ánh xạ hoặc cơ chế token vault được quản lý riêng. | Có thể còn trong vault hoặc hệ thống gốc. | **Không mặc nhiên.** |
| **Giả danh hóa (pseudonymization)** | Giảm liên hệ trực tiếp với danh tính khi thông tin bổ sung được quản lý tách biệt. | Có hoặc có thể liên kết trở lại. | **Không mặc nhiên.** |
| **Ẩn danh hóa (anonymization)** | Làm dữ liệu không còn có thể được liên kết với cá nhân bằng những phương tiện có khả năng được sử dụng hợp lý trong bối cảnh áp dụng. | Tùy phương pháp và dữ liệu giữ lại. | Cần **đánh giá kết quả và ngữ cảnh**. |
| **Ẩn hẳn/không trả trường** | Không tiết lộ giá trị cho một người nhận hoặc chức năng. | Có thể còn ở nơi được phép lưu. | Không tự động biến dữ liệu gốc thành ẩn danh. |
| **Xóa dữ liệu theo chính sách** | Chấm dứt lưu giữ dữ liệu không còn cần thiết. | Cần xét cả bản sao, bản xuất và bản dự phòng. | Khác bản chất với hiển thị một phần. |

**Masking là kiểm soát phần được tiết lộ, không phải phép bảo vệ toàn bộ đường đi của dữ liệu.** Ví dụ, nếu web server trả về số điện thoại đầy đủ rồi trình duyệt dùng CSS để che giữa chuỗi, người có công cụ phát triển trình duyệt vẫn có thể đọc giá trị gốc từ phản hồi mạng, HTML hoặc JavaScript.

Bài học này tập trung vào **lớp hiển thị dữ liệu**. Khi xây dựng giải pháp, phải kết hợp với phân quyền, bảo mật truyền dẫn, mã hóa nơi lưu trữ và quản trị vòng đời dữ liệu.

## 4. Nguyên tắc thiết kế: chỉ tiết lộ thứ cần để hoàn thành tác vụ

Hãy đặt bốn câu hỏi trước khi chọn mẫu che giấu:

1. **Người đang nhìn là ai?** Chủ tài khoản, người được ủy quyền, nhân viên hỗ trợ, quản trị viên, người nhận email hoặc khách chưa đăng nhập?
2. **Họ muốn làm gì?** Chọn số điện thoại để nhận mã, phân biệt hai thẻ, kiểm tra kết quả xác minh hay sửa thông tin liên hệ?
3. **Mức dữ liệu tối thiểu là bao nhiêu?** Có cần 4 chữ số cuối, một phần tên miền, nhãn tự đặt (“Thẻ công ty”) hay chỉ cần “Đã xác minh”?
4. **Nếu màn hình bị nhìn trộm, chụp ảnh, lưu vào lịch sử hoặc chia sẻ, rủi ro là gì?** Dữ liệu có thể giúp nhận diện một cá nhân, xác nhận họ có tài khoản hoặc hỗ trợ tấn công lừa đảo không?

Một nguyên tắc thực hành: **hiển thị ít nhất có thể ngay từ lần hiển thị đầu tiên**. Tăng mức chi tiết chỉ khi có mục đích cụ thể và kiểm soát tương ứng.

### 4.1. Độ nhạy phụ thuộc ngữ cảnh

Ví dụ, bốn số cuối của một thẻ có thể hữu ích trên trang chọn phương thức thanh toán. Ngược lại, trên danh sách công khai chứa họ tên, địa chỉ và nơi làm việc, bốn số cuối có thể là một manh mối bổ sung để liên kết người dùng với nguồn khác.

Một email che một phần có thể vẫn để lộ tên công ty, nhà cung cấp dịch vụ hoặc độ dài tên người dùng. Một địa chỉ được rút gọn còn mã bưu chính hoặc phường/xã vẫn có thể xác định người trong nhóm nhỏ. Vì vậy, **không được đánh giá từng ô dữ liệu tách khỏi toàn bộ màn hình và nguồn dữ liệu khác**.

### 4.2. Chú ý cả dữ liệu tạo từ dữ liệu gốc

Không chỉ trường chính cần bảo vệ. Các thông tin sau cũng có thể gây tiết lộ:

- Tên hiển thị tự động suy từ email.
- Gợi ý tìm kiếm, autocomplete, danh sách lịch sử.
- Ảnh đại diện hoặc nhãn người nhận cạnh thông tin đã che.
- Mã QR, đường dẫn, metadata của tệp PDF và các thuộc tính HTML.
- Thông báo đẩy trên màn hình khóa hoặc tiêu đề email.

Nếu một trường bị che nhưng một thành phần khác hiển thị đầy đủ cùng thông tin, biện pháp che giấu không đạt mục tiêu.

## 5. Chọn mẫu hiển thị một phần theo loại dữ liệu

Không có một hàm \`mask()\` duy nhất an toàn cho tất cả trường. Chính sách phải xác định loại dữ liệu, người xem, mục đích, định dạng và rủi ro còn lại.

| Loại dữ liệu | Mẫu có thể cân nhắc | Tình huống không nên lộ thêm |
|---|---|---|
| **Số điện thoại** | \`Kết thúc bằng 5678\`; có thể dùng nhãn \`Số cá nhân\` do người dùng đặt. | Khách chưa xác minh danh tính hoặc màn hình có thể suy ra số của người khác. |
| **Email** | \`m•••@e••••.org\` hoặc \`Email đã được thêm\`. | Tên miền hoặc ký tự đầu tiết lộ tổ chức, danh tính hay trạng thái tham gia dịch vụ nhạy cảm. |
| **Thẻ thanh toán** | \`Visa •••• 4821\` nếu nghiệp vụ thực sự cần phân biệt thẻ. | Không được dùng phần hiển thị như bằng chứng duy nhất xác thực chủ thẻ; phải theo yêu cầu an toàn thanh toán áp dụng. |
| **Số tài khoản** | \`Tài khoản •••• 8901\` khi cần chọn tài khoản. | Đối tượng không có quyền xem danh sách tài khoản của người khác. |
| **Giấy tờ nhận dạng** | \`Đã xác minh\`, \`Giấy tờ kết thúc bằng …\` khi có nhu cầu rõ ràng. | Danh sách, thông báo và hồ sơ hỗ trợ chỉ cần trạng thái. |
| **Địa chỉ** | Thành phố hoặc vùng rộng; \`Địa chỉ giao hàng đã lưu\`. | Địa chỉ của người chịu rủi ro an toàn cá nhân; không cần số nhà, căn hộ. |
| **Ngày sinh** | Nhóm tuổi hoặc trạng thái \`Đủ điều kiện độ tuổi\`. | Không cần ngày/tháng/năm đầy đủ cho hoạt động hiện tại. |
| **Dữ liệu sức khỏe/nhân sự** | Trạng thái hoặc số liệu tổng hợp theo quyền phù hợp. | Giá trị một phần vẫn có thể làm lộ một sự kiện riêng tư. |

Nếu người dùng cần phân biệt nhiều mục có cùng bốn số cuối, **không tự động hiển thị thêm số**. Có thể bổ sung nhãn do họ đặt, loại phương thức, ngày thêm hoặc cách phân biệt ít nhạy cảm khác, sau khi đánh giá tổng thể.

## 6. Quy trình kiểm soát dữ liệu từ máy chủ đến giao diện

### 6.1. Che trước khi chuyển dữ liệu đến người nhận

Mục tiêu là người hoặc thiết bị không có quyền xem đầy đủ **không nhận được giá trị đầy đủ** trong phản hồi của chức năng đó.

~~~mermaid
flowchart TD
    A["Người dùng yêu cầu trang danh sách"] --> B["Máy chủ xác minh danh tính và quyền theo mục đích"]
    B --> C["Đọc dữ liệu theo quyền truy cập"]
    C --> D["Áp dụng chính sách hiển thị tối thiểu trên máy chủ"]
    D --> E["Tạo DTO chỉ chứa giá trị được phép hiển thị"]
    E --> F["Trả API và dựng giao diện"]
    F --> G["Kiểm tra DOM, cache, log, sự kiện, bản xuất và thông báo"]
    F --> H{"Người dùng cần xem đầy đủ?"}
    H -->|Không| I["Giữ dạng rút gọn"]
    H -->|Có| J["Yêu cầu mục đích, quyền và xác minh bổ sung khi phù hợp"]
    J --> K["Chỉ trả dữ liệu cần thiết trong phạm vi, thời gian được phép"]
    K --> L["Ghi nhận truy cập và hạn chế lưu giữ"]
~~~

**Chú ý:** Masking ở máy chủ không thay thế kiểm soát truy cập vào nguồn dữ liệu. Máy chủ vẫn cần bảo vệ kho chứa, trường dữ liệu nguyên bản và các endpoint nội bộ. Với những trường hợp chính người dùng được phép xem đầy đủ, nên có luồng yêu cầu riêng thay vì gửi sẵn rồi giấu bằng thuộc tính CSS.

### 6.2. Ví dụ triển khai bằng TypeScript

Đây là **mã minh họa phía máy chủ** để chuẩn hóa nguyên tắc “chỉ trả DTO đã che”. Trong ứng dụng thật, mã cần nằm sau bước xác thực và phân quyền; dữ liệu điện thoại phải được chuẩn hóa, xác thực khi lưu.

~~~ts
type CustomerRecord = {
  id: string;
  phoneE164: string | null; // Dữ liệu đã được chuẩn hóa ở bước nhập/lưu
  phoneVerified: boolean;
};

type CustomerListItem = {
  id: string;
  phoneDisplay: string;
  phoneVerified: boolean;
};

// Chỉ áp dụng cho số điện thoại đã chuẩn hóa, hợp lệ.
// Nếu quá ngắn hoặc không hợp lệ, ẩn toàn bộ.
function phoneDisplay(phone: string | null): string {
  if (!phone) return "Chưa có số điện thoại";

  const digits = phone.replace(/\D/g, "");
  if (digits.length <= 4) return "Số điện thoại đã lưu";

  return "Số điện thoại kết thúc bằng " + digits.slice(-4);
}

// Hàm này chỉ được gọi sau khi xác thực người yêu cầu,
// kiểm tra quyền xem bản ghi và mục đích lấy danh sách.
function toAuthorizedListItem(record: CustomerRecord): CustomerListItem {
  return {
    id: record.id,
    phoneDisplay: phoneDisplay(record.phoneE164),
    phoneVerified: record.phoneVerified,
  };
}

// DTO trả cho client KHÔNG có phoneE164.
// Endpoint xem đầy đủ (nếu có) phải kiểm tra quyền riêng.
~~~

**Điểm kiểm soát:**

- Không đưa \`phoneE164\` vào DTO của trang danh sách, GraphQL selection, JSON nhúng trong HTML hay trạng thái hydrate phía client.
- Không gửi số đầy đủ rồi che bằng \`password\` input, CSS \`filter\`, \`text-overflow\`, thay ký tự bằng JavaScript sau khi render, hoặc dùng một lớp phủ lên chữ thật.
- Không cho phép người dùng đổi quyền xem bằng tham số client như \`?showFull=true\` mà thiếu kiểm tra quyền ở máy chủ.
- Nếu có API xem đầy đủ, API đó phải trả về trường theo **đúng bản ghi, đúng đối tượng, đúng mục đích**, với kiểm soát thời hạn và ghi nhận truy cập phù hợp.

### 6.3. Xử lý giá trị thiếu, ngắn và sai định dạng

Một hàm làm mờ dễ mắc lỗi với chuỗi ngắn hoặc không đúng chuẩn:

~~~ts
// Cách làm thiếu an toàn:
function unsafeMask(value: string) {
  return "••••" + value.slice(-4);
}

// Với "1234", kết quả vẫn tiết lộ đủ 4 ký tự gốc.
// Với email, chuỗi cắt bừa có thể hiển thị phần nhạy cảm không mong muốn.
~~~

Chính sách nên xác định rõ: giá trị rỗng hiển thị thế nào; giá trị ngắn hơn ngưỡng thì ẩn hết; giá trị lỗi định dạng thì không đưa ra giao diện; mã quốc gia/đầu số có được giữ hay không. Riêng Unicode, email quốc tế hoặc chuỗi có ký tự ghép, cắt theo vị trí ký tự có thể tạo hiển thị sai; cần chuẩn hóa và kiểm thử theo loại dữ liệu.

## 7. Khi người dùng cần xem toàn bộ giá trị

Một số chức năng hợp lệ đòi hỏi xem hoặc sửa thông tin đầy đủ: chủ tài khoản kiểm tra địa chỉ giao hàng, người nhận thanh toán kiểm tra số tài khoản, hoặc bộ phận chuyên trách xử lý yêu cầu của chủ thể dữ liệu.

Thay vì mặc định hiện hết, hãy thiết kế thao tác **“Xem đầy đủ”** có kiểm soát:

1. Kiểm tra người yêu cầu đã đăng nhập và có quyền đối với **đúng bản ghi**.
2. Kiểm tra **mục đích hợp lệ** của việc xem; cân nhắc xác minh lại hoặc xác thực nhiều yếu tố nếu rủi ro cao.
3. Yêu cầu thao tác rõ ràng từ người dùng; không tự động mở rộng tất cả giá trị trong danh sách.
4. Chỉ trả trường cần thiết, trong thời gian hiển thị phù hợp; đóng khi đổi trang, kết thúc phiên hoặc hết hiệu lực.
5. Ghi nhận sự kiện truy cập với **metadata tối thiểu**, tránh ghi giá trị gốc vào log.
6. Thiết lập giới hạn tần suất và phát hiện việc xem hàng loạt bất thường.

Ví dụ giao diện:

~~~text
Phương thức liên hệ
Điện thoại: Kết thúc bằng 5678    [Xem đầy đủ]
Trạng thái: Đã xác minh

Sau thao tác được phép:
Điện thoại: +84 912 345 678        [Ẩn lại]
~~~

Nút **“Xem đầy đủ” không thay cho xác thực**. Mọi quyết định cấp quyền phải được thực hiện tại máy chủ và có khả năng từ chối. Nếu giá trị được trả về trong phiên hiển thị đầy đủ, vẫn phải tránh lưu ngoài phạm vi cần thiết ở client, log hoặc công cụ theo dõi hành vi.

## 8. Những đường rò rỉ phổ biến ngoài vùng hiển thị

Che đúng chuỗi đang nhìn thấy mới chỉ giải quyết một phần. Hãy kiểm tra toàn bộ đường đi của dữ liệu.

| Vị trí | Lỗi thường gặp | Biện pháp kiểm soát |
|---|---|---|
| **API / mạng** | Phản hồi JSON trả số đầy đủ dù UI hiển thị dạng che. | Trả DTO tối thiểu; tách endpoint có quyền xem đầy đủ. |
| **DOM / thuộc tính HTML** | Giá trị gốc nằm trong \`data-*\`, \`title\`, trường ẩn hoặc cấu trúc dùng cho tooltip. | Không đặt dữ liệu gốc vào DOM của trang chỉ có quyền xem một phần. |
| **Client state / bộ nhớ đệm** | Store, dữ liệu hydrate, cache offline giữ giá trị đầy đủ. | Cấp dữ liệu đúng quyền; giới hạn cache và xóa khi kết thúc ngữ cảnh. |
| **Log / phân tích sự kiện** | Log URL, query, lỗi render, biểu mẫu hay sự kiện click chứa dữ liệu gốc. | Không log PII không cần thiết; lọc, che và kiểm soát công cụ phân tích. |
| **Tìm kiếm / autocomplete** | Gợi ý xuất hiện số hoặc email đầy đủ của người khác. | Kiểm tra quyền từng kết quả và chỉ trả nhãn đã che. |
| **Thông báo / email** | Màn hình khóa hoặc tiêu đề email hiển thị toàn bộ giá trị. | Dùng thông điệp đủ ngữ cảnh nhưng ít dữ liệu; xét môi trường thiết bị công cộng. |
| **Xuất CSV/PDF / in ấn** | Bản xuất lấy thẳng dữ liệu nguồn, không áp dụng chính sách trên màn hình. | Áp dụng chính sách xuất riêng theo vai trò và mục đích; kiểm tra metadata. |
| **Copy / chia sẻ màn hình** | Nút copy lấy giá trị nguyên bản trong khi người dùng chỉ được xem một phần. | Copy đúng giá trị được phép hoặc mở quy trình cấp quyền riêng. |
| **Trợ năng** | Nội dung đọc cho trình đọc màn hình chứa nguyên bản dù văn bản nhìn thấy đã che. | Tương đồng mức dữ liệu giữa nội dung thị giác, nhãn trợ năng và lời đọc. |
| **Công cụ hỗ trợ** | Nhân viên chụp screenshot, gửi transcript hoặc xuất ticket có giá trị nguyên bản. | Quy định hướng dẫn chia sẻ tối thiểu và kiểm soát dữ liệu đi vào ticket. |

Một lỗi dễ bỏ sót là **mask trước mắt người dùng, nhưng có thể lộ toàn bộ qua tính năng “Copy”**. Nếu chủ thể không được phép xem trường gốc trong chức năng đó, lệnh sao chép cũng không được lách qua lớp kiểm soát.

## 9. Rủi ro khi nhiều mảnh thông tin được ghép lại

Masking làm giảm lượng thông tin lộ trong một lượt xem nhưng **không bảo đảm ngăn tái nhận diện**.

### 9.1. Ghép thông tin giữa các màn hình

Giả sử trang danh sách hiển thị:

~~~text
Người A — điện thoại *** 5678
Người A — email m***@e******.org
Người A — khu vực Z, tham gia tuần 42
~~~

Mỗi phần riêng có thể chưa đủ nhận diện. Tuy nhiên, khi gộp tên, khu vực, thời gian hoặc nguồn công khai khác, người xem có thể thu hẹp đáng kể danh tính. Nếu hai màn hình che các đoạn **khác nhau của cùng một giá trị**, việc chắp ghép còn có thể tái tạo nhiều ký tự gốc.

**Biện pháp:** Áp dụng chính sách nhất quán cho cùng dữ liệu ở các kênh; rà soát toàn bộ tập thông tin mà một vai trò có thể thu thập và ghép lại, kể cả qua các lần sử dụng.

### 9.2. Nhìn thấy số cuối vẫn có thể tạo điều kiện cho gian lận

Một số hệ thống hỗ trợ hoặc giao dịch dùng 4 chữ số cuối để phân biệt phương thức. Nếu nhân viên hoặc kẻ tấn công coi bốn chữ số này là **bằng chứng xác minh danh tính**, họ có thể bị đánh lừa. Thông tin hiển thị một phần chỉ nhằm nhận biết mục, không phải yếu tố xác thực đủ mạnh.

**Biện pháp:** Xác thực qua cơ chế độc lập, phù hợp rủi ro; không yêu cầu khách hàng đọc lại thông tin đã hiển thị như chứng minh sở hữu.

### 9.3. Dữ liệu có entropy thấp

Ngày sinh, mã bưu chính, mã phòng ban hoặc số điện thoại trong tập nhỏ có ít khả năng kết hợp. Việc chỉ giữ vài ký tự có thể vẫn làm giá trị gần như duy nhất trong một ngữ cảnh. Quy tắc “giữ 4 ký tự cuối” phải được điều chỉnh theo độ dài, phân bố và mối liên hệ với các trường khác.

## 10. Cân bằng quyền riêng tư, trải nghiệm và khả năng sử dụng

**Thiết kế tốt giúp người dùng hoàn thành tác vụ ngay cả khi dữ liệu đã được che.** Nếu quá ít thông tin dẫn đến nhầm tài khoản, người dùng có thể tìm cách chia sẻ dữ liệu đầy đủ qua kênh kém an toàn.

Các kỹ thuật hỗ trợ:

- Dùng **nhãn mô tả** như “Điện thoại nhận thông báo”, “Thẻ chính”, “Tài khoản nhận lương” nếu tên này được người dùng hoặc nghiệp vụ xác lập hợp lệ.
- Dùng trạng thái **“Đã xác minh”, “Chưa xác minh”**, ngày cập nhật theo độ chi tiết cần thiết hoặc nhãn tổ chức thay cho thêm ký tự nhạy cảm.
- Dùng lời văn **“Kết thúc bằng 5678”** thay vì chuỗi dấu sao khó đọc trên thiết bị trợ năng.
- Giữ cách che thống nhất giữa màn hình và các trường hợp sử dụng tương tự.
- Cân nhắc ẩn phần dữ liệu trên màn hình khóa, bảng điều khiển công cộng, kiosk hoặc màn hình có thể nhìn từ xa.
- Cung cấp luồng chỉnh sửa rõ ràng cho chủ tài khoản, hạn chế việc người dùng phải chia sẻ bí mật cho nhân viên hỗ trợ.

### 10.1. Khả năng tiếp cận

Trình đọc màn hình cần hiểu được cả nội dung và ý nghĩa. Ví dụ, \`Điện thoại kết thúc bằng 5678\` thường dễ hiểu hơn một dãy dấu chấm hoặc \`****5678\`. Tuy nhiên, không đặt phiên bản đầy đủ trong \`aria-label\` khi người dùng chỉ có quyền xem một phần.

Cần kiểm tra cách đọc số theo nhóm, tương phản, hành vi bàn phím, trạng thái nút “Ẩn lại” và kết quả khi phóng to văn bản. Người dùng phải biết đây là **giá trị đang được che**, không phải thông tin bị mất.

## 11. Đưa vào Privacy by Design và vòng đời dữ liệu

Hiển thị một phần nên được xác định từ giai đoạn phân tích yêu cầu, thay vì vá giao diện khi phát hiện rò rỉ.

| Giai đoạn | Câu hỏi thực hành |
|---|---|
| **Xác định mục đích** | Tại sao chức năng này cần cho người xem biết một phần thông tin? Có thể chỉ hiển thị trạng thái không? |
| **Thu thập** | Có cần lưu dữ liệu gốc hay chỉ cần kết quả xác minh, nhóm giá trị hoặc token? |
| **Lưu trữ** | Giá trị gốc được bảo vệ bằng cơ chế phù hợp nào? Ai có quyền đọc hoặc giải mã? |
| **Thiết kế API và UI** | Dữ liệu đã che được tạo ở đâu? Client có bao giờ nhận giá trị đầy đủ khi không có quyền không? |
| **Chia sẻ** | Đối tác, bộ phận hỗ trợ, nhà cung cấp phân tích nhận trường nào và theo giới hạn nào? |
| **Thông báo minh bạch** | Chính sách và giao diện giải thích hợp lý mục đích sử dụng/chia sẻ thông tin cá nhân chưa? |
| **Quyền chủ thể dữ liệu** | Người có quyền có thể xem, cập nhật hoặc yêu cầu xử lý dữ liệu theo quy định; việc che không cản trở quy trình hợp lệ? |
| **Lưu giữ và xóa** | Dữ liệu gốc, token, bản sao, log, ảnh chụp và bản xuất có cùng chính sách thời hạn phù hợp chưa? |
| **Đánh giá tác động quyền riêng tư** | Có kịch bản rủi ro cao như hỗ trợ hàng loạt, truy vấn theo tên, công bố trên nền tảng công cộng hoặc nhóm người dễ bị tổn thương không? |

Biện pháp che khi hiển thị **không làm mất đi nghĩa vụ bảo vệ dữ liệu cá nhân**. Hệ thống vẫn phải có mục đích xử lý rõ ràng, chính sách lưu giữ, phân quyền và khả năng xử lý các yêu cầu hợp lệ của chủ thể dữ liệu.

## 12. Tình huống thực tế: danh sách khách hàng cho bộ phận hỗ trợ

**Bối cảnh hư cấu:** Nhân viên tổng đài cần tìm hồ sơ để xác nhận khách đã đăng ký phương thức liên hệ nào. Trang cũ hiển thị họ tên, email và số điện thoại đầy đủ cho tất cả kết quả tìm kiếm.

### 12.1. Vấn đề

- Một truy vấn trả hàng chục hồ sơ, làm lộ dữ liệu của người **không liên quan đến yêu cầu hiện tại**.
- Ảnh chụp màn hình ticket có thể sao chép email, điện thoại sang nhiều hệ thống.
- Nhân viên có thể nhầm dữ liệu hiển thị với thông tin dùng để xác thực.
- Nếu chỉ dùng CSS che chuỗi, API danh sách vẫn mang thông tin nguyên bản.

### 12.2. Thiết kế đề xuất

1. Tìm kiếm có giới hạn và kiểm soát quyền phù hợp vai trò.
2. Kết quả chỉ gồm mã hồ sơ được phép sử dụng, tên hiển thị theo chính sách, phương thức liên hệ dạng rút gọn và trạng thái.
3. Ví dụ: \`Khách hàng H. — Điện thoại kết thúc bằng 5678 — Email đã xác minh\`.
4. Sau khi chọn đúng hồ sơ và xác minh theo quy trình hỗ trợ, chức năng cần thiết mới được phép gọi API chi tiết; vẫn chỉ trả các trường cần thiết.
5. Không sử dụng 4 số cuối làm xác minh độc lập; ghi nhật ký thao tác xem chi tiết nhưng không log giá trị đầy đủ.
6. Dashboard và file xuất của bộ phận hỗ trợ tuân theo chính sách riêng về trường được thấy và người được truy cập.

**Kết quả mong muốn:** Nhân viên thực hiện được tác vụ nhận biết và hỗ trợ, đồng thời số hồ sơ và lượng thông tin cá nhân bị phơi bày trong mỗi phiên làm việc giảm đáng kể.

### 12.3. Tiêu chí chấp nhận mẫu

| Trường hợp | Kết quả mong đợi |
|---|---|
| Nhân viên xem danh sách | Chỉ nhận dữ liệu che trên mạng/API/DOM; không có giá trị gốc trong payload. |
| Kết quả tìm kiếm không có quyền | Không trả bản ghi hoặc trường vượt quá phạm vi quyền. |
| Dữ liệu ngắn hoặc lỗi định dạng | Không hiển thị nguyên vẹn vì hàm che lấy 4 ký tự cuối. |
| Nhân viên bấm “Xem đầy đủ” khi thiếu quyền | Máy chủ từ chối; không trả dữ liệu gốc. |
| Nhân viên đủ quyền mở chi tiết | Chỉ trả các trường cần thiết, có giới hạn và ghi nhận truy cập. |
| Bấm sao chép, xuất CSV/PDF hoặc mở tooltip | Không tiết lộ trường ngoài quyền xem của chức năng đó. |
| Log lỗi, analytics và ticket tự động | Không vô tình lưu email hoặc điện thoại đầy đủ. |
| Trình đọc màn hình | Đọc thông điệp đã che, không đọc chuỗi gốc. |
| Người dùng chuyển phiên/tài khoản | Không tái sử dụng dữ liệu chi tiết của phiên trước. |

## 13. Bài tập thực hành

### Bài tập 1: Chọn mức hiển thị

Một ứng dụng giao hàng có ba màn hình:

- **A.** Trang lịch sử đơn hàng của khách đã đăng nhập.
- **B.** Danh sách đơn hàng cho nhân viên kho chỉ cần đóng gói.
- **C.** Tin nhắn thông báo tình trạng giao hàng hiển thị trên màn hình khóa.

Với **số điện thoại người nhận, địa chỉ giao hàng và trạng thái xác minh**, hãy xác định màn hình nào cần trường nào; đề xuất cách hiển thị tối thiểu. Cân nhắc quyền, mục đích và khả năng nhìn trộm thông tin.

**Gợi ý tự kiểm:** A có thể cần xem/đổi địa chỉ theo quyền; B chỉ cần các trường cần thiết cho giao việc; C thường chỉ cần nhãn tình trạng đơn hàng. Mức chi tiết cuối cùng phụ thuộc quy trình thực tế và đánh giá tác động.

### Bài tập 2: Tìm lỗi che giấu

Xem đoạn mã minh họa:

~~~tsx
function CustomerRow({ customer }: { customer: { phone: string } }) {
  return (
    <span data-phone={customer.phone}>
      {"••••" + customer.phone.slice(-4)}
    </span>
  );
}
~~~

**Câu hỏi:** Có ít nhất ba rủi ro nào?

**Đáp án tham khảo:**

1. \`customer.phone\` đầy đủ có thể đã được gửi đến client.
2. Thuộc tính \`data-phone\` đặt giá trị gốc vào DOM dù mắt thường chỉ thấy phần che.
3. Nếu dữ liệu quá ngắn, \`slice(-4)\` có thể tiết lộ toàn bộ giá trị.
4. Không thấy bất kỳ bước xác thực/phân quyền nào hoặc chính sách theo người xem trong đoạn mã.
5. Dữ liệu gốc còn có thể đi vào trạng thái client, công cụ phân tích hoặc ảnh chụp debug nếu không kiểm soát.

**Hướng sửa:** Kiểm tra quyền tại máy chủ, trả DTO chứa \`phoneDisplay\` đã che; chỉ render chuỗi được phép và tách API xem đầy đủ theo quyền.

### Bài tập 3: Đánh giá rủi ro từ các mảnh dữ liệu

Một dashboard công khai hiển thị 4 số cuối điện thoại, nhóm tuổi, khu vực cư trú và ngày đăng ký. Hãy giải thích tại sao việc che số điện thoại chưa chắc ngăn tái nhận diện; đề xuất ít nhất ba thay đổi giảm rủi ro (ví dụ bỏ số cuối, gom ngày thành tháng, gom khu vực rộng hơn, chỉ hiển thị thống kê có kiểm soát).

## 14. Checklist trước khi đưa chức năng lên môi trường thật

- [ ] Chỉ rõ mục đích hiển thị và người được phép xem với từng loại dữ liệu.
- [ ] Có chính sách hiển thị tối thiểu theo vai trò, tác vụ và ngữ cảnh.
- [ ] Giá trị đầy đủ không nằm trong phản hồi danh sách khi người xem chỉ có quyền xem một phần.
- [ ] Các giá trị thiếu, ngắn, lỗi định dạng, Unicode và nhiều định dạng quốc tế đã được xử lý.
- [ ] Xem đầy đủ yêu cầu quyền phía máy chủ; xác minh bổ sung khi rủi ro cần.
- [ ] Không dùng ký tự còn hiện làm bằng chứng xác thực duy nhất.
- [ ] Không rò dữ liệu nguyên bản qua DOM, nhãn trợ năng, tooltip, clipboard, log, analytics, cache hoặc thông báo.
- [ ] Đã rà soát cả PDF/CSV, bản in, screenshot, truy vấn tìm kiếm và các lần xuất dữ liệu.
- [ ] Đã thử khả năng ghép nhiều mảnh dữ liệu để suy ra danh tính hoặc thuộc tính nhạy cảm.
- [ ] Có lịch sử truy cập phù hợp, giới hạn lưu giữ, cơ chế xóa và kế hoạch đánh giá lại khi thay đổi chức năng.

## 15. Tổng kết

Hiển thị một phần dữ liệu giúp giảm tiết lộ trên giao diện **khi lượng dữ liệu giữ lại thực sự phù hợp với mục đích và quyền của người xem**. Chính sách masking cần được thực thi **trước khi dữ liệu đến nơi người nhận không có quyền xem đầy đủ**, không chỉ bằng hiệu ứng trình bày. Thiết kế an toàn còn phải xét các trường đi kèm, nguy cơ ghép mảnh, API và luồng xem chi tiết; kết hợp với mã hóa, phân quyền, tối thiểu hóa dữ liệu, minh bạch xử lý, thời hạn lưu giữ và việc thực hiện quyền của chủ thể dữ liệu trong toàn bộ vòng đời.

### Tài liệu định hướng

- **GDPR (EU) 2016/679**, Điều 5 (nguyên tắc xử lý dữ liệu), Điều 25 (bảo vệ dữ liệu theo thiết kế và theo mặc định), Điều 32 (an toàn xử lý). https://eur-lex.europa.eu/eli/reg/2016/679/oj
- **NIST SP 800-122 — Guide to Protecting the Confidentiality of Personally Identifiable Information (PII):** quản lý rủi ro khi xử lý và tiết lộ thông tin định danh cá nhân. https://doi.org/10.6028/NIST.SP.800-122
- **OWASP Cheat Sheet Series — Logging Cheat Sheet:** lưu ý hạn chế đưa dữ liệu nhạy cảm vào log và quản lý dữ liệu ghi nhận. https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html

Đây là tài liệu học tập về thiết kế kỹ thuật. Các giới hạn hiển thị bắt buộc cho ngành thanh toán, bảo hiểm, y tế và các nghĩa vụ dữ liệu cá nhân cụ thể cần được đối chiếu với quy định áp dụng tại thời điểm triển khai.
