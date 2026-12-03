# Ranh giới của module Secure Design Principles

> **Chương:** Nhập môn secure design  
> **Phạm vi:** Module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES` giúp người học vận dụng các nguyên tắc thiết kế an toàn, xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc **trước khi triển khai**.

## 1. Vì sao cần xác định ranh giới của module?

Một hệ thống có thể dùng thư viện mã hóa tốt, triển khai trên hạ tầng hiện đại và vẫn không an toàn nếu kiến trúc cho phép một dịch vụ đọc dữ liệu không thuộc quyền của nó. Ngược lại, một quyết định thiết kế tốt cần được hiện thực, kiểm thử và giám sát đúng mới phát huy hiệu quả. Vì vậy, cần phân biệt **thiết kế an toàn** với toàn bộ hoạt động **xây dựng và vận hành hệ thống an toàn**.

Trong module này, *secure design* là quá trình lựa chọn cấu trúc hệ thống, trách nhiệm của thành phần, đường đi của dữ liệu, quyền truy cập và hành vi khi có lỗi sao cho rủi ro được hạn chế ngay từ bản thiết kế. Trọng tâm không phải ghi nhớ khẩu hiệu mà là trả lời được: **“Quyết định kiến trúc này bảo vệ tài sản gì, trước rủi ro nào, và bằng cơ chế nào?”**

Sau bài học, người học có thể:

1. Phân biệt nội dung **thuộc phạm vi module** với công việc ở các giai đoạn lập trình, kiểm thử, ứng cứu và tuân thủ.
2. Chỉ ra những **ranh giới tin cậy** cần đánh giá trong một luồng xử lý cụ thể.
3. Gắn các nguyên tắc đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi an toàn với quyết định thiết kế có thể kiểm chứng.
4. Mô tả một đầu ra thiết kế có thể bàn giao cho nhóm triển khai và nhóm kiểm thử.

Hai loại “ranh giới” trong bài cần được phân biệt:

- **Ranh giới phạm vi học:** Module sẽ phân tích và quyết định vấn đề nào; vấn đề nào thuộc các công việc chuyên sâu khác.
- **Ranh giới tin cậy (trust boundary):** Nơi dữ liệu, lệnh hoặc danh tính đi từ một vùng có mức độ tin cậy hay quyền hạn này sang vùng khác. Vượt qua ranh giới đòi hỏi xác thực, kiểm tra quyền hoặc kiểm tra dữ liệu phù hợp.

Ranh giới phạm vi giúp học đúng mục tiêu; ranh giới tin cậy giúp thiết kế đúng vị trí cần bảo vệ.

## 2. Những nội dung thuộc phạm vi Secure Design Principles

Module tập trung vào **lập luận kiến trúc**, lý do chọn một biện pháp bảo vệ và hậu quả khi biện pháp đó không hoạt động. Mỗi nguyên tắc phải dẫn đến một quyết định cụ thể:

| Nội dung trọng tâm | Câu hỏi thiết kế cần trả lời | Ví dụ quyết định |
|---|---|---|
| **Đặc quyền tối thiểu (least privilege)** | Thành phần cần những quyền nào để thực hiện đúng chức năng? | Worker xử lý ảnh chỉ được đọc vùng ảnh chờ xử lý và ghi kết quả, không được xóa toàn bộ kho dữ liệu. |
| **Mặc định an toàn (secure defaults / default deny)** | Khi chưa cấu hình, chưa cấp quyền hoặc thiếu thông tin, hệ thống có đang cho phép quá rộng không? | Tài nguyên mới tạo ở chế độ riêng tư; chỉ chủ sở hữu hoặc người được cấp quyền mới truy cập. |
| **Phòng vệ chiều sâu (defense in depth)** | Nếu một lớp kiểm soát bị vượt qua, lớp độc lập nào còn giảm được thiệt hại? | Kiểm tra quyền ở API, giới hạn quyền dịch vụ đến kho dữ liệu và giới hạn phạm vi truy cập của phiên tải xuống. |
| **Xử lý lỗi an toàn (fail securely)** | Khi kiểm tra quyền, xác thực phụ thuộc hoặc kiểm tra an toàn bị lỗi, hệ thống chuyển sang trạng thái gì? | Dịch vụ quét tệp không phản hồi thì tệp tiếp tục bị cách ly, không được tự động công khai. |
| **Ranh giới tin cậy** | Ai đưa dữ liệu/lệnh vào vùng mới, dữ liệu đó đã được kiểm tra tại điểm chuyển giao chưa? | API coi tệp và các trường metadata do người dùng gửi là không đáng tin, kể cả khi giao diện đã kiểm tra. |
| **Giảm bề mặt tấn công (attack surface reduction)** | Có thể loại bỏ cổng, quyền, API, định dạng dữ liệu hay đường truy cập nào không cần thiết? | Không xuất bản cổng quản trị và không cho dịch vụ xử lý tệp truy cập Internet nếu không cần. |
| **Đánh giá quyết định kiến trúc** | Giải pháp chọn để lại rủi ro nào và cần chứng minh điều gì trước khi phát hành? | Ghi lại phương án, đánh đổi, cách kiểm tra phân quyền, kịch bản lỗi và người chịu trách nhiệm phê duyệt. |

Một nguyên tắc không chỉ hiện diện khi tài liệu nhắc đến tên của nó. Chẳng hạn, viết “áp dụng least privilege” chưa đủ; thiết kế cần cho biết **chủ thể nào** được thực hiện **thao tác gì** trên **tài nguyên nào**, dưới **điều kiện nào** và **ai cấp/thu hồi quyền**.

Các nội dung này áp dụng ở nhiều tầng: giao tiếp người dùng–API, trao đổi giữa các dịch vụ, quyền truy cập dữ liệu, tích hợp bên thứ ba, tác vụ nền và giao diện quản trị. Chúng cũng áp dụng khi thiết kế mới hoặc thay đổi kiến trúc có sẵn.

## 3. Những nội dung nằm cạnh phạm vi nhưng không được giải quyết trọn vẹn

Secure design cần phối hợp với các chuyên môn bảo mật khác, song không thay thế chúng:

| Lĩnh vực liên quan | Module này sử dụng ở mức nào? | Việc cần làm ở giai đoạn hoặc module chuyên sâu khác |
|---|---|---|
| **Threat modeling** | Nêu tài sản cần bảo vệ, luồng dữ liệu, ranh giới tin cậy và các tình huống lạm dụng có ý nghĩa để đánh giá thiết kế. | Thực hiện quy trình phân tích mối đe dọa toàn diện, định lượng/phân hạng rủi ro với phương pháp phù hợp. |
| **Lập trình an toàn** | Đưa ra ràng buộc thiết kế như kiểm tra quyền tại máy chủ, giới hạn dữ liệu đầu vào và không làm lộ thông tin qua lỗi. | Viết mã cụ thể, chọn API thư viện, xử lý lỗi theo ngôn ngữ, rà soát pull request và sửa lỗi triển khai. |
| **IAM, mật mã và giao thức** | Quyết định vị trí cần xác thực, ủy quyền, bảo vệ dữ liệu và quản lý khóa theo vai trò. | Thiết kế chi tiết giao thức, lựa chọn thuật toán, cấu hình IdP/KMS, xoay vòng khóa và quản trị chứng chỉ. |
| **Kiểm thử bảo mật** | Xác định các bất biến bảo mật và trường hợp cần kiểm chứng từ quyết định thiết kế. | Chạy SAST/DAST, kiểm thử thâm nhập, fuzzing, kiểm thử tích hợp và đánh giá kết quả thực tế. |
| **Vận hành/ứng cứu** | Dự kiến hành vi khi phụ thuộc lỗi, nhu cầu ghi nhận sự kiện và khả năng cô lập thành phần. | Thiết lập giám sát, cảnh báo, sao lưu, quy trình ứng cứu, vá lỗi, xử lý sự cố và diễn tập. |
| **Tuân thủ/kiểm toán** | Cung cấp lý do thiết kế, quyết định và bằng chứng cần chuẩn bị. | Chứng minh đáp ứng đầy đủ yêu cầu pháp lý, chính sách nội bộ hoặc bộ tiêu chuẩn cụ thể. |

Ví dụ: Module yêu cầu dữ liệu nhạy cảm **được bảo vệ khi truyền và lưu trữ**, đồng thời xác định rõ thành phần nào có quyền giải mã. Bài học về mật mã sẽ xử lý chi tiết thuật toán, chế độ hoạt động, vòng đời khóa và cấu hình thư viện. Tương tự, thiết kế có thể yêu cầu mỗi lần đọc hồ sơ phải kiểm tra quyền theo đối tượng; kiểm thử sẽ xác nhận rằng mã triển khai thật sự từ chối truy cập chéo giữa các tài khoản.

Không nên hiểu ranh giới này là các mảng hoạt động độc lập. Đầu ra của secure design là **đầu vào kiểm chứng được** cho lập trình, kiểm thử và vận hành; phát hiện trong các giai đoạn sau phải phản hồi để sửa quyết định kiến trúc khi cần.

## 4. Đối tượng, mức độ trừu tượng và câu hỏi đầu vào

Module phù hợp với kỹ sư phần mềm, kiến trúc sư, kỹ sư nền tảng, người thiết kế API và thành viên tham gia review kỹ thuật. Người học cần hiểu cơ bản về client/server, API, cơ sở dữ liệu, danh tính, quyền truy cập và luồng dữ liệu.

Đơn vị phân tích là **quyết định thiết kế**, không phải một dòng mã hay một sản phẩm bảo mật riêng lẻ. Một quyết định có thể được biểu diễn bằng sơ đồ, bảng quyền, mô tả luồng nghiệp vụ, ràng buộc bảo mật hoặc bản ghi quyết định kiến trúc (ADR).

Trước khi đánh giá một thiết kế, hãy xác nhận tối thiểu:

1. **Tài sản:** Dữ liệu, chức năng, bí mật hoặc trạng thái nghiệp vụ nào cần bảo vệ? Ai sở hữu chúng?
2. **Chủ thể và vùng:** Ai/cái gì yêu cầu thao tác: người dùng, quản trị viên, dịch vụ nội bộ, nhà cung cấp bên ngoài? Mỗi bên đang được tin cậy đến mức nào?
3. **Luồng dữ liệu:** Dữ liệu và lệnh đi qua những thành phần nào; nơi nào thay đổi quyền hạn hoặc giả định tin cậy?
4. **Ràng buộc:** Hệ thống cần hỗ trợ nhu cầu nghiệp vụ, độ trễ, độ sẵn sàng và giới hạn nguồn lực nào?
5. **Trạng thái lỗi:** Khi kiểm soát an toàn hoặc phụ thuộc bị lỗi, quyền truy cập và dữ liệu đang ở trạng thái nào?

Không có các thông tin này, nhận xét kiểu “dùng thêm firewall” hoặc “bật mã hóa” dễ trở thành một biện pháp không gắn với rủi ro cụ thể.

## 5. Ví dụ xuyên suốt: thiết kế dịch vụ tải tệp lên và chia sẻ

Giả sử một ứng dụng cho phép người dùng tải lên tệp, một worker xử lý tệp trong nền và người được cấp quyền có thể tải tệp đã được chấp nhận. Đây là ví dụ **cấp thiết kế** để xác định ranh giới và quyết định chính; nó không phải hướng dẫn lập trình một hệ thống lưu trữ tệp hoàn chỉnh.

```mermaid
flowchart LR
    subgraph UZ["Vùng bên ngoài, không tin cậy"]
        U["Người dùng / trình duyệt"]
    end
    subgraph SZ["Vùng dịch vụ ứng dụng"]
        A["Upload API"]
        W["Worker kiểm tra tệp"]
        D["Download API"]
    end
    subgraph DZ["Vùng lưu trữ riêng"]
        Q[("Kho cách ly")]
        P[("Kho tệp được chấp nhận")]
    end
    U -->|"Yêu cầu, token, tệp"| A
    A -->|"Ghi tệp chờ kiểm tra"| Q
    Q -->|"Lấy tệp xử lý"| W
    W -->|"Chỉ chuyển khi đạt chính sách"| P
    U -->|"Yêu cầu tải"| D
    D -->|"Đọc theo quyền đối tượng"| P
```

Sơ đồ phân vùng theo **mức độ tin cậy và quyền**, không khẳng định rằng chỉ cần đặt các thành phần trong mạng nội bộ thì mọi giao tiếp giữa chúng đều an toàn. Dữ liệu đầu vào vẫn phải được kiểm tra; mỗi dịch vụ vẫn cần danh tính và quyền riêng.

### Xác định các điểm vượt ranh giới

| Điểm chuyển giao | Rủi ro cần xét | Quyết định trong phạm vi module |
|---|---|---|
| Trình duyệt → Upload API | Giả mạo yêu cầu, tải tệp vượt giới hạn hoặc cung cấp metadata sai. | Xác thực, kiểm tra quyền tạo tệp theo ngữ cảnh, giới hạn dung lượng/định dạng, ràng buộc dữ liệu đầu vào tại máy chủ. |
| Upload API → kho cách ly | Một tài khoản hoặc dịch vụ có quyền ghi/đọc rộng hơn yêu cầu. | Cấp danh tính dịch vụ với quyền ghi tối thiểu, tách vùng cách ly khỏi vùng phát hành. |
| Kho cách ly → worker | Tệp không đáng tin được trình phân tích hoặc thư viện xử lý. | Cô lập worker, giới hạn tài nguyên, hạn chế quyền filesystem/mạng, giữ trạng thái tệp chưa được chấp nhận khi xử lý lỗi. |
| Worker → kho phát hành | Tệp chưa được kiểm tra hoặc trạng thái kiểm tra bị giả mạo. | Chỉ thành phần được phép mới chuyển trạng thái; kiểm tra điều kiện chấp nhận trước khi phát hành. |
| Người dùng → Download API → kho phát hành | Đọc tệp của người khác, đoán ID hoặc lợi dụng URL tải có thời hạn quá dài. | Kiểm tra quyền trên **từng đối tượng** tại phía máy chủ, kho mặc định riêng tư và giới hạn hiệu lực/đối tượng của quyền tải. |

Từ bảng này, bốn quyết định thiết kế nổi bật là:

**Đặc quyền tối thiểu:** Upload API không cần quyền đọc mọi tệp đã phát hành; worker không cần quyền quản trị người dùng; Download API không cần quyền xóa kho. Một danh tính dịch vụ có quyền quản trị toàn bộ kho sẽ làm tăng mức thiệt hại khi bị chiếm quyền.

**Mặc định an toàn:** Tệp mới ở trạng thái `PENDING` và chỉ được truy cập bởi các thành phần xử lý được cấp quyền. Người dùng phải được kiểm tra quyền tải dù biết chính xác mã định danh tệp. Quyền công khai hoặc chia sẻ phải là hành động được cho phép rõ ràng, không phải mặc định ngầm.

**Phòng vệ chiều sâu:** Xác thực tại cổng API không thay thế kiểm tra quyền theo tệp; kiểm tra quyền theo tệp không thay thế giới hạn quyền truy cập kho. Các kiểm soát nên giảm rủi ro ở các vị trí khác nhau, tránh chỉ lặp lại cùng một giả định.

**Xử lý lỗi an toàn:** Nếu worker quét tệp bị quá thời gian, lỗi hoặc nhận kết quả không xác định, hệ thống giữ tệp ở vùng cách ly để thử lại hoặc xử lý thủ công. Không được tự động đánh dấu tệp là an toàn chỉ vì quá trình kiểm tra bị gián đoạn. Cần thiết kế trạng thái lỗi có thể theo dõi để tránh việc “an toàn” biến thành tình trạng kẹt vô thời hạn mà không có cảnh báo.

Một bất biến có thể chuyển sang yêu cầu triển khai/kiểm thử là:

```text
Chỉ trả nội dung tệp khi:
  người yêu cầu đã được xác thực
  AND được phép đọc đúng tệp đó
  AND tệp đang ở trạng thái được phép phát hành.

Nếu thiếu một điều kiện hoặc không xác định được kết quả:
  từ chối cung cấp nội dung;
  trả thông báo lỗi thích hợp, không tiết lộ dữ liệu nhạy cảm;
  ghi nhận sự kiện phù hợp để điều tra khi cần.
```

Quy tắc này không khẳng định “được quét sạch” đồng nghĩa với tuyệt đối vô hại. Thiết kế còn cần xét giới hạn loại tệp, cách trình duyệt hiển thị nội dung, đường dẫn tải, thời gian lưu trữ và các rủi ro phù hợp với nghiệp vụ.

### Khi nào ví dụ đã vượt ra ngoài module?

Viết thuật toán kiểm tra chữ ký tệp, cấu hình quyền cụ thể của một nhà cung cấp cloud, lựa chọn sản phẩm chống mã độc hoặc tạo bộ kiểm thử khai thác API là công việc triển khai/chuyên sâu. Trong phạm vi bài này, người học cần **nêu đúng yêu cầu, điểm đặt kiểm soát, quyền tối thiểu, trường hợp lỗi và cách chứng minh yêu cầu được đáp ứng**.

## 6. Cách đánh giá một quyết định kiến trúc trong phạm vi module

Quy trình gọn cho một buổi review thiết kế:

1. **Mô tả quyết định:** Thành phần nào, luồng nào hoặc quyền nào đang được thêm/thay đổi? Điều gì xảy ra nếu chọn phương án hiện tại?
2. **Xác định tài sản và ranh giới:** Chỉ ra tài sản cần bảo vệ và các chỗ dữ liệu/lệnh chuyển từ bên ít tin cậy sang bên có quyền cao hơn.
3. **Xét tình huống lạm dụng và lỗi:** Điều gì xảy ra khi người dùng vượt quyền, dịch vụ bị chiếm quyền, đầu vào sai hoặc phụ thuộc không đáp ứng?
4. **Áp dụng nguyên tắc:** Có thể giảm quyền, tắt mặc định, cô lập thành phần, loại bỏ giao diện không cần hoặc bổ sung lớp kiểm soát độc lập nào?
5. **So sánh phương án:** Đánh giá tác động lên bảo mật, khả năng sử dụng, độ sẵn sàng, độ phức tạp, chi phí và khả năng vận hành; ghi rõ rủi ro còn lại.
6. **Chốt tiêu chí kiểm chứng:** Ghi các bất biến, hành vi khi lỗi và bằng chứng mà triển khai/kiểm thử cần cung cấp; xác định người sở hữu quyết định.

Ví dụ bản ghi quyết định rút gọn:

| Mục | Nội dung |
|---|---|
| Bối cảnh | Người dùng tải lên tệp; kết quả kiểm tra tệp đến bất đồng bộ. |
| Tài sản | Nội dung tệp của người dùng, quyền truy cập chéo tài khoản, trạng thái phát hành tệp. |
| Rủi ro | Tệp chưa kiểm tra có thể được tải xuống; một dịch vụ bị xâm nhập có thể đọc toàn bộ tệp. |
| Phương án A | Ghi thẳng vào kho chia sẻ, cố gắng kiểm tra sau. |
| Phương án B (chọn) | Ghi vào kho cách ly riêng; chỉ phát hành khi đủ điều kiện; dịch vụ được cấp quyền theo nhiệm vụ. |
| Đánh đổi | Có thêm độ trễ, trạng thái chờ và công việc xử lý khi worker lỗi. |
| Bất biến | Tệp `PENDING` hoặc `REJECTED` không thể được tải qua đường phát hành. |
| Bằng chứng cần có | Kiểm thử từ chối tải trước khi chấp nhận; kiểm tra quyền trên từng tệp; xác minh phạm vi quyền dịch vụ; thử kịch bản worker lỗi. |
| Rủi ro còn lại | Bộ kiểm tra tệp không phát hiện mọi nội dung nguy hại; cần thêm biện pháp theo loại tệp và cách sử dụng. |

Việc ghi quyết định theo mẫu này giúp nhóm sau biết **vì sao** một thành phần hoặc quyền được thiết kế như vậy. Không nên chỉ lưu sơ đồ cuối cùng mà thiếu giả định và đánh đổi dẫn đến quyết định.

## 7. Tiêu chí hoàn thành và giới hạn bảo đảm

Một phần thiết kế được coi là có đủ đầu vào để chuyển sang triển khai khi người review có thể trả lời các câu hỏi sau:

- [ ] Chức năng, tài sản, chủ thể và giả định tin cậy đã được mô tả rõ?
- [ ] Các đường đi vào/ra hệ thống và điểm vượt ranh giới tin cậy đã được chỉ ra?
- [ ] Mỗi quyền có chủ thể, tài nguyên, hành động và điều kiện cấp quyền cụ thể?
- [ ] Tài nguyên, giao diện và chức năng không cần thiết đã được loại bỏ hoặc hạn chế?
- [ ] Hành vi mặc định và hành vi khi kiểm soát an toàn bị lỗi đã được xác định?
- [ ] Có biện pháp độc lập để hạn chế tác động nếu một lớp kiểm soát không hoạt động?
- [ ] Phương án, đánh đổi, rủi ro còn lại và người chịu trách nhiệm đã được ghi nhận?
- [ ] Các tiêu chí có thể kiểm thử và yêu cầu giám sát khi triển khai đã được chuyển giao?

Hoàn thành các câu hỏi trên **không đồng nghĩa hệ thống đã an toàn tuyệt đối**. Thiết kế dựa trên giả định và thông tin hiện có; lỗi triển khai, cấu hình, thay đổi nghiệp vụ và mối đe dọa mới có thể làm thay đổi rủi ro. Vì vậy cần kiểm chứng trong code, môi trường chạy thật, vận hành và đánh giá lại kiến trúc theo thời gian.

## 8. Tự kiểm tra phạm vi

Hãy xác định yêu cầu nào **thuộc trọng tâm module** và yêu cầu nào cần chuyển sang một hoạt động chuyên sâu khác:

| Yêu cầu | Phân loại và lý do |
|---|---|
| “API quản trị chỉ chấp nhận vai trò nào, qua ranh giới nào, mặc định từ chối ra sao?” | **Trong phạm vi:** quyết định về quyền, điểm kiểm soát và mặc định an toàn. |
| “Viết toàn bộ middleware ủy quyền bằng một framework cụ thể.” | **Triển khai:** cần thực hiện theo ràng buộc thiết kế đã xác định. |
| “Nếu hệ thống xác thực bên ngoài ngừng hoạt động, có cấp quyền tạm thời không?” | **Trong phạm vi:** xác định trạng thái lỗi an toàn và đánh đổi độ sẵn sàng. |
| “Chạy kiểm thử thâm nhập để tìm các đường vượt ủy quyền đang tồn tại.” | **Kiểm thử bảo mật:** cần có tiêu chí thiết kế để đối chiếu và tìm sai khác. |
| “Service xử lý dữ liệu có cần quyền truy cập toàn bộ kho và Internet không?” | **Trong phạm vi:** xem xét đặc quyền tối thiểu và bề mặt tấn công. |
| “Chứng nhận hệ thống đáp ứng toàn bộ điều khoản của một tiêu chuẩn cụ thể.” | **Tuân thủ/kiểm toán:** yêu cầu bằng chứng và quy trình vượt khỏi mục tiêu bài học. |

**Kết nối sang các nội dung kế tiếp:** Khi đã hiểu phạm vi, hãy tiếp tục áp dụng từng nguyên tắc vào những quyết định kiến trúc thật: xác định ai được quyền gì, điều gì được phép theo mặc định, lỗi sẽ dẫn đến trạng thái nào, lớp bảo vệ nào thực sự độc lập và điểm tiếp xúc nào có thể loại bỏ trước khi viết mã.
