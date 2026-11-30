# Các lớp kiểm soát từ chính sách đến mã nguồn

Trong một hệ thống số, bảo vệ quyền riêng tư không thể chỉ dựa vào lời cam kết trong chính sách hoặc một nút “Đồng ý” trên giao diện. Cam kết đó phải trở thành yêu cầu sản phẩm, quyết định kiến trúc, quy tắc xử lý dữ liệu, hành vi của mã nguồn và bằng chứng kiểm tra trong vận hành. Bài học này trình bày cách nối các lớp kiểm soát để bảo vệ dữ liệu cá nhân trong toàn bộ vòng đời: xác định mục đích, giới hạn thu thập, thông báo minh bạch, sử dụng và chia sẻ đúng phạm vi, lưu giữ có thời hạn, đáp ứng quyền của chủ thể dữ liệu và xóa dữ liệu khi thích hợp.

**Bối cảnh:** Bài thuộc chương **Định hướng quyền riêng tư** của module **SECURITY_DATA_PROTECTION_PRIVACY**. Trọng tâm là thực hành *Privacy by Design* (tích hợp quyền riêng tư ngay từ thiết kế) và biến các nguyên tắc thành cơ chế có thể kiểm chứng trong sản phẩm và hệ thống.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt cam kết quyền riêng tư, kiểm soát kỹ thuật và bằng chứng tuân thủ.
2. Mô tả các lớp kiểm soát nối từ chính sách đến giao diện, luồng dữ liệu, mã nguồn, kiểm thử và vận hành.
3. Chuyển một yêu cầu như “chỉ dùng email để hỗ trợ khách hàng” thành quy tắc thu thập, truy cập, chia sẻ, lưu giữ và xóa cụ thể.
4. Nhận diện những điểm đứt gãy thường gặp khi dữ liệu đi qua API, cơ sở dữ liệu, log, hệ thống phân tích và bên thứ ba.
5. Sử dụng bảng truy vết để đánh giá liệu một cam kết quyền riêng tư có thực sự được thực thi và giám sát hay không.

## 2. Vì sao phải có nhiều lớp kiểm soát?

Giả sử sản phẩm thông báo: “Chúng tôi chỉ sử dụng số điện thoại để gửi thông báo giao hàng”. Nếu API vẫn nhận và lưu mọi trường từ yêu cầu, dịch vụ phân tích tự động nhận cả số điện thoại, log chứa toàn bộ nội dung yêu cầu và dữ liệu không có hạn xóa, thì thông báo đúng về mặt câu chữ vẫn không bảo vệ được người dùng.

Tương tự, mã hóa cơ sở dữ liệu giúp giảm rủi ro lộ dữ liệu nhưng không tự trả lời các câu hỏi: **Có cần thu thập dữ liệu này không? Ai được dùng? Dùng vào mục đích nào? Người dùng được thông báo ra sao? Khi nào phải xóa?**

- **Quyền riêng tư (privacy)** tập trung vào tính phù hợp và có căn cứ của việc xử lý dữ liệu: mục đích, phạm vi, sự minh bạch, quyền kiểm soát của chủ thể dữ liệu và trách nhiệm giải trình.
- **An toàn thông tin (security)** bảo vệ tính bí mật, toàn vẹn và sẵn sàng của dữ liệu bằng kiểm soát truy cập, mã hóa, giám sát, sao lưu và các biện pháp khác.
- Hai lĩnh vực bổ trợ cho nhau. Một hệ thống có thể bảo mật tốt nhưng vẫn xâm phạm quyền riêng tư nếu thu thập quá mức hoặc sử dụng ngoài mục đích đã xác định.

Một kiểm soát đủ mạnh thường có ba thành phần:

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Quy định | Điều gì được phép, bị giới hạn hoặc phải thực hiện? | “Số điện thoại chỉ dùng để giao hàng.” |
| Thực thi | Hệ thống và con người ngăn hành vi sai bằng cách nào? | Dịch vụ phân tích không được nhận số điện thoại; API chỉ cung cấp dữ liệu tối thiểu. |
| Bằng chứng | Kiểm tra được việc thực thi và ngoại lệ bằng gì? | Hợp đồng dữ liệu, bài kiểm thử, nhật ký truy cập đã loại bỏ dữ liệu nhạy cảm, kết quả rà soát định kỳ. |

Sơ đồ tổng thể:

```mermaid
flowchart TD
    A["Chính sách và trách nhiệm"] --> B["Yêu cầu sản phẩm và thông báo"]
    B --> C["Thiết kế kiến trúc và luồng dữ liệu"]
    C --> D["Lược đồ dữ liệu và quyền truy cập"]
    D --> E["Mã nguồn và cấu hình triển khai"]
    E --> F["Kiểm thử, rà soát và kiểm soát phát hành"]
    F --> G["Giám sát, lưu giữ, xóa và phản hồi yêu cầu"]
    G -. "Phản hồi, sự cố, thay đổi mục đích" .-> A
```

Lỗi tại một lớp có thể lan xuống nhiều lớp khác. Do đó, mỗi yêu cầu quan trọng cần có **chủ sở hữu**, **điểm thực thi** và **cách kiểm chứng** tương ứng.

## 3. Bản đồ các lớp kiểm soát quyền riêng tư

| Lớp | Câu hỏi trọng tâm | Ví dụ kiểm soát | Bằng chứng mong đợi |
| --- | --- | --- | --- |
| 1. Chính sách và quản trị | Vì sao tổ chức xử lý dữ liệu? Ai chịu trách nhiệm? | Chính sách xử lý dữ liệu, phân công vai trò, quản lý ngoại lệ | Chính sách được duyệt, danh mục hoạt động xử lý, quyết định xử lý rủi ro |
| 2. Sản phẩm và trải nghiệm | Người dùng có được thông báo rõ và có lựa chọn phù hợp không? | Thông báo theo ngữ cảnh, cài đặt riêng tư, mặc định hạn chế | Đặc tả sản phẩm, bản thiết kế giao diện, tiêu chí nghiệm thu |
| 3. Kiến trúc và tích hợp | Dữ liệu đi đâu, qua hệ thống và tổ chức nào? | Sơ đồ luồng dữ liệu, ranh giới tin cậy, kiểm soát bên thứ ba | Data-flow diagram, danh mục dịch vụ và bên nhận dữ liệu |
| 4. Dữ liệu và quyền truy cập | Thu thập, sử dụng, chia sẻ và giữ lại những trường nào? | Phân loại, allowlist, phân quyền theo vai trò/mục đích, thời hạn lưu | Data catalog, schema, ma trận quyền, quy tắc lưu giữ |
| 5. Mã nguồn và cấu hình | Quy định có được cưỡng chế ở lúc chạy không? | Xác thực/ủy quyền, lọc trường, bảo vệ log, hàng đợi xóa | Mã nguồn, cấu hình, kiểm thử đơn vị và tích hợp |
| 6. Đảm bảo chất lượng và phát hành | Thay đổi có làm vượt phạm vi xử lý đã duyệt không? | Rà soát thiết kế, kiểm tra hợp đồng dữ liệu, kiểm thử hồi quy | Kết quả CI, biên bản review, quyết định phát hành |
| 7. Vận hành và giám sát | Quyền riêng tư có tiếp tục được bảo vệ sau triển khai không? | Theo dõi truy cập bất thường, xử lý yêu cầu, kiểm tra xóa, đánh giá nhà cung cấp | Audit trail phù hợp, báo cáo xóa, chỉ số và biên bản xử lý sự cố |

Các lớp không nhất thiết là bảy nhóm tổ chức độc lập. Chúng mô tả **bảy nơi một yêu cầu quyền riêng tư có thể được thực thi hoặc thất bại**.

## 4. Lớp chính sách: từ nguyên tắc đến quy tắc có thể hành động

### 4.1. Xác định mục đích trước khi xác định dữ liệu

Mỗi hoạt động xử lý nên có mô tả tối thiểu:

- **Mục đích:** cần đạt kết quả gì cho người dùng hoặc hoạt động hợp lệ của tổ chức?
- **Loại dữ liệu:** trường dữ liệu nào thực sự cần để đạt mục đích đó?
- **Căn cứ xử lý:** cơ sở hợp lệ theo bối cảnh và quy định áp dụng; không mặc định mọi hoạt động đều dựa trên sự đồng ý.
- **Chủ thể dữ liệu và nguồn dữ liệu:** dữ liệu của ai, lấy từ đâu?
- **Bên tiếp nhận:** bộ phận nội bộ, dịch vụ bên ngoài hoặc đối tác nào cần tiếp cận?
- **Thời hạn lưu giữ và điểm bắt đầu tính hạn:** giữ bao lâu, vì lý do gì, khi nào kiểm tra hoặc xóa?
- **Quyền và yêu cầu của người dùng:** cách tiếp nhận, xác minh và xử lý yêu cầu phù hợp.
- **Chủ sở hữu và bằng chứng:** ai phê duyệt phạm vi, ai kiểm tra thực thi?

Ví dụ đặc tả cho tính năng hỗ trợ:

| Thuộc tính | Quy tắc minh họa |
| --- | --- |
| Mục đích | Liên hệ lại để giải quyết yêu cầu hỗ trợ |
| Dữ liệu cần thiết | Email và nội dung yêu cầu; mã yêu cầu do hệ thống tạo |
| Không cần cho mục đích này | Ngày sinh, vị trí liên tục, danh bạ điện thoại |
| Bên tiếp cận | Nhóm hỗ trợ được phân quyền; nhà cung cấp xử lý thay mặt nếu được đánh giá và quản lý phù hợp |
| Chia sẻ ngoài mục đích | Không tự động đưa email vào hệ thống tiếp thị |
| Lưu giữ | Thời hạn theo chính sách đã phê duyệt; sau đó xóa hoặc ẩn danh thích hợp |
| Người phụ trách | Chủ sản phẩm và đơn vị quản trị dữ liệu liên quan |

**Lưu ý:** Các thời hạn cụ thể, căn cứ xử lý và trường hợp phải giữ lại hồ sơ phụ thuộc vào quy định áp dụng và nghĩa vụ nghiệp vụ. Không lấy thời hạn minh họa trong tài liệu học làm quy định bắt buộc.

### 4.2. Biến nguyên tắc thành yêu cầu có thể kiểm tra

Một câu “chúng ta tôn trọng quyền riêng tư” quá rộng để kiểm thử. Hãy chuyển thành các tiêu chí như:

1. Form chỉ hỏi email và nội dung hỗ trợ; trường ngoài danh sách cho phép không được ghi vào kho hỗ trợ.
2. Thông báo tại form nói rõ dữ liệu phục vụ yêu cầu hỗ trợ, liên kết đến thông tin đầy đủ và chỉ ra kênh liên hệ.
3. Người có vai trò tiếp thị không truy xuất dữ liệu hỗ trợ chỉ vì họ có tài khoản nội bộ.
4. Dữ liệu không được chuyển sang nền tảng phân tích nếu chưa đánh giá mục đích, căn cứ và biện pháp bảo vệ.
5. Có cơ chế thực thi quy tắc lưu giữ, xử lý yêu cầu hợp lệ và cung cấp bằng chứng kiểm tra.

Đây là cầu nối từ **chính sách** sang **đặc tả và kiểm thử**.

### 4.3. Trách nhiệm và ngoại lệ

Một mô hình phân vai thực tế:

| Vai trò | Trách nhiệm điển hình |
| --- | --- |
| Chủ sản phẩm | Diễn đạt mục đích và nhu cầu dữ liệu; bảo đảm trải nghiệm minh bạch |
| Chủ dữ liệu / nghiệp vụ | Xác định ai cần truy cập, hạn lưu và tính đúng của quy tắc xử lý |
| Kiến trúc sư và kỹ sư | Thiết kế ranh giới dữ liệu, thực thi kiểm soát trong API, job, tích hợp |
| An toàn thông tin | Đánh giá cơ chế bảo mật, giám sát và phản ứng sự cố |
| Pháp chế / phụ trách quyền riêng tư | Tư vấn căn cứ, nghĩa vụ, yêu cầu của chủ thể dữ liệu và đánh giá tác động theo bối cảnh |
| QA / vận hành | Kiểm chứng luồng thực tế, theo dõi xóa, truy cập và xử lý ngoại lệ |

Ngoại lệ như “tạm giữ dữ liệu lâu hơn để xử lý tranh chấp” cần **lý do, phạm vi, người duyệt, ngày xem xét lại và cơ chế giới hạn truy cập**. Không nên biến ngoại lệ thành việc giữ dữ liệu vô thời hạn.

## 5. Lớp sản phẩm: Privacy by Design và Privacy by Default

*Privacy by Design* yêu cầu đặt câu hỏi về quyền riêng tư ngay khi hình thành tính năng. *Privacy by Default* hướng tới cấu hình mặc định chỉ xử lý dữ liệu cần thiết cho mục đích hiện tại, thay vì yêu cầu người dùng tự tìm mọi cài đặt để hạn chế thu thập.

Các lựa chọn thiết kế cần xem xét:

| Tình huống | Thiết kế nên ưu tiên | Dấu hiệu cần xem lại |
| --- | --- | --- |
| Đăng ký tài khoản | Chỉ hỏi trường cần để tạo và vận hành tài khoản | Yêu cầu ngày sinh, địa chỉ hoặc danh bạ mà không có lý do |
| Bật tính năng dùng vị trí | Hỏi quyền khi người dùng sử dụng tính năng; giải thích độ chính xác và thời gian sử dụng | Lấy vị trí chính xác liên tục ngay khi mở ứng dụng |
| Gửi thông báo tiếp thị | Tách lựa chọn tiếp thị khỏi tác vụ bắt buộc; ghi nhận lựa chọn khi cần | Gắn đồng ý tiếp thị vào nút tiếp tục duy nhất |
| Hiển thị hồ sơ | Mặc định giới hạn người xem và dữ liệu được công khai | Công khai toàn bộ hồ sơ khi vừa tạo |
| Xuất dữ liệu | Giải thích phạm vi và xác minh người yêu cầu | Trả về thông tin của người khác do nối bảng quá rộng |

Một thông báo minh bạch thường cần giúp người dùng hiểu **ai** xử lý, **dữ liệu gì**, **để làm gì**, **chia sẻ với ai**, **giữ bao lâu hoặc theo tiêu chí nào**, **quyền và cách liên hệ**, phù hợp với nghĩa vụ pháp lý cụ thể. Thông báo ngắn theo ngữ cảnh ở điểm thu thập có thể liên kết đến nội dung đầy đủ. Giao diện tốt không thể bù cho xử lý sai trong backend, nhưng giúp người dùng có thông tin đúng lúc.

Để giảm thu thập, hãy lần lượt hỏi: Có thể đạt mục tiêu **không cần dữ liệu cá nhân** không? Có thể dùng dữ liệu tổng hợp không? Có thể xử lý trên thiết bị không? Có thể chỉ thu thập khi người dùng chủ động yêu cầu tính năng không? Có thể dùng vùng địa lý gần đúng thay vì tọa độ chính xác không?

## 6. Lớp kiến trúc: theo dấu dữ liệu từ đầu đến cuối

Kiến trúc quyền riêng tư bắt đầu từ **sơ đồ luồng dữ liệu** (*data-flow diagram*, DFD), trong đó thể hiện nguồn dữ liệu, điểm xử lý, kho lưu trữ, nơi chia sẻ và các ranh giới hệ thống. Chỉ xem cơ sở dữ liệu chính là chưa đủ: dữ liệu còn có thể xuất hiện ở CDN, cache, log, bản sao lưu, hàng đợi, data lake, công cụ hỗ trợ khách hàng hoặc nhà cung cấp dịch vụ.

Ví dụ luồng yêu cầu hỗ trợ:

```mermaid
flowchart LR
    U["Người dùng"] -->|"Email + nội dung"| W["Biểu mẫu web"]
    W --> API["API hỗ trợ"]
    API --> V["Kiểm tra dữ liệu / allowlist"]
    V --> DB[("Kho yêu cầu hỗ trợ")]
    V --> Q["Hàng đợi thông báo"]
    Q --> M["Dịch vụ gửi email"]
    DB --> A["Nhân viên hỗ trợ có quyền"]
    DB --> R["Tác vụ lưu giữ và xóa"]
    API -. "Chỉ mã yêu cầu / trạng thái" .-> L["Log và giám sát"]
```

Khi duyệt sơ đồ, cần trả lời:

1. Trên mỗi cạnh, **trường dữ liệu nào** được truyền và **mục đích nào** cho phép việc truyền đó?
2. Mỗi nút thuộc tổ chức hoặc nhà cung cấp nào, đặt tại môi trường/khu vực xử lý nào, ai chịu trách nhiệm?
3. Đâu là ranh giới tin cậy (trình duyệt → API, dịch vụ nội bộ → bên thứ ba, sản xuất → phân tích)?
4. Có dữ liệu cá nhân nào bị nhân bản qua sự kiện, log, bản dự phòng hoặc công cụ debug không?
5. Nếu một người dùng yêu cầu thực hiện quyền hợp lệ hoặc hồ sơ hết hạn, cần tác động đến những nơi nào?

### 6.1. Kiểm soát tích hợp và chia sẻ

Chia sẻ dữ liệu phải gắn với mục đích và phạm vi được duyệt. Trước khi mở một tích hợp, cần kiểm tra:

- Bên nhận cần những trường nào, có thể thay bằng mã định danh hoặc dữ liệu tổng hợp không?
- Bên nhận là đơn vị xử lý thay mặt hay sử dụng dữ liệu cho mục đích riêng? Trách nhiệm và thỏa thuận tương ứng là gì?
- Dữ liệu được lưu ở đâu, được chuyển tiếp cho ai, giữ trong bao lâu?
- Có cơ chế giới hạn API key, quyền, mạng, ghi log, kiểm toán và xử lý sự cố không?
- Việc sửa/xóa/thu hồi quyền hoặc thay đổi lựa chọn của chủ thể dữ liệu sẽ được truyền đến bên nhận ra sao?

**Bảo mật đường truyền** là cần thiết, nhưng không đủ để hợp pháp hóa việc chia sẻ không đúng mục đích.

### 6.2. Danh mục dữ liệu và phân loại

Mỗi trường có thể có metadata: tên, ý nghĩa, mức độ nhạy cảm, chủ sở hữu, mục đích sử dụng, nguồn, bên nhận, hạn lưu, quyền truy cập và quy trình xóa. Phân loại giúp chọn kiểm soát tương xứng; ví dụ email là dữ liệu cá nhân dù thường xuyên được dùng trong nghiệp vụ, còn dữ liệu vị trí chính xác hoặc thông tin sức khỏe có thể kéo theo rủi ro cao hơn.

## 7. Lớp dữ liệu: thu thập, truy cập, lưu giữ và xóa

### 7.1. Chỉ đưa dữ liệu tối thiểu qua từng ranh giới

Nguyên tắc **data minimization** không chỉ áp dụng cho form. Một API có thể nhận ba trường cần thiết, rồi truy vấn toàn bộ hồ sơ và gửi tất cả sang job khác. Cần giới hạn cả dữ liệu **được thu thập**, **đọc từ kho**, **truyền đi**, **hiển thị**, **đưa vào log** và **giữ lại**.

Ưu tiên các kỹ thuật:

- **Allowlist trường dữ liệu:** chỉ chấp nhận và ánh xạ những trường đã định nghĩa; không dùng đối tượng đầu vào để ghi thẳng vào database.
- **Projection ở truy vấn/response:** chọn đúng cột và đúng bản ghi; tránh trả về cả object chứa dữ liệu ngoài mục đích.
- **Phân tách domain dữ liệu:** tránh một kho “hồ sơ người dùng” có thể được mọi dịch vụ dùng tự do.
- **Pseudonymization (giả danh hóa):** thay định danh trực tiếp bằng token/mã khi phù hợp; dữ liệu vẫn có thể là dữ liệu cá nhân nếu có thể liên kết lại.
- **Anonymization (ẩn danh hóa):** giảm khả năng nhận diện đến mức phù hợp với mục tiêu và rủi ro tái nhận diện; không gọi dữ liệu là ẩn danh chỉ vì đã xóa tên.

### 7.2. Kiểm soát quyền theo vai trò, tài nguyên và mục đích

Một nhân viên có quyền truy cập hệ thống không có nghĩa được xem mọi dữ liệu. Cơ chế ủy quyền nên kiểm tra đồng thời:

- **Ai:** danh tính và vai trò của người/dịch vụ gửi yêu cầu.
- **Cái gì:** bản ghi, trường dữ liệu và hành động định thực hiện.
- **Vì sao:** nghiệp vụ và mục đích đã được phép; có cần xác nhận bổ sung không?
- **Trong điều kiện nào:** phiên đăng nhập, môi trường, tình huống hỗ trợ đặc biệt và giới hạn thời gian.

Ví dụ, nhóm hỗ trợ được đọc ticket đang phụ trách; nhóm phân tích chỉ nhận số lượng ticket theo ngày; nhóm tiếp thị không tự động được dùng email từ ticket. Các quyền đặc biệt cần kiểm soát, ghi nhận và xem xét lại.

### 7.3. Lưu giữ và xóa là một hành trình dữ liệu

Một chính sách “xóa sau khi hết thời hạn” phải có cơ chế thực hiện được:

1. Gán loại dữ liệu, mốc bắt đầu tính hạn và quy tắc lưu giữ được phê duyệt.
2. Xác định các bản sao trong kho chính, search index, cache, hàng đợi, bản xuất, công cụ phân tích và đối tác.
3. Thiết kế job hết hạn, xóa theo sự kiện hoặc cơ chế giảm định danh phù hợp với từng nơi.
4. Ghi nhận kết quả và xử lý lỗi theo hướng chạy lại an toàn (*idempotent*).
5. Quy định xử lý bản sao lưu, khả năng phục hồi dữ liệu đã xóa và các trường hợp tạm giữ hợp lệ.
6. Kiểm tra định kỳ hồ sơ quá hạn và các công việc xóa thất bại.

Việc xóa vật lý ngay lập tức không phải lúc nào cũng khả thi ở mọi bản sao, nhưng thiết kế phải nêu rõ cách hạn chế sử dụng, thời gian và phương thức loại bỏ; ngoại lệ phải có căn cứ. Xóa một hàng trong database chính không đồng nghĩa mọi bản sao đã được giải quyết.

### 7.4. Quyền của chủ thể dữ liệu

Tùy bối cảnh và quy định áp dụng, quyền có thể liên quan đến thông tin, truy cập, chỉnh sửa, xóa, phản đối/hạn chế một số xử lý hoặc các yêu cầu khác. Hệ thống nên có kênh tiếp nhận và quy trình:

```mermaid
flowchart LR
    A["Tiếp nhận yêu cầu"] --> B["Xác minh danh tính / thẩm quyền"]
    B --> C["Xác định dữ liệu và nghĩa vụ liên quan"]
    C --> D{"Có căn cứ thực hiện?"}
    D -->|Có| E["Thực hiện trên các hệ thống / bên nhận liên quan"]
    D -->|Không hoặc có giới hạn| F["Đánh giá, giải thích và phản hồi"]
    E --> G["Kiểm tra kết quả, ghi nhận và phản hồi"]
    F --> G
```

Không nên xây một API “xóa tất cả” bỏ qua nghĩa vụ lưu giữ, tính toàn vẹn hay việc xác minh danh tính người yêu cầu. Đồng thời, cũng không được dùng lý do kỹ thuật mơ hồ để trì hoãn vô hạn. Thời hạn và điều kiện xử lý cần được xác định theo yêu cầu thực tế áp dụng.

## 8. Lớp mã nguồn: biến yêu cầu thành rào chắn kỹ thuật

Mã nguồn là nơi quy tắc được thực hiện tại mọi yêu cầu và sự kiện. Ví dụ dưới đây dùng TypeScript để minh họa việc một API chỉ lấy các trường cần cho hỗ trợ khách hàng và không đưa nội dung cá nhân vào log.

```ts
type SupportTicket = {
  id: string;
  email: string;
  message: string;
  purpose: "customer_support";
  createdAt: Date;
};

function parseSupportInput(body: unknown): {
  email: string;
  message: string;
} {
  if (typeof body !== "object" || body === null) {
    throw new Error("Invalid request");
  }

  const value = body as Record<string, unknown>;
  if (
    typeof value.email !== "string" ||
    typeof value.message !== "string" ||
    !value.email.trim() ||
    !value.message.trim()
  ) {
    throw new Error("Invalid request");
  }

  // Ánh xạ tường minh: không sao chép cả body sang kho lưu trữ.
  return {
    email: value.email.trim(),
    message: value.message.trim(),
  };
}

async function createSupportTicket(body: unknown): Promise<string> {
  const input = parseSupportInput(body);
  const ticket: SupportTicket = {
    id: crypto.randomUUID(),
    email: input.email,
    message: input.message,
    purpose: "customer_support",
    createdAt: new Date(),
  };

  await supportRepository.insert(ticket);
  // Giữ log ở mức vận hành; không log email, message hoặc raw body.
  logger.info("support_ticket_created", { ticketId: ticket.id });
  return ticket.id;
}
```

Đây là **mã minh họa cơ chế giảm thu thập**, chưa phải một API hoàn chỉnh. Hệ thống thực tế còn phải có xác thực/ủy quyền theo nghiệp vụ, kiểm soát chống lạm dụng, giới hạn kích thước, xác thực định dạng email, bảo vệ nội dung lưu trữ, quy tắc lưu giữ, quản lý lỗi và bảo vệ log ở các tầng framework/gateway. Giá trị của ví dụ nằm ở việc trường ngoài mục đích không thể đi thẳng từ yêu cầu vào kho dữ liệu qua phép sao chép object.

Một số điểm thực thi bổ sung:

| Điểm mã nguồn | Rào chắn cần có | Ví dụ lỗi cần tránh |
| --- | --- | --- |
| API request | Xác thực cấu trúc, allowlist, giới hạn kích thước | Ghi thẳng `request.body` vào database |
| Database query | Scope theo người dùng/quyền và chọn đúng cột | `SELECT *` rồi trả toàn bộ kết quả |
| API response | DTO chỉ chứa dữ liệu người gọi được phép xem | Trả cả trường nội bộ hoặc định danh người khác |
| Event/message | Schema riêng cho từng mục đích, tránh dữ liệu thừa | Đưa nguyên đối tượng người dùng lên event bus |
| Log/tracing | Ghi sự kiện tối thiểu, che hoặc loại bỏ dữ liệu cá nhân | Log payload, token, email, nội dung ticket |
| Analytics | Tổng hợp/giảm định danh khi đủ cho mục tiêu | Gửi toàn bộ email hoặc số điện thoại theo mặc định |
| Job lưu giữ | Tính hạn đúng, xóa có thể chạy lại, theo dõi thất bại | Chỉ xóa bảng chính và bỏ sót index/cache |

**Cần phân biệt:** xóa hoặc che trường trong giao diện không đảm bảo dữ liệu chưa được gửi tới backend; chỉ ẩn nút trên giao diện không thay thế kiểm tra quyền tại server. Kiểm soát bắt buộc phải có tại ranh giới dữ liệu đáng tin cậy.

### 8.1. Gắn chính sách vào hợp đồng dữ liệu

Mỗi API/event có thể khai báo rõ: mục đích, schema trường tối thiểu, đối tượng gọi được phép, nơi nhận, hạn lưu và phân loại dữ liệu. Khi một pull request thêm trường `birthDate` vào sự kiện `SupportTicketCreated`, thay đổi này phải kích hoạt câu hỏi: mục đích hỗ trợ có cần ngày sinh không, ai duyệt và ai sẽ nhận trường mới? Nhờ đó review tập trung vào **thay đổi luồng dữ liệu**, không chỉ độ đúng cú pháp.

### 8.2. Kiểm soát quyền ở backend

Ví dụ logic ủy quyền:

```ts
function canReadTicket(actor: Actor, ticket: SupportTicket): boolean {
  return actor.active
    && actor.role === "support_agent"
    && actor.assignedTicketIds.includes(ticket.id);
}

async function getTicket(actor: Actor, ticketId: string) {
  const ticket = await supportRepository.findById(ticketId);
  if (!ticket || !canReadTicket(actor, ticket)) {
    throw new NotFoundOrForbiddenError();
  }
  return { id: ticket.id, email: ticket.email, message: ticket.message };
}
```

Ví dụ giả định kiểu `Actor`, repository và exception đã được định nghĩa trong ứng dụng. Trong thực tế, ưu tiên cơ chế phân quyền tập trung và truy vấn có scope ở tầng dữ liệu, đặc biệt khi danh sách được phân trang hoặc quy mô bản ghi lớn. Mục đích là kiểm tra quyền trên **từng tài nguyên được yêu cầu**, kể cả khi người dùng sửa trực tiếp URL hoặc ID.

## 9. Lớp kiểm thử và phát hành: kiểm tra cam kết có còn đúng

Kiểm thử quyền riêng tư phải kiểm tra cả tình huống “được phép” lẫn “không được phép”, ví dụ:

| Yêu cầu | Kiểm thử hữu ích | Kết quả mong đợi |
| --- | --- | --- |
| Thu thập tối thiểu | Gửi JSON có trường `phoneNumber` ngoài schema | Trường dư bị loại bỏ hoặc yêu cầu bị từ chối; không xuất hiện trong kho |
| Quyền theo tài nguyên | Nhân viên A đọc ticket chỉ giao cho B | Server từ chối, không tiết lộ nội dung |
| Log tối thiểu | Tạo ticket có email và nội dung nhạy cảm giả lập | Log không chứa các giá trị kiểm thử |
| Chia sẻ đúng phạm vi | Kiểm tra sự kiện gửi đến analytics | Payload chỉ có trường đã duyệt |
| Xử lý yêu cầu hợp lệ | Gửi yêu cầu cập nhật/xóa với các trạng thái hồ sơ khác nhau | Hệ thống áp dụng đúng quy trình, ghi nhận ngoại lệ hợp lệ |
| Lưu giữ | Dựng hồ sơ hết hạn và kích hoạt tác vụ | Kho liên quan được xử lý; lỗi được ghi nhận để chạy lại |

Một quy trình phát hành có thể đưa các điểm sau vào định nghĩa hoàn thành (*Definition of Done*):

1. Đặc tả đã nêu mục đích, dữ liệu cần thiết và bên nhận; thay đổi mới được chủ sở hữu phù hợp xem xét.
2. Luồng dữ liệu, schema API/event và ma trận truy cập được cập nhật khi phạm vi xử lý thay đổi.
3. Kiểm thử chức năng và quyền truy cập có ca phủ định; kiểm tra log không rò rỉ dữ liệu.
4. Công việc lưu giữ/xóa và xử lý yêu cầu người dùng có chủ sở hữu, theo dõi và phương án khi thất bại.
5. Những thay đổi rủi ro cao đã được đánh giá tác động trước khi phát hành.

CI có thể tự động kiểm tra lược đồ, cảnh báo thêm trường cá nhân vào event, quét bí mật trong mã nguồn, chạy test quyền và kiểm tra cấu hình. **Tự động hóa hỗ trợ phát hiện sai lệch; nó không thay thế việc xác định mục đích và đánh giá sự cần thiết của dữ liệu.**

## 10. Lớp vận hành: kiểm soát còn hiệu lực sau triển khai

Quyền riêng tư có thể suy giảm theo thời gian khi hệ thống thêm tích hợp, nhân sự đổi vai trò, job xóa bị lỗi hoặc dữ liệu được nhân bản phục vụ phân tích. Vận hành cần theo dõi những dấu hiệu có thể hành động:

- **Quyền truy cập:** quyền đặc biệt đang có hiệu lực, truy cập ngoài mẫu thường lệ, tài khoản dịch vụ không dùng tới, ngày rà soát quyền gần nhất.
- **Lưu giữ:** số bản ghi quá hạn, số job xóa thành công/thất bại, tuổi của lỗi tồn đọng, tình trạng các bản sao liên quan.
- **Yêu cầu của chủ thể dữ liệu:** số yêu cầu đang mở, trạng thái xác minh, kết quả xử lý và trường hợp cần đánh giá ngoại lệ.
- **Tích hợp:** bên nhận dữ liệu, trường dữ liệu truyền đi, thay đổi schema, tình trạng hợp đồng/đánh giá phù hợp.
- **Sự cố:** dữ liệu có nguy cơ lộ, phạm vi ảnh hưởng, biện pháp ngăn chặn, sửa chữa và thông báo theo nghĩa vụ hiện hành.

Nhật ký dùng làm bằng chứng cũng phải tuân thủ nguyên tắc giảm dữ liệu: ưu tiên mã sự kiện, mã tài nguyên, vai trò và thời điểm; kiểm soát ai đọc log, thời gian giữ log và các định danh có thể liên kết. Không thu thập thêm quá nhiều dữ liệu cá nhân chỉ để “chứng minh đã bảo vệ quyền riêng tư”.

Nếu phát hiện sai lệch (ví dụ job xóa ngừng chạy), cần có người chịu trách nhiệm, xử lý dữ liệu tồn, đánh giá ảnh hưởng, sửa nguyên nhân và bổ sung kiểm tra để tránh tái diễn.

## 11. Đánh giá tác động quyền riêng tư khi thay đổi phạm vi

Trước một tính năng mới hoặc thay đổi đáng kể, có thể tiến hành **đánh giá tác động quyền riêng tư** (*privacy impact assessment*, PIA; yêu cầu hình thức cụ thể phụ thuộc quy định áp dụng). Đây là cách phát hiện rủi ro trước khi chúng trở thành dữ liệu đã thu thập.

Các dấu hiệu cần cân nhắc đánh giá kỹ gồm: thu thập dữ liệu nhạy cảm, theo dõi vị trí/hành vi quy mô lớn, kết hợp nhiều nguồn dữ liệu, lập hồ sơ người dùng, dùng mô hình tự động có ảnh hưởng đáng kể, chia sẻ cho bên nhận mới hoặc mở rộng phạm vi xuyên biên giới.

Quy trình thực hành:

1. **Mô tả thay đổi:** mục đích, giá trị dự kiến, nhóm chủ thể dữ liệu và các hệ thống liên quan.
2. **Vẽ luồng:** trường dữ liệu, nguồn, điểm lưu, bên nhận, truy cập, thời hạn.
3. **Đánh giá sự cần thiết:** có phương án ít dữ liệu hơn hoặc thiết kế mặc định hạn chế hơn không?
4. **Phân tích rủi ro:** dùng ngoài mục đích, tiết lộ, tái nhận diện, mất khả năng kiểm soát, xóa không hết, tác động đến người dùng.
5. **Giảm thiểu:** thay đổi UX, schema, quyền, kiến trúc, hợp đồng, quy tắc lưu giữ và kế hoạch kiểm chứng.
6. **Xác định rủi ro còn lại và phê duyệt:** lưu quyết định, trách nhiệm, điều kiện triển khai và thời điểm đánh giá lại.

Không phải mọi sản phẩm đều cần cùng độ phức tạp của PIA; mức đánh giá phải tương xứng với dữ liệu, quy mô và rủi ro.

## 12. Tình huống xuyên lớp: tính năng nhắc lịch học

Một nền tảng học tập muốn nhắc học viên trước buổi học. Nhóm sản phẩm đề xuất thu thập số điện thoại, vị trí chính xác và đưa toàn bộ hồ sơ học viên vào dịch vụ gửi thông báo để “sau này dễ mở rộng”.

Hãy bắt đầu từ **mục đích thực**: gửi nhắc lịch đúng thời điểm tới người học đã chọn kênh phù hợp. Dữ liệu có thể đủ là mã học viên, lịch học, kênh liên hệ do họ chọn và thông tin cần để gửi thông báo. Vị trí chính xác không liên quan đến nhắc lịch thông thường; cả bộ hồ sơ cũng không cần thiết.

Truy vết một yêu cầu qua các lớp:

| Lớp | Quyết định cho tính năng nhắc lịch | Điểm kiểm chứng |
| --- | --- | --- |
| Chính sách | Chỉ xử lý thông tin phục vụ nhắc lịch, theo phạm vi và căn cứ được xác định | Hồ sơ mục đích và phạm vi được duyệt |
| Sản phẩm | Cho chọn kênh nhận; giải thích dữ liệu dùng để gửi nhắc lịch; tôn trọng thay đổi lựa chọn | Đặc tả UX và kiểm thử hành vi |
| Kiến trúc | Dịch vụ nhắc lịch nhận lịch và thông tin liên hệ cần cho kênh chọn; không nhận vị trí | DFD và danh sách trường trên từng luồng |
| Dữ liệu | Tách hồ sơ học tập khỏi dữ liệu liên hệ; chỉ cấp quyền đúng nhiệm vụ | Schema và ma trận quyền |
| Mã nguồn | Event `ReminderRequested` có payload tối thiểu; không gửi object học viên | Contract test, code review và log sample |
| Vận hành | Xử lý thay đổi lựa chọn, các thông báo đang chờ, yêu cầu hợp lệ và thời hạn lưu dữ liệu | Báo cáo xử lý, lỗi hàng đợi, truy vết thực thi |

Giả sử sau ba tháng nhóm tiếp thị muốn dùng số điện thoại từ tính năng nhắc lịch để quảng bá khóa học mới. Dù dữ liệu đã có sẵn, đây là **một mục đích khác** và cần được đánh giá riêng về căn cứ, thông báo, lựa chọn của người dùng, bên nhận, giới hạn sử dụng và cơ chế thực thi. “Có quyền truy cập kỹ thuật” không đồng nghĩa “được phép sử dụng theo mục đích mới”.

## 13. Bảng truy vết: nối chính sách với mã nguồn và bằng chứng

Trong dự án thực tế, một bảng nhỏ có thể ngăn khoảng cách giữa tài liệu và triển khai:

| Mã | Cam kết / yêu cầu | Điểm thực thi | Kiểm chứng | Chủ sở hữu |
| --- | --- | --- | --- | --- |
| PRIV-01 | Chỉ thu trường cần cho hỗ trợ | Form, API DTO, repository | Test trường ngoài allowlist không được lưu | Product + Backend |
| PRIV-02 | Không chia sẻ dữ liệu hỗ trợ sang tiếp thị | Event schema, quyền xuất dữ liệu | Contract test và rà soát tích hợp | Kiến trúc + Data owner |
| PRIV-03 | Chỉ nhân viên phụ trách xem ticket | Ủy quyền API, truy vấn có scope | Test truy cập ticket của người khác | Backend + Security |
| PRIV-04 | Dữ liệu hết hạn được xử lý | Chính sách hạn lưu, scheduler, thao tác trên các bản sao | Báo cáo quá hạn và kết quả job | Data owner + Operations |
| PRIV-05 | Người dùng có kênh thực hiện quyền phù hợp | UX tiếp nhận, workflow, phân quyền xử lý | Kiểm thử yêu cầu và xác nhận kết quả | Product + Privacy |

Khi thêm một nguồn dữ liệu, trường API hoặc bên nhận mới, hãy cập nhật hàng liên quan. Nếu không xác định được **điểm thực thi** hoặc **kiểm chứng**, yêu cầu có nguy cơ chỉ còn là lời hứa.

## 14. Các phản mẫu thường gặp

| Phản mẫu | Rủi ro quyền riêng tư | Cách sửa |
| --- | --- | --- |
| “Thu thập trước, sẽ tìm mục đích sau” | Thu thập quá mức, khó giải thích việc sử dụng | Chốt mục đích và trường cần thiết trước khi triển khai |
| “Đã có điều khoản nên dùng cho mọi tính năng” | Mục đích mới không được đánh giá riêng | Xem lại căn cứ, minh bạch và lựa chọn khi thay đổi xử lý |
| “Có mã hóa là đủ” | Dữ liệu vẫn có thể bị truy cập/sử dụng sai mục đích | Kết hợp mã hóa với giới hạn thu thập, phân quyền và hạn lưu |
| “Backend nhận hết rồi bỏ trường ở frontend” | Dữ liệu dư vẫn đi qua hạ tầng và log | Allowlist và kiểm soát ở API/event |
| “Xóa hàng trong database nghĩa là xóa hết” | Bản sao còn ở cache, index, export, backup, đối tác | Quản lý vòng đời trên toàn bộ data flow |
| “Ẩn danh bằng cách bỏ tên” | Có thể tái nhận diện qua định danh/thuộc tính khác | Đánh giá khả năng liên kết và tái nhận diện |
| “Chỉ kiểm tra khi ra mắt” | Thay đổi và tích hợp làm kiểm soát suy giảm | Review khi đổi mục đích, CI và giám sát vận hành |

## 15. Checklist sử dụng khi thiết kế hoặc review một tính năng

Đánh dấu từng câu khi có **bằng chứng cụ thể**, không chỉ câu trả lời miệng:

- [ ] Mục đích xử lý và căn cứ phù hợp đã được xác định, có người chịu trách nhiệm.
- [ ] Mỗi trường dữ liệu có lý do cần thiết; đã cân nhắc giải pháp dùng ít dữ liệu hơn.
- [ ] Thông báo, lựa chọn và cấu hình mặc định phù hợp với cách xử lý thực tế.
- [ ] Đã vẽ luồng qua API, kho dữ liệu, log, analytics, queue, backup và bên thứ ba liên quan.
- [ ] Có chính sách quyền truy cập cho đúng vai trò, tài nguyên và mục đích.
- [ ] Các schema API/event/response giới hạn dữ liệu; mã nguồn tránh ghi raw payload vào log.
- [ ] Có quy tắc lưu giữ, cơ chế xóa/giảm định danh và xử lý các bản sao.
- [ ] Có quy trình tiếp nhận, xác minh, thực hiện và phản hồi yêu cầu hợp lệ của chủ thể dữ liệu.
- [ ] Thay đổi lớn được đánh giá rủi ro; có kiểm thử quyền riêng tư trước phát hành.
- [ ] Đã chỉ định người theo dõi ngoại lệ, lỗi xóa, thay đổi tích hợp và rà soát định kỳ.

### Câu hỏi tự kiểm tra

1. Vì sao một hệ thống mã hóa mọi dữ liệu vẫn có thể vi phạm nguyên tắc giảm thu thập?
2. Nếu chính sách nói “không chia sẻ dữ liệu hỗ trợ cho tiếp thị”, bạn sẽ kiểm tra những đường dữ liệu nào ngoài bảng database chính?
3. Một job xóa báo “thành công” nhưng search index vẫn chứa email cũ. Lớp nào cần bổ sung kiểm soát và bằng chứng gì sẽ phát hiện lỗi?
4. Một pull request thêm trường `phoneNumber` vào payload sự kiện. Cần đặt những câu hỏi nào trước khi chấp thuận?
5. Vì sao quyền truy cập vào hệ thống và quyền sử dụng dữ liệu cho một mục đích mới là hai vấn đề khác nhau?

**Gợi ý thực hành:** Chọn một tính năng đang có, vẽ DFD gồm ít nhất nguồn dữ liệu, API, kho chính, log và một tích hợp. Viết ba yêu cầu quyền riêng tư cụ thể, sau đó chỉ ra cho từng yêu cầu: vị trí mã nguồn/cấu hình thực thi, test xác nhận và đầu mối chịu trách nhiệm trong vận hành. Với điểm chưa có bằng chứng, ghi nhận thành hạng mục cải tiến có người phụ trách và tiêu chí hoàn thành.

## 16. Ghi nhớ

Quyền riêng tư được hình thành từ nhiều quyết định nhỏ nhưng liên kết chặt chẽ. Chính sách xác định **vì sao** dữ liệu được xử lý; sản phẩm giải thích và trao lựa chọn phù hợp; kiến trúc chỉ ra **dữ liệu đi đâu**; lược đồ và mã nguồn giới hạn **cái gì được thu thập, ai được dùng**; kiểm thử và vận hành tạo bằng chứng **quy tắc còn được tuân thủ**. Với mỗi cam kết quan trọng, luôn tìm đủ ba phần: **quy định rõ ràng → thực thi tại điểm dữ liệu đi qua → kiểm chứng được kết quả**.
