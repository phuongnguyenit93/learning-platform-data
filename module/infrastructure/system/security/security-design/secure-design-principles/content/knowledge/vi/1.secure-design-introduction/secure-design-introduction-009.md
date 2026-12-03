# Quan hệ giữa Secure Design và Security Requirements

Trong phát triển phần mềm, **security requirements (yêu cầu bảo mật)** mô tả hệ thống **phải bảo vệ điều gì, trước rủi ro nào và đạt điều kiện nào**. **Secure design (thiết kế an toàn)** biến những yêu cầu đó thành cách tổ chức thành phần, phân quyền, luồng dữ liệu và cơ chế kiểm soát cụ thể. Hai hoạt động gắn bó hai chiều: yêu cầu định hướng thiết kế; khi phân tích kiến trúc và mối đe dọa, nhóm phát triển có thể phát hiện yêu cầu còn thiếu và bổ sung chúng.

Bài học thuộc chương *Nhập môn secure design*, tập trung vào mối quan hệ giữa yêu cầu bảo mật và các nguyên tắc **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống, xác định ranh giới tin cậy** và **giảm bề mặt tấn công**.

## 1. Phân biệt yêu cầu bảo mật với quyết định thiết kế

| Góc nhìn | Security requirements | Secure design |
| --- | --- | --- |
| Câu hỏi trọng tâm | Hệ thống phải bảo vệ tài sản và đáp ứng điều kiện nào? | Hệ thống sẽ được cấu trúc như thế nào để đáp ứng điều kiện đó? |
| Đầu ra | Phát biểu yêu cầu, tiêu chí chấp nhận, mức độ ưu tiên và cách xác minh | Ranh giới tin cậy, kiến trúc, luồng xử lý, chính sách truy cập và lựa chọn kiểm soát |
| Mức trừu tượng | Chủ yếu mô tả **kết quả bảo mật cần đạt** | Mô tả **giải pháp kỹ thuật và sự phối hợp giữa các lớp** |
| Ví dụ | “Người dùng chỉ được đọc hóa đơn thuộc tổ chức mình có quyền truy cập.” | “API xác thực danh tính; dịch vụ kiểm tra quyền trên từng hóa đơn; truy vấn giới hạn theo tổ chức; truy cập bị từ chối theo mặc định.” |
| Bằng chứng | Kiểm thử chấp nhận, kiểm tra hành vi ở điều kiện bình thường và bất thường | Review kiến trúc, mô hình mối đe dọa, kiểm thử tích hợp và kiểm tra cấu hình |

Yêu cầu “hệ thống phải an toàn” quá chung để thiết kế hoặc kiểm thử. Ngược lại, viết ngay “dùng sản phẩm X” là chọn giải pháp khi chưa xác định rõ rủi ro. Một yêu cầu tốt cần nêu **đối tượng**, **điều kiện truy cập**, **hành vi được phép/bị cấm** và **cách kiểm chứng**; thiết kế mới lựa chọn biện pháp tương ứng.

Security requirements có thể là:

- **Yêu cầu chức năng bảo mật:** xác thực người dùng, kiểm tra quyền đối với tài nguyên, ghi nhận sự kiện truy cập nhạy cảm, quản lý phiên.
- **Yêu cầu về thuộc tính bảo mật:** bảo mật dữ liệu khi truyền/lưu trữ, bảo đảm tính toàn vẹn, giảm khả năng lộ thông tin khi xảy ra lỗi, duy trì khả năng kiểm soát và truy vết.
- **Yêu cầu từ bối cảnh kinh doanh và nghĩa vụ áp dụng:** phân tách dữ liệu của khách hàng, giới hạn thời gian lưu giữ, phân quyền người vận hành, đáp ứng chính sách hoặc quy định thực sự áp dụng cho hệ thống.

Một yêu cầu có thể kéo theo nhiều quyết định thiết kế. Đồng thời, một biện pháp thiết kế như phân quyền theo tài nguyên có thể đáp ứng nhiều yêu cầu khác nhau.

## 2. Quan hệ hai chiều trong vòng đời phát triển

```mermaid
flowchart LR
    A["Tài sản, nghiệp vụ và luồng dữ liệu"] --> B["Security requirements có thể kiểm chứng"]
    B --> C["Secure design: ranh giới và kiểm soát"]
    C --> D["Triển khai"]
    D --> E["Kiểm thử, review và bằng chứng"]
    E --> F{"Đã đáp ứng?\nCó rủi ro mới?"}
    F -- "Chưa / có" --> B
    F -- "Đạt" --> G["Vận hành, theo dõi và đánh giá lại"]
```

### Từ yêu cầu đến thiết kế

1. **Xác định tài sản cần bảo vệ:** ví dụ thông tin khách hàng, hóa đơn, khóa truy cập dịch vụ và chức năng quản trị.
2. **Mô tả tác nhân và ranh giới tin cậy:** người dùng bên ngoài, trình duyệt, API, dịch vụ nội bộ, cơ sở dữ liệu, hệ thống bên thứ ba. Dữ liệu đi qua ranh giới nào cần được xác thực và kiểm tra?
3. **Viết yêu cầu có thể xác minh:** ai được làm gì với tài nguyên nào, trong hoàn cảnh nào; điều gì phải xảy ra khi kiểm tra không đạt hoặc hệ thống phụ trợ lỗi?
4. **Chọn cấu trúc và kiểm soát:** nơi thực thi xác thực/ủy quyền, phạm vi quyền của dịch vụ, cách cô lập dữ liệu, cơ chế kiểm soát lỗi, nhật ký và giám sát.
5. **Chứng minh mức đáp ứng:** review thiết kế và thực hiện kiểm thử gồm trường hợp hợp lệ, không hợp lệ, vượt quyền, mất kết nối, cấu hình sai.

### Từ thiết kế quay lại yêu cầu

Khi dựng sơ đồ luồng dữ liệu, nhóm có thể thấy một dịch vụ nền dùng tài khoản có quyền đọc mọi tổ chức, hoặc một webhook nhận dữ liệu từ bên ngoài chưa được xác thực. Đây là phát hiện kiến trúc làm lộ **yêu cầu mới**: chẳng hạn giới hạn quyền tài khoản dịch vụ, xác minh nguồn webhook hoặc kiểm soát hành động khi không xác minh được. Cập nhật yêu cầu cùng lý do và tiêu chí kiểm thử trước khi chốt thiết kế.

Mô hình mối đe dọa (*threat modeling*) hỗ trợ cả hai chiều: giúp nhận biết đường tấn công khả dĩ, đánh giá tác động, đặt ưu tiên và kiểm tra xem thiết kế hiện tại đã có lớp bảo vệ thích hợp hay chưa.

## 3. Chuyển nguyên tắc secure design thành yêu cầu có thể kiểm thử

| Nguyên tắc | Ví dụ security requirement | Hướng triển khai trong thiết kế |
| --- | --- | --- |
| **Đặc quyền tối thiểu** | “Tài khoản dịch vụ xử lý hóa đơn chỉ được đọc/ghi dữ liệu cần cho tác vụ của nó.” | Tách danh tính dịch vụ, cấp quyền theo tác vụ, bỏ quyền quản trị không cần thiết. |
| **Mặc định an toàn** | “Tài nguyên mới không được truy cập từ bên ngoài trước khi chủ sở hữu cấp quyền.” | Quyền mặc định là từ chối; cấu hình triển khai không tự mở cổng hoặc API quản trị. |
| **Phòng vệ chiều sâu** | “Truy cập trái phép dữ liệu của tổ chức khác phải bị chặn ngay cả khi một lớp kiểm tra bị bỏ sót.” | Kiểm tra quyền ở tầng nghiệp vụ, giới hạn truy vấn theo tổ chức và áp dụng bảo vệ tại tầng dữ liệu khi phù hợp. |
| **Xử lý lỗi an toàn** | “Khi không xác minh được danh tính hoặc quyền, hệ thống không được cho phép thao tác nhạy cảm.” | Từ chối thao tác; trả lỗi phù hợp; ghi nhận nguyên nhân nội bộ mà không tiết lộ bí mật cho người gọi. |
| **Ranh giới tin cậy** | “Dữ liệu từ trình duyệt và webhook bên ngoài phải được kiểm tra trước khi sử dụng để quyết định quyền truy cập.” | Không tin cậy ID, vai trò hoặc tenant do client tự gửi; xác minh chữ ký/phiên và ràng buộc với ngữ cảnh đã xác thực. |
| **Giảm bề mặt tấn công** | “Giao diện quản trị không được công khai cho đối tượng không được phép.” | Giới hạn cổng, tuyến API, phương thức HTTP và môi trường truy cập; tắt tính năng không sử dụng. |

**Lưu ý:** tên nguyên tắc không tự nó là tiêu chí chấp nhận. Cần chuyển thành hành vi quan sát được. Ví dụ “áp dụng least privilege” phải được cụ thể hóa thành danh sách quyền được cấp, quyền bị từ chối và tình huống kiểm thử tương ứng.

## 4. Ví dụ xuyên suốt: API xem hóa đơn của nhiều tổ chức

### 4.1. Bối cảnh và ranh giới tin cậy

Giả sử một ứng dụng SaaS phục vụ nhiều tổ chức (*tenant*). Người dùng gửi yêu cầu `GET /invoices/{id}` qua trình duyệt. Dịch vụ ứng dụng truy vấn cơ sở dữ liệu hóa đơn. Kẻ tấn công đã đăng nhập vào tổ chức A có thể thử thay `id` để đọc hóa đơn của tổ chức B; kiểu lỗi này thường xuất hiện khi hệ thống **chỉ xác thực người gọi mà không kiểm tra quyền trên đối tượng**.

```mermaid
flowchart LR
    U["Trình duyệt (không tin cậy)"] -->|"HTTPS + phiên"| API["API / dịch vụ ứng dụng"]
    API -->|"Truy vấn có điều kiện theo tenant"| DB[("Kho hóa đơn")]
    ID["Nguồn danh tính được xác minh"] -->|"Danh tính / quyền đáng tin cậy"| API
```

Ranh giới chính nằm giữa trình duyệt và dịch vụ, giữa danh tính do hệ thống xác minh và dữ liệu do người dùng tự cung cấp, cũng như giữa quyền đọc của ứng dụng và dữ liệu của nhiều tổ chức trong cơ sở dữ liệu.

### 4.2. Yêu cầu, quyết định thiết kế và bằng chứng

| Mã | Yêu cầu bảo mật | Quyết định thiết kế | Kiểm chứng |
| --- | --- | --- | --- |
| SR-01 | Chỉ người dùng có quyền xem hóa đơn của **đúng tổ chức** mới được nhận nội dung hóa đơn. | Lấy danh tính/tenant từ phiên đã xác minh; kiểm tra quyền trên từng tài nguyên; ràng buộc truy vấn với tenant. | Người dùng A không thể đọc hóa đơn B dù biết ID; người có quyền hợp lệ đọc được hóa đơn của mình. |
| SR-02 | Khi thiếu phiên, phiên sai hoặc không xác minh được quyền, API không được trả về dữ liệu hóa đơn. | **Deny by default**; dừng luồng xử lý khi xác thực/ủy quyền thất bại; không tự cấp quyền lúc dịch vụ kiểm tra bị lỗi. | Thử phiên hết hạn, không có phiên, dịch vụ xác thực gián đoạn; không trường hợp nào lộ dữ liệu. |
| SR-03 | Tài khoản truy cập cơ sở dữ liệu của dịch vụ chỉ có quyền cần thiết. | Tài khoản dịch vụ riêng, giới hạn thao tác và phạm vi truy cập phù hợp kiến trúc. | Kiểm tra quyền được cấp; thao tác ngoài nhiệm vụ bị từ chối. |
| SR-04 | Sự kiện truy cập bị từ chối phải hỗ trợ điều tra mà không lộ bí mật hoặc nội dung hóa đơn. | Nhật ký gồm mã yêu cầu, danh tính đã xác minh (nếu có), quyết định và lý do ở mức phù hợp; lọc dữ liệu nhạy cảm. | Kiểm tra sự kiện có thể tra cứu và không chứa token, khóa hay nội dung hóa đơn. |

Các mã SR chỉ dùng để minh họa cách truy vết; trong dự án thực tế, mã và tiêu chí cần được thống nhất trong bộ yêu cầu.

### 4.3. Minh họa kiểm soát ở tầng nghiệp vụ

```ts
// Mã giả TypeScript để minh họa luồng quyết định, không phải thư viện hoàn chỉnh.
async function viewInvoice(request: Request, invoiceId: string) {
  const principal = await requireVerifiedIdentity(request);
  // tenantId phải đến từ danh tính đã xác minh, không lấy từ header tự khai.
  const invoice = await invoices.findWithinTenant(
    invoiceId,
    principal.tenantId
  );

  if (!invoice) {
    throw notFound();
  }

  if (!canReadInvoice(principal, invoice)) {
    throw accessDenied();
  }

  return toAllowedInvoiceFields(invoice);
}
```

Trong ví dụ này, **xác thực** trả lời “người gọi là ai?”, còn **ủy quyền** trả lời “người này có quyền xem hóa đơn cụ thể hay không?”. Việc ẩn nút “Xem” trên giao diện chỉ hỗ trợ trải nghiệm, không thay thế kiểm tra ở máy chủ. Truy vấn theo tenant bổ sung một lớp hạn chế dữ liệu, nhưng vẫn phải đánh giá đầy đủ quyền vai trò và quyền trên đối tượng. Phản hồi `403` hoặc `404` cho đối tượng không được phép phụ thuộc vào chính sách tránh tiết lộ sự tồn tại của tài nguyên; dù chọn cách nào, nội dung hóa đơn phải được bảo vệ.

### 4.4. Các trường hợp kiểm thử quan trọng

| Tình huống | Kết quả kỳ vọng |
| --- | --- |
| Người dùng có quyền xem hóa đơn của tổ chức mình | Trả về đúng những trường dữ liệu được phép. |
| Người dùng tổ chức A thay ID bằng hóa đơn của B | Không trả về dữ liệu hoặc thông tin nhạy cảm của B. |
| Không có phiên, phiên hết hạn hoặc danh tính không hợp lệ | Từ chối; không truy vấn và trả dữ liệu theo danh tính không đáng tin cậy. |
| Dịch vụ kiểm tra quyền xảy ra lỗi | Không coi lỗi là “cho phép”; trả lỗi kiểm soát được và ghi nhận để xử lý. |
| Tài khoản dịch vụ thử thao tác ngoài quyền | Bị từ chối ở tầng áp dụng quyền tương ứng. |

Kiểm thử đường đi hợp lệ rất cần thiết, nhưng **kiểm thử vượt quyền và lỗi phụ thuộc** mới làm rõ liệu nguyên tắc “mặc định từ chối” có thật sự được giữ khi điều kiện bất thường xuất hiện.

## 5. Ghi yêu cầu sao cho dẫn đến quyết định kiến trúc đúng

Một phát biểu hữu ích nên làm rõ:

1. **Ai** là chủ thể: người dùng, quản trị viên, tài khoản dịch vụ hay bên thứ ba?
2. **Tài sản và hành động** nào được bảo vệ: đọc, thay đổi, xóa, phê duyệt hay xuất dữ liệu?
3. **Điều kiện** nào cho phép: danh tính, tổ chức, vai trò, quyền trên đối tượng, trạng thái giao dịch?
4. **Điều kiện bị từ chối và khi xảy ra lỗi**: thiếu quyền, dữ liệu không hợp lệ, dịch vụ phụ thuộc không sẵn sàng?
5. **Bằng chứng chấp nhận** nào chứng minh hệ thống đáp ứng: kịch bản kiểm thử, cấu hình được rà soát, log phù hợp?

Ví dụ:

> **Chưa rõ:** “Phải bảo mật API hóa đơn.”  
> **Có thể kiểm chứng:** “Với mọi yêu cầu đọc hóa đơn, dịch vụ chỉ trả dữ liệu khi danh tính đã được xác minh và người gọi có quyền đọc hóa đơn thuộc tổ chức được phép. Mọi yêu cầu thiếu một trong hai điều kiện, kể cả khi dịch vụ kiểm tra gặp lỗi, không được trả nội dung hóa đơn.”

Phát biểu thứ hai định hướng trực tiếp nơi đặt kiểm tra, cách xử lý khi lỗi, dữ liệu nào phải bảo vệ và các ca kiểm thử cần có.

## 6. Truy vết yêu cầu đến thiết kế và kiểm thử

Trong dự án thực tế, nên lập **ma trận truy vết** để tránh tình trạng có yêu cầu nhưng không có cơ chế thực hiện, hoặc có cơ chế bảo mật phức tạp nhưng không rõ rủi ro nào cần giải quyết.

| Yêu cầu | Rủi ro được giảm | Thành phần/kiểm soát | Bằng chứng | Người phụ trách |
| --- | --- | --- | --- | --- |
| SR-01 | Đọc chéo dữ liệu giữa các tổ chức | Chính sách quyền theo hóa đơn; truy vấn theo tenant | Test truy cập chéo, review API | Nhóm backend |
| SR-02 | Lộ dữ liệu khi xác thực/kiểm tra quyền lỗi | Từ chối mặc định và kiểm soát lỗi | Test phiên lỗi, lỗi dịch vụ phụ thuộc | Nhóm backend + QA |
| SR-03 | Tài khoản dịch vụ có thể truy cập quá phạm vi | Quyền tài khoản dịch vụ giới hạn | Review phân quyền và test vượt quyền | Nhóm nền tảng |
| SR-04 | Thiếu dấu vết hoặc log chứa dữ liệu nhạy cảm | Chuẩn log sự kiện bảo mật và lọc dữ liệu | Kiểm tra mẫu log, kiểm thử tích hợp | Nhóm backend + vận hành |

Ma trận này nên được cập nhật khi đổi API, mô hình dữ liệu, vai trò, quy tắc nghiệp vụ hoặc kiến trúc. Một yêu cầu chưa có thiết kế và bằng chứng là **khoảng trống triển khai**; một thay đổi kiến trúc làm xuất hiện tài sản hoặc ranh giới mới là tín hiệu để **đánh giá lại yêu cầu**.

Khi hai yêu cầu xung đột, chẳng hạn giảm thiểu dữ liệu ghi log với nhu cầu điều tra sự cố, nhóm cần nêu rõ đánh đổi: ghi đủ thông tin về quyết định truy cập nhưng tránh lưu token và dữ liệu nội dung. Nếu còn rủi ro không xử lý được bằng thiết kế hiện tại, cần ghi nhận, đánh giá và chuyển tới người có thẩm quyền chấp nhận rủi ro theo quy trình dự án.

## 7. Các nhầm lẫn thường gặp

- **Đồng nhất đăng nhập với an toàn:** xác thực thành công không đồng nghĩa có quyền trên mọi tài nguyên. Kiểm tra quyền cần xét đối tượng và ngữ cảnh.
- **Xem lớp mạng hoặc UI là lớp bảo vệ duy nhất:** API vẫn phải tự kiểm tra quyền, kể cả khi gateway đã xác thực hoặc giao diện đã ẩn chức năng.
- **Tin tưởng dữ liệu do client tự khai:** ID tổ chức, vai trò hay cờ “isAdmin” trong request không phải bằng chứng ủy quyền.
- **Cho phép truy cập khi xảy ra lỗi:** lỗi đọc chính sách, cache quyền hoặc dịch vụ danh tính không được chuyển thành quyết định “allow”.
- **Viết yêu cầu không đo được:** “bảo vệ tốt”, “dùng mã hóa mạnh” cần được cụ thể hóa theo tài sản, hoàn cảnh và cách xác minh.
- **Có yêu cầu nhưng thiếu truy vết:** không biết kiểm soát nằm ở đâu thì khó review, kiểm thử hồi quy và đánh giá tác động khi thay đổi.

## 8. Bài tập áp dụng

**Tình huống:** Một hệ thống cho phép nhân viên tải tệp lên kho tài liệu của phòng ban. Mỗi phòng ban có tài liệu riêng; một số tệp được chia sẻ có kiểm soát cho phòng ban khác.

Hãy thực hiện ba việc:

1. Viết hai security requirements có thể kiểm chứng: một yêu cầu về **đọc/tải tệp**, một yêu cầu về **xử lý tệp tải lên**.
2. Chỉ ra ít nhất hai ranh giới tin cậy và quyết định thiết kế phù hợp cho mỗi yêu cầu.
3. Đề xuất ít nhất một trường hợp kiểm thử **bị từ chối** và một trường hợp **xử lý lỗi** cho mỗi yêu cầu.

**Gợi ý đối chiếu:**

- Với tải tệp, có thể yêu cầu chỉ thành viên phòng ban hoặc người được chia sẻ hợp lệ mới đọc được. Thiết kế cần kiểm tra quyền trên **tệp cụ thể** tại dịch vụ, giới hạn quyền truy cập kho lưu trữ và không dựa vào việc người dùng biết đường dẫn.
- Với tải lên, có thể yêu cầu kiểm tra quyền ghi, giới hạn loại và kích thước tệp theo chính sách, lưu tệp ở vùng chưa công khai trước khi hoàn tất kiểm tra. Tệp không đạt hoặc kiểm tra lỗi không được tự chuyển sang trạng thái công khai.
- Thử truy cập bằng đường dẫn của phòng ban khác, giả mạo quyền trong request, tệp vượt giới hạn, tệp không hợp lệ và tình huống dịch vụ kiểm tra tệp ngừng hoạt động.

## Ghi nhớ

**Security requirements** xác định kết quả bảo mật và điều kiện chấp nhận; **secure design** biến chúng thành kiến trúc và kiểm soát có thể kiểm tra. Mối liên hệ phải được giữ xuyên suốt từ phân tích tài sản, ranh giới tin cậy và mối đe dọa đến triển khai, kiểm thử và vận hành. Một thiết kế an toàn có cơ sở khi trả lời được ba câu hỏi: **yêu cầu nào dẫn đến quyết định này, rủi ro nào được giảm và bằng chứng nào chứng minh nó hoạt động?**
