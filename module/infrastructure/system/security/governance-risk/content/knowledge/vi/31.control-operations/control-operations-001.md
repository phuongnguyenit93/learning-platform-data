# Control operation

Một chính sách có thể yêu cầu mọi tài khoản đặc quyền phải được rà soát định kỳ, nhưng yêu cầu đó chỉ có ý nghĩa khi tổ chức thực hiện việc rà soát đúng phạm vi, đúng thời điểm, có người chịu trách nhiệm và xử lý các quyền không còn phù hợp. Khoảng cách giữa kiểm soát được mô tả trên tài liệu và kiểm soát diễn ra trong công việc hằng ngày chính là nơi hoạt động vận hành kiểm soát (control operation) trở nên quan trọng.

Trong quản trị rủi ro an toàn thông tin, control operation là quá trình đưa kiểm soát vào hoạt động thực tế, duy trì việc thực hiện, ghi nhận bằng chứng, xử lý ngoại lệ và theo dõi hiệu lực. Một kiểm soát chỉ có thể góp phần giảm rủi ro khi nó được thiết kế phù hợp, triển khai trong phạm vi cần bảo vệ và vận hành nhất quán. Việc có chính sách, công cụ hoặc cấu hình không tự chứng minh rằng kiểm soát đã hoạt động như dự kiến.

Bài học trình bày cách vận hành kiểm soát từ lúc xác định yêu cầu đến khi thực hiện, lưu bằng chứng, giám sát, kiểm tra và cải tiến. Nội dung đặt hoạt động kiểm soát trong chương trình quản trị rủi ro: bảo vệ tài sản, đáp ứng nghĩa vụ, phân định trách nhiệm và cung cấp thông tin đáng tin cậy cho quyết định.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích control operation và phân biệt thiết kế, triển khai với hiệu lực vận hành.
- Mô tả vòng đời vận hành của một kiểm soát từ xác định yêu cầu đến cải tiến.
- Xác định chủ sở hữu kiểm soát, người thực hiện, người giám sát và người đánh giá.
- Thiết lập hướng dẫn thực hiện, tần suất, phạm vi, tiêu chí đạt và cách xử lý ngoại lệ.
- Xác định bằng chứng cần lưu và đánh giá khả năng truy vết của bằng chứng.
- Sử dụng chỉ số và hoạt động kiểm tra để theo dõi hiệu lực kiểm soát.
- Xử lý sai lệch, thay đổi và kiểm soát không hoạt động như dự kiến.

## 1. Control operation là gì?

**Control operation (vận hành kiểm soát)** là việc thực hiện và duy trì các hoạt động kiểm soát theo cách đã được thiết kế, trong phạm vi và tần suất xác định, nhằm duy trì hoặc thay đổi mức rủi ro. Hoạt động này bao gồm con người, quy trình, công nghệ, dữ liệu và cơ chế giám sát.

Ví dụ, kiểm soát rà soát quyền truy cập có thể gồm:

- Yêu cầu chủ sở hữu hệ thống xác nhận danh sách người dùng và quyền hiện tại.
- Đối chiếu quyền với vai trò và nhu cầu công việc.
- Xác định quyền thừa, tài khoản không hoạt động hoặc quyền xung đột.
- Phê duyệt giữ lại, thay đổi hoặc thu hồi quyền.
- Gửi yêu cầu xử lý cho bộ phận quản trị danh tính.
- Kiểm tra kết quả xử lý và lưu hồ sơ rà soát.

Nếu chỉ gửi danh sách tài khoản cho quản lý nhưng không có kết luận, không theo dõi yêu cầu thu hồi và không kiểm tra kết quả, hoạt động kiểm soát chưa hoàn tất. Việc vận hành phải tạo ra kết quả có thể kiểm tra và giúp tổ chức xử lý rủi ro đã nhận diện.

### 1.1. Phân biệt thiết kế, triển khai và vận hành

Ba khía cạnh này liên quan nhưng trả lời các câu hỏi khác nhau:

| Khía cạnh | Câu hỏi | Ví dụ với kiểm soát rà soát quyền |
|---|---|---|
| Thiết kế (design) | Kiểm soát có được thiết kế đủ để đạt mục tiêu không? | Quy định rõ phạm vi tài khoản, người rà soát, tần suất và cách xử lý quyền dư |
| Triển khai (implementation) | Kiểm soát đã được đưa vào môi trường thực tế chưa? | Có danh sách hệ thống, chủ sở hữu, lịch rà soát và quy trình vận hành |
| Hiệu lực vận hành (operating effectiveness) | Kiểm soát có được thực hiện nhất quán và tạo kết quả như dự kiến không? | Các kỳ rà soát được hoàn thành, quyền sai được xử lý và có bằng chứng |

Một kiểm soát có thể được thiết kế tốt nhưng chưa triển khai ở một số hệ thống. Kiểm soát đã triển khai vẫn có thể thất bại nếu người thực hiện bỏ qua bước xác minh hoặc ngoại lệ không được xử lý. Vì vậy, đánh giá cần xem xét cả ba khía cạnh.

### 1.2. Vận hành kiểm soát và quản lý rủi ro

Kiểm soát được lựa chọn để tác động đến một hoặc nhiều nguyên nhân, sự kiện hoặc hệ quả trong kịch bản rủi ro. Khi vận hành, cần hiểu rõ:

- Rủi ro và mục tiêu kiểm soát mà hoạt động đang hỗ trợ.
- Tài sản, hệ thống, dữ liệu hoặc quy trình nằm trong phạm vi.
- Điều kiện để hoạt động được thực hiện đúng.
- Kết quả cần đạt và cách xác định sai lệch.
- Cách xử lý khi kiểm soát không hoạt động hoặc không đủ hiệu lực.

Một kiểm soát có thể giảm khả năng xảy ra sự kiện, phát hiện sự kiện sớm hoặc hạn chế hệ quả. Ví dụ, xác thực mạnh làm giảm khả năng tài khoản bị sử dụng trái phép; giám sát đăng nhập phát hiện hoạt động bất thường; quy trình khóa tài khoản và ứng phó giúp hạn chế thiệt hại.

## 2. Vòng đời vận hành kiểm soát

Hoạt động kiểm soát cần được quản lý xuyên suốt thay vì chỉ thực hiện một lần khi xây dựng chính sách hoặc chuẩn bị kiểm toán. Một vòng đời cơ bản gồm các bước sau:

1. **Xác định mục tiêu và rủi ro:** hiểu kiểm soát xử lý kịch bản nào và kết quả bảo vệ cần đạt.
2. **Thiết kế hoạt động:** mô tả phạm vi, người chịu trách nhiệm, tần suất, đầu vào, bước thực hiện và tiêu chí đạt.
3. **Phê duyệt và phân công:** xác định chủ sở hữu kiểm soát, người thực hiện, người giám sát và thẩm quyền xử lý ngoại lệ.
4. **Triển khai:** chuẩn bị công cụ, dữ liệu, quyền, hướng dẫn và tích hợp cần thiết.
5. **Thực hiện:** tiến hành hoạt động theo lịch hoặc theo sự kiện kích hoạt.
6. **Ghi nhận bằng chứng:** lưu kết quả, dấu thời gian, người thực hiện, ngoại lệ và hành động.
7. **Giám sát và kiểm tra:** theo dõi chỉ số, lấy mẫu, xác minh chất lượng và đánh giá hiệu lực.
8. **Khắc phục và cải tiến:** xử lý sai lệch, tìm nguyên nhân, cập nhật thiết kế hoặc cách vận hành.
9. **Rà soát khi thay đổi:** đánh giá lại khi tài sản, hệ thống, quy trình, nhà cung cấp hoặc mối đe dọa thay đổi.

<CodeBlock language="mermaid" editable>
flowchart TD
    A["Mục tiêu và rủi ro"] --> B["Thiết kế kiểm soát"]
    B --> C["Phê duyệt và phân công"]
    C --> D["Triển khai"]
    D --> E["Thực hiện hoạt động"]
    E --> F["Lưu bằng chứng"]
    F --> G["Giám sát và kiểm tra"]
    G --> H{"Đạt tiêu chí?"}
    H -->|Có| I["Duy trì và rà soát định kỳ"]
    H -->|Không| J["Ghi nhận sai lệch"]
    J --> K["Phân tích nguyên nhân và khắc phục"]
    K --> B
    I --> L{"Có thay đổi đáng kể?"}
    L -->|Có| B
    L -->|Không| E
</CodeBlock>

Vòng đời này có thể được tự động hóa một phần hoặc toàn bộ. Dù tự động hay thủ công, tổ chức vẫn cần xác định trách nhiệm, đầu vào, kết quả và cách xử lý khi hoạt động thất bại.

## 3. Thiết kế hoạt động kiểm soát có thể vận hành

Một mô tả kiểm soát chỉ nói “bảo đảm an toàn dữ liệu” không đủ để người thực hiện biết phải làm gì. Hoạt động cần cụ thể đến mức có thể thực hiện, kiểm tra và bàn giao.

### 3.1. Các thành phần cần mô tả

| Thành phần | Nội dung cần xác định |
|---|---|
| Mã và tên kiểm soát | Mã tham chiếu duy nhất và tên dễ hiểu |
| Mục tiêu | Kết quả kiểm soát cần đạt |
| Rủi ro liên quan | Kịch bản hoặc mục tiêu rủi ro mà kiểm soát xử lý |
| Phạm vi | Hệ thống, dữ liệu, đơn vị, người dùng và môi trường |
| Chủ sở hữu | Vai trò chịu trách nhiệm về thiết kế và kết quả kiểm soát |
| Người thực hiện | Vai trò tiến hành từng bước công việc |
| Tần suất hoặc sự kiện kích hoạt | Hằng ngày, hằng tháng, theo thay đổi hoặc khi có cảnh báo |
| Đầu vào | Dữ liệu, yêu cầu, danh sách, cảnh báo hoặc hồ sơ cần thiết |
| Các bước thực hiện | Trình tự thao tác và điểm phê duyệt |
| Tiêu chí đạt | Điều kiện để xác định kết quả phù hợp |
| Xử lý ngoại lệ | Cách phân loại, báo cáo, phê duyệt và theo dõi sai lệch |
| Bằng chứng | Hồ sơ cần tạo, nơi lưu, quyền truy cập và thời hạn lưu giữ |
| Giám sát | Chỉ số, người nhận báo cáo và tần suất rà soát |

### 3.2. Viết mô tả kiểm soát rõ ràng

Mô tả nên dùng động từ cụ thể và nêu rõ đối tượng, tần suất, trách nhiệm cùng kết quả.

Mô tả chưa đủ rõ:

> Quyền truy cập phải được kiểm tra thường xuyên.

Mô tả có thể vận hành:

> Chủ sở hữu từng hệ thống rà soát danh sách tài khoản người dùng và tài khoản đặc quyền mỗi quý, đối chiếu quyền với vai trò và nhu cầu công việc, ghi nhận quyết định giữ lại hoặc thu hồi quyền, chuyển yêu cầu xử lý cho bộ phận quản trị danh tính và xác minh việc hoàn tất trước khi đóng kỳ rà soát. Các ngoại lệ chưa xử lý phải được chuyển cho chủ sở hữu rủi ro theo thời hạn quy định.

Mô tả thứ hai giúp xác định người thực hiện, phạm vi, tần suất, thao tác, kết quả và cách xử lý phần chưa hoàn thành.

### 3.3. Xác định tần suất phù hợp

Tần suất kiểm soát phụ thuộc tốc độ thay đổi, mức độ rủi ro, khối lượng giao dịch và khả năng phát hiện sai lệch. Có thể vận hành:

- **Theo lịch:** rà soát quyền hằng quý, kiểm tra bản sao lưu hằng ngày.
- **Theo sự kiện:** thu hồi quyền khi nhân viên nghỉ việc, rà soát sau thay đổi cấu hình.
- **Liên tục hoặc gần thời gian thực:** giám sát cảnh báo, phát hiện truy cập bất thường.
- **Theo giao dịch hoặc mẫu:** phê duyệt từng yêu cầu truy cập, kiểm tra mẫu giao dịch.

Tần suất quá thấp có thể làm sai lệch tồn tại lâu; tần suất quá cao có thể tạo khối lượng công việc khiến người thực hiện bỏ qua cảnh báo. Cần cân bằng giữa mức rủi ro, thời gian phản ứng cần thiết và năng lực vận hành.

## 4. Vai trò và trách nhiệm trong vận hành kiểm soát

Một kiểm soát cần có trách nhiệm rõ ràng. Nếu nhiều nhóm cùng tham gia nhưng không xác định ai chịu trách nhiệm cuối cùng, hoạt động có thể bị bỏ sót hoặc không được xử lý khi có vấn đề.

### 4.1. Các vai trò chính

- **Chủ sở hữu kiểm soát (control owner):** chịu trách nhiệm về thiết kế, nguồn lực, vận hành và hiệu lực của kiểm soát.
- **Người thực hiện (control operator):** thực hiện hoạt động theo hướng dẫn, tạo bằng chứng và báo cáo sai lệch.
- **Chủ sở hữu rủi ro (risk owner):** theo dõi rủi ro mà kiểm soát hỗ trợ xử lý, xem xét rủi ro còn lại và quyết định xử lý trong phạm vi thẩm quyền.
- **Chủ sở hữu tài sản hoặc quy trình:** xác định giá trị, phạm vi, nhu cầu bảo vệ và tác động hoạt động.
- **Người giám sát:** theo dõi tiến độ, chỉ số, ngoại lệ và hành động khắc phục.
- **Người đánh giá độc lập:** kiểm tra thiết kế hoặc hiệu lực theo phạm vi được giao, duy trì tính khách quan phù hợp.

Trong một tổ chức nhỏ, chủ sở hữu kiểm soát có thể đồng thời là người thực hiện. Với kiểm soát quan trọng như phê duyệt quyền đặc quyền, thay đổi cấu hình bảo mật hoặc xác nhận kết quả kiểm tra, nên có cơ chế rà soát độc lập hoặc phân tách trách nhiệm phù hợp.

### 4.2. Ví dụ phân công

| Hoạt động | Chủ sở hữu kiểm soát | Người thực hiện | Người giám sát hoặc rà soát |
|---|---|---|---|
| Rà soát quyền hệ thống nhân sự | Chủ sở hữu ứng dụng | Quản trị viên xuất danh sách và xử lý yêu cầu | Quản lý đơn vị và quản trị rủi ro |
| Theo dõi cảnh báo an ninh | Trưởng nhóm vận hành an toàn thông tin | Chuyên viên phân tích cảnh báo | Quản lý an toàn thông tin |
| Thử khôi phục bản sao lưu | Chủ sở hữu dịch vụ | Đội vận hành hạ tầng | Chủ sở hữu nghiệp vụ xác nhận kết quả |
| Đánh giá nhà cung cấp | Chủ sở hữu quan hệ nhà cung cấp | Nhóm mua sắm và an toàn thông tin | Chủ sở hữu rủi ro hoặc cấp quản trị được giao |

### 4.3. Phân tách nhiệm vụ

Phân tách nhiệm vụ (segregation of duties) giảm khả năng một cá nhân tự khởi tạo, phê duyệt và che giấu một hành động có rủi ro. Ví dụ, người yêu cầu quyền truy cập không nên tự phê duyệt quyền đó; người thay đổi cấu hình quan trọng không nên là người duy nhất xác nhận thay đổi đáp ứng yêu cầu.

Không phải lúc nào cũng có đủ nhân lực để phân tách hoàn toàn. Khi có giới hạn, tổ chức có thể áp dụng kiểm soát bù trừ như rà soát độc lập sau giao dịch, ghi nhật ký không thể tự sửa, cảnh báo hành động đặc quyền hoặc phê duyệt bổ sung. Ngoại lệ cần được ghi nhận và xem xét theo mức rủi ro.

## 5. Thực hiện kiểm soát thủ công, tự động và kết hợp

### 5.1. Kiểm soát thủ công

Kiểm soát thủ công dựa vào con người để đánh giá, phê duyệt hoặc thực hiện thao tác. Ví dụ: quản lý xác nhận quyền truy cập, chuyên viên kiểm tra hồ sơ nhà cung cấp hoặc nhân viên đối soát giao dịch.

Ưu điểm là linh hoạt và có thể xử lý bối cảnh phức tạp. Hạn chế là dễ phụ thuộc vào trí nhớ, khối lượng công việc, năng lực và tính nhất quán của người thực hiện. Cần hướng dẫn rõ, lịch nhắc, biểu mẫu, rà soát chéo và bằng chứng về kết quả.

### 5.2. Kiểm soát tự động

Kiểm soát tự động được thực hiện bởi phần mềm hoặc thiết bị theo cấu hình, quy tắc hoặc sự kiện. Ví dụ: khóa tài khoản sau số lần đăng nhập thất bại, kiểm tra cấu hình khi triển khai, mã hóa ổ đĩa hoặc cảnh báo khi phát hiện truy cập bất thường.

Tự động hóa giúp thực hiện nhất quán ở quy mô lớn và tạo nhật ký. Tuy nhiên, nó phụ thuộc vào chất lượng cấu hình, dữ liệu đầu vào, quyền vận hành, quản lý thay đổi và khả năng giám sát chính công cụ. Quy tắc sai có thể tạo cảnh báo giả, bỏ sót sự kiện hoặc chặn hoạt động hợp lệ.

### 5.3. Kiểm soát kết hợp

Kiểm soát kết hợp dùng hệ thống để thu thập, lọc hoặc đề xuất và dùng con người để xem xét hoặc quyết định. Ví dụ, hệ thống phát hiện tài khoản có hành vi bất thường, tạo cảnh báo và chuyên viên xác minh trước khi khóa tài khoản.

Với kiểm soát kết hợp, cần xác định:

- Hệ thống tự động thực hiện bước nào.
- Khi nào cần con người xem xét.
- Ai nhận cảnh báo và thời hạn phản hồi.
- Cách xử lý khi cảnh báo không được nhận hoặc công cụ ngừng hoạt động.
- Bằng chứng nào cho thấy cả phần tự động và phần thủ công đã hoàn tất.

### 5.4. Lựa chọn phương thức

Không nên tự động hóa chỉ vì có công cụ. Hãy cân nhắc số lượng giao dịch, mức độ lặp lại, tính phức tạp của quyết định, chi phí, khả năng tích hợp, rủi ro cấu hình và nhu cầu giải thích. Các quyết định cần hiểu ngữ cảnh hoặc liên quan đến ngoại lệ thường vẫn cần con người chịu trách nhiệm.

## 6. Bằng chứng vận hành kiểm soát

Bằng chứng vận hành cho thấy hoạt động đã được thực hiện và kết quả đáp ứng tiêu chí. Bằng chứng cần đủ để người khác hiểu ai đã làm gì, vào thời điểm nào, trên phạm vi nào, kết quả ra sao và sai lệch được xử lý thế nào.

### 6.1. Đặc điểm của bằng chứng tốt

- **Có nguồn gốc:** xác định hệ thống hoặc người tạo, người xác nhận và thời điểm.
- **Đúng phạm vi:** bao phủ đúng tài sản, hệ thống, người dùng hoặc giao dịch cần kiểm soát.
- **Đầy đủ:** có đầu vào, bước thực hiện, kết quả và ngoại lệ liên quan.
- **Có thể truy vết:** liên kết được với mã kiểm soát, kỳ thực hiện và người chịu trách nhiệm.
- **Được bảo vệ:** quyền truy cập và thay đổi bằng chứng được kiểm soát.
- **Cập nhật:** phản ánh đúng kỳ hoặc trạng thái cần đánh giá.
- **Có thể kiểm tra:** người rà soát có thể đối chiếu hoặc tái hiện kết quả phù hợp.

### 6.2. Ví dụ bằng chứng theo loại kiểm soát

| Kiểm soát | Bằng chứng có thể lưu | Điểm cần kiểm tra |
|---|---|---|
| Phê duyệt quyền truy cập | Phiếu yêu cầu, phê duyệt, nhật ký cấp quyền | Người phê duyệt có thẩm quyền? Quyền được cấp có đúng yêu cầu? |
| Rà soát quyền định kỳ | Danh sách tài khoản, kết quả rà soát, yêu cầu thu hồi | Có bao phủ tài khoản đặc quyền và tài khoản dịch vụ? |
| Sao lưu dữ liệu | Báo cáo tác vụ, cảnh báo lỗi, kết quả thử khôi phục | Báo cáo chạy thành công có chứng minh khả năng khôi phục không? |
| Quản lý thay đổi | Yêu cầu thay đổi, đánh giá tác động, phê duyệt, kết quả kiểm thử | Thay đổi có được kiểm tra và triển khai đúng quy trình? |
| Giám sát sự kiện | Nhật ký, cảnh báo, hồ sơ điều tra và xử lý | Sự kiện quan trọng có được ghi nhận và phản hồi đúng hạn? |
| Đánh giá nhà cung cấp | Hồ sơ thẩm định, hợp đồng, báo cáo rà soát | Bằng chứng có phản ánh đúng dịch vụ và phạm vi dữ liệu? |

### 6.3. Lưu giữ và bảo vệ bằng chứng

Tổ chức cần quy định nơi lưu, quyền truy cập, thời hạn lưu giữ, cách đặt mã và trách nhiệm quản lý bằng chứng. Bằng chứng có thể chứa dữ liệu cá nhân, thông tin cấu hình, lỗ hổng hoặc dữ liệu khách hàng; cần phân loại và giới hạn truy cập phù hợp.

Không nên lưu nhiều bản sao rời rạc mà không xác định bản chính thức. Nếu bằng chứng được lưu trong hệ thống khác, hồ sơ kiểm soát nên có mã tham chiếu, liên kết được bảo vệ và thông tin phiên bản. Khi bằng chứng bị thay thế hoặc cập nhật, cần giữ dấu vết theo quy định để có thể truy nguyên kết quả tại thời điểm kiểm tra.

## 7. Giám sát và đo lường hiệu lực vận hành

Giám sát giúp xác định kiểm soát có được thực hiện đúng hạn, có sai lệch hay không và rủi ro có thay đổi không. Giám sát có thể diễn ra liên tục, theo chu kỳ hoặc theo sự kiện.

### 7.1. Các lớp giám sát

- **Theo dõi thực hiện:** kiểm tra hoạt động có được hoàn thành theo lịch và phạm vi.
- **Theo dõi kết quả:** xem tiêu chí kiểm soát có đạt hay không, ngoại lệ có được xử lý không.
- **Theo dõi xu hướng:** nhận biết tỷ lệ lỗi, thời gian xử lý, số ngoại lệ hoặc mức độ tồn đọng tăng lên.
- **Giám sát độc lập:** một vai trò khác xem xét mẫu bằng chứng hoặc kiểm tra lại kết quả.
- **Giám sát rủi ro:** xem xét liệu kiểm soát còn phù hợp với kịch bản và mức rủi ro hiện tại không.

### 7.2. Chỉ số vận hành

Chỉ số nên đo điều quan trọng đối với mục tiêu kiểm soát. Ví dụ với rà soát quyền:

| Chỉ số | Cách hiểu | Hành động khi bất thường |
|---|---|---|
| Tỷ lệ hệ thống hoàn thành rà soát đúng hạn | Mức độ bao phủ theo kế hoạch | Xác định hệ thống bị bỏ sót và chủ sở hữu chưa phản hồi |
| Tỷ lệ quyền cần thu hồi đã được xử lý | Mức hoàn tất hành động sau rà soát | Theo dõi yêu cầu tồn đọng và đánh giá mức phơi nhiễm |
| Thời gian trung vị để thu hồi quyền | Tốc độ xử lý thay đổi quyền | Phân tích điểm nghẽn trong bàn giao và phê duyệt |
| Số tài khoản không xác định được chủ sở hữu | Chất lượng quản lý danh tính | Xác minh, giới hạn hoặc xử lý tài khoản theo quy trình |
| Số ngoại lệ quá hạn | Mức tồn đọng chưa được xử lý | Báo cáo cấp có thẩm quyền và đánh giá lại rủi ro |

Chỉ số cần có định nghĩa, nguồn dữ liệu, phạm vi, tần suất và người chịu trách nhiệm. Tỷ lệ cao không tự chứng minh hiệu lực: nếu danh sách tài khoản ban đầu thiếu nhiều tài khoản, tỷ lệ rà soát hoàn thành 100% vẫn có thể không phản ánh toàn bộ phạm vi.

### 7.3. KRI và KPI

**KPI (Key Performance Indicator)** thường đo hiệu suất thực hiện hoạt động, chẳng hạn tỷ lệ hoàn thành rà soát đúng hạn. **KRI (Key Risk Indicator)** theo dõi tín hiệu về mức độ rủi ro, chẳng hạn số tài khoản đặc quyền không có chủ sở hữu hoặc số lần truy cập bất thường.

Một chỉ số có thể được dùng theo nhiều mục đích tùy cách định nghĩa. Cần ghi rõ nó đo hiệu suất kiểm soát hay tín hiệu rủi ro, ngưỡng cảnh báo và hành động khi vượt ngưỡng. Tránh dùng quá nhiều chỉ số khiến người vận hành tập trung vào báo cáo thay vì xử lý vấn đề.

## 8. Kiểm tra và đánh giá kiểm soát

Giám sát vận hành hằng ngày và đánh giá kiểm soát có liên quan nhưng không hoàn toàn giống nhau. Giám sát thường do chủ sở hữu kiểm soát hoặc quản lý vận hành thực hiện. Đánh giá có thể được thực hiện bởi nhóm kiểm soát nội bộ, quản trị rủi ro, an toàn thông tin hoặc kiểm toán theo phạm vi và mức độ độc lập phù hợp.

### 8.1. Kiểm tra thiết kế

Đánh giá thiết kế xem kiểm soát có xử lý đúng rủi ro và có khả năng đạt mục tiêu không. Người đánh giá xem:

- Mục tiêu kiểm soát có liên kết với kịch bản rủi ro không?
- Phạm vi có bao phủ tài sản và hệ thống liên quan không?
- Tần suất có đủ để phát hiện hoặc ngăn sai lệch kịp thời không?
- Vai trò và thẩm quyền có rõ ràng không?
- Tiêu chí đạt, ngoại lệ và hành động khắc phục có được xác định không?

### 8.2. Kiểm tra triển khai và vận hành

Kiểm tra triển khai xác minh kiểm soát đã được đưa vào hoạt động. Kiểm tra vận hành xem bằng chứng trong một khoảng thời gian có cho thấy kiểm soát được thực hiện nhất quán hay không.

Ví dụ với phê duyệt thay đổi:

1. Chọn một số thay đổi trong kỳ theo phương pháp lấy mẫu phù hợp.
2. Đối chiếu từng thay đổi với yêu cầu, đánh giá tác động và phê duyệt.
3. Kiểm tra kết quả thử nghiệm và dấu vết triển khai.
4. Xác minh người thực hiện có đúng vai trò và quyền hạn.
5. Ghi nhận ngoại lệ, thay đổi khẩn cấp và cách rà soát sau triển khai.

Mẫu kiểm tra phải phù hợp với tổng thể và mục tiêu. Nếu chỉ xem một giao dịch được chọn thuận lợi, không thể kết luận kiểm soát hoạt động tốt trong toàn kỳ.

### 8.3. Phân biệt lỗi cá biệt và vấn đề hệ thống

Một trường hợp thiếu bằng chứng có thể là lỗi cá biệt hoặc dấu hiệu quy trình có vấn đề. Người đánh giá cần xem phạm vi, tần suất, nguyên nhân và mức độ ảnh hưởng. Nếu nhiều kỳ liên tiếp không thực hiện, có thể nguyên nhân nằm ở thiếu nguồn lực, trách nhiệm không rõ hoặc công cụ không hỗ trợ.

Kết quả kiểm tra nên ghi rõ tiêu chí, bằng chứng đã xem, mẫu được chọn, phát hiện, giới hạn và kết luận. Tránh kết luận rộng hơn phạm vi kiểm tra.

## 9. Xử lý sai lệch và thất bại kiểm soát

Sai lệch có thể là hoạt động không thực hiện, thực hiện trễ, sai phạm vi, kết quả không đạt, bằng chứng thiếu hoặc kiểm soát bị vô hiệu hóa. Mỗi sai lệch cần được ghi nhận và đánh giá theo mức độ rủi ro.

### 9.1. Quy trình xử lý

1. **Phát hiện và ghi nhận:** mô tả sự việc, thời điểm, phạm vi và nguồn phát hiện.
2. **Đánh giá ảnh hưởng:** xác định tài sản, rủi ro và mục tiêu bị ảnh hưởng.
3. **Áp dụng biện pháp tức thời:** giới hạn quyền, cô lập thành phần hoặc bổ sung giám sát nếu cần.
4. **Phân tích nguyên nhân:** xác định lỗi do thiết kế, con người, quy trình, công nghệ hay bên thứ ba.
5. **Lập hành động khắc phục:** nêu việc cần làm, người phụ trách, thời hạn và kết quả mong đợi.
6. **Xác minh hoàn tất:** kiểm tra hành động đã xử lý nguyên nhân và kiểm soát hoạt động trở lại.
7. **Cập nhật rủi ro:** đánh giá lại mức rủi ro còn lại và xem có cần thay đổi quyết định chấp nhận không.

### 9.2. Ví dụ sai lệch

Trong kỳ rà soát quyền truy cập, một hệ thống không có người xác nhận danh sách tài khoản. Nhóm vận hành ghi nhận sai lệch và xác định nguyên nhân là chủ sở hữu ứng dụng đã chuyển công tác nhưng chưa có người thay thế.

Hành động có thể gồm chỉ định chủ sở hữu mới, rà soát danh sách tài khoản, giới hạn tạm thời một số quyền đặc biệt và cập nhật danh sách trách nhiệm. Sau khi hoàn thành, cần kiểm tra bằng chứng phê duyệt và xác nhận rằng quyền không còn cần thiết đã được xử lý. Chỉ gửi thư nhắc nhở không đủ để đóng sai lệch.

### 9.3. CAPA

CAPA (Corrective and Preventive Action) là cách quản lý hành động khắc phục và phòng ngừa. Hành động khắc phục xử lý vấn đề đã xảy ra và nguyên nhân của nó; hành động phòng ngừa hướng đến việc giảm khả năng vấn đề tương tự xuất hiện ở phạm vi khác.

Hồ sơ CAPA nên ghi phát hiện, nguyên nhân, hành động, người phụ trách, thời hạn, bằng chứng hoàn thành và kết quả xác minh hiệu lực. Không nên đóng CAPA chỉ vì một công việc đã được đánh dấu hoàn tất; cần kiểm tra xem nguyên nhân đã được xử lý và sai lệch có tái diễn không.

## 10. Quản lý thay đổi đối với kiểm soát

Kiểm soát có thể mất hiệu lực khi hệ thống, quy trình, dữ liệu hoặc nhà cung cấp thay đổi. Do đó, thay đổi cần được đánh giá về tác động đến thiết kế và vận hành kiểm soát.

Các sự kiện có thể yêu cầu rà soát:

- Triển khai ứng dụng, hạ tầng hoặc môi trường mới.
- Thay đổi quyền, vai trò, cơ cấu tổ chức hoặc nhà cung cấp.
- Thay đổi luồng dữ liệu hoặc loại dữ liệu xử lý.
- Cập nhật quy định, hợp đồng hoặc chính sách.
- Xuất hiện lỗ hổng, mối đe dọa hoặc sự cố mới.
- Công cụ kiểm soát được nâng cấp, thay thế hoặc ngừng hoạt động.
- Chỉ số cho thấy kiểm soát suy giảm hoặc có nhiều ngoại lệ.

Khi thay đổi, cần xác định kiểm soát nào bị ảnh hưởng, kiểm tra lại phạm vi, cập nhật hướng dẫn, thông báo người thực hiện và lưu bằng chứng kiểm thử. Nếu thay đổi khẩn cấp, tổ chức cần quy định cách phê duyệt ngoại lệ và rà soát sau triển khai.

## 11. Kiểm soát thủ công: ví dụ rà soát quyền truy cập

Một tổ chức có hệ thống quản lý hồ sơ nhân sự. Mục tiêu kiểm soát là chỉ người có nhiệm vụ hợp lệ được truy cập dữ liệu nhân sự. Chủ sở hữu kiểm soát là chủ sở hữu ứng dụng; bộ phận quản trị danh tính hỗ trợ xuất và thay đổi quyền.

### 11.1. Mô tả hoạt động

| Thành phần | Thiết kế minh họa |
|---|---|
| Tần suất | Hằng quý và khi có thay đổi lớn về vai trò |
| Phạm vi | Tài khoản người dùng, tài khoản đặc quyền và tài khoản dịch vụ có quyền truy cập dữ liệu nhân sự |
| Đầu vào | Danh sách tài khoản, vai trò, quyền hiện tại và danh sách nhân sự |
| Người rà soát | Chủ sở hữu dữ liệu hoặc người được ủy quyền |
| Tiêu chí | Mỗi quyền phải có nhu cầu công việc và chủ sở hữu xác nhận |
| Kết quả | Giữ lại, điều chỉnh, thu hồi hoặc yêu cầu xác minh |
| Bằng chứng | Danh sách có kết luận, phê duyệt, yêu cầu xử lý và xác nhận hoàn tất |
| Ngoại lệ | Tài khoản chưa xác định chủ sở hữu được chuyển cấp để xử lý trong thời hạn quy định |

### 11.2. Các bước vận hành

1. Quản trị danh tính xuất danh sách tài khoản từ nguồn được xác định và ghi nhận thời điểm trích xuất.
2. Đối chiếu danh sách với phạm vi hệ thống và dữ liệu nhân sự.
3. Gửi danh sách cho chủ sở hữu có thẩm quyền rà soát.
4. Chủ sở hữu xác nhận từng quyền hoặc yêu cầu thay đổi, kèm lý do nếu cần.
5. Quản trị danh tính thực hiện thay đổi và lưu mã yêu cầu.
6. Người rà soát hoặc vai trò được phân công kiểm tra kết quả xử lý.
7. Chủ sở hữu kiểm soát đóng kỳ khi mọi mục đã được xử lý hoặc có ngoại lệ được phê duyệt.

### 11.3. Tiêu chí đóng kỳ

Kỳ rà soát chỉ nên được đóng khi:

- Danh sách trong phạm vi đã được xác định và đối chiếu.
- Người có thẩm quyền đã xác nhận quyền cần giữ.
- Quyền cần thay đổi hoặc thu hồi đã có yêu cầu xử lý.
- Kết quả xử lý đã được xác minh.
- Ngoại lệ còn mở có người chịu trách nhiệm, thời hạn và phê duyệt phù hợp.
- Bằng chứng được lưu ở nơi quy định và có thể truy xuất.

## 12. Kiểm soát tự động: ví dụ cảnh báo đăng nhập bất thường

Một tổ chức cấu hình hệ thống giám sát để phát cảnh báo khi tài khoản đặc quyền đăng nhập từ vị trí hoặc thiết bị bất thường. Mục tiêu là phát hiện sớm hoạt động có thể cho thấy tài khoản bị lạm dụng.

Hoạt động kiểm soát cần mô tả nguồn nhật ký, loại sự kiện, quy tắc cảnh báo, người nhận, thời hạn phân tích, cách phân loại và hành động khi xác nhận sự cố. Bằng chứng có thể gồm cấu hình quy tắc, nhật ký đầu vào, cảnh báo, hồ sơ điều tra và kết quả xử lý.

Chỉ có ảnh chụp cấu hình cảnh báo chưa chứng minh kiểm soát đang hoạt động. Cần kiểm tra dữ liệu có được gửi đầy đủ, quy tắc có chạy, cảnh báo có đến đúng nhóm và người nhận có xử lý theo thời hạn. Có thể dùng sự kiện thử nghiệm được phê duyệt để kiểm tra đường đi của cảnh báo.

Nếu hệ thống giám sát ngừng nhận dữ liệu, đây cũng là một sai lệch cần phát hiện. Tổ chức nên có cảnh báo về tình trạng nguồn nhật ký, quy trình dự phòng và người chịu trách nhiệm khôi phục.

## 13. Những lỗi thường gặp trong vận hành kiểm soát

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Mô tả kiểm soát quá chung | Người thực hiện không biết bước và kết quả cần đạt | Nêu rõ phạm vi, vai trò, tần suất và tiêu chí |
| Không có chủ sở hữu | Hoạt động bị bỏ sót hoặc không được cải tiến | Chỉ định vai trò chịu trách nhiệm và người thay thế |
| Thực hiện nhưng không lưu bằng chứng | Không thể chứng minh hoặc truy nguyên | Xác định hồ sơ cần tạo và nơi lưu trước khi vận hành |
| Lưu bằng chứng nhưng không kiểm tra chất lượng | Hồ sơ không đầy đủ hoặc không phản ánh thực tế | Kiểm tra nguồn, phạm vi, thời điểm và kết quả |
| Chỉ đo tỷ lệ hoàn thành | Bỏ qua chất lượng và hiệu lực kiểm soát | Kết hợp chỉ số thực hiện, kết quả và tín hiệu rủi ro |
| Ngoại lệ kéo dài | Rủi ro tăng nhưng không được xem xét lại | Đặt thời hạn, người phê duyệt và điều kiện đóng |
| Không xác minh hành động khắc phục | Sai lệch có thể tái diễn | Kiểm tra kết quả và hiệu lực sau khắc phục |
| Không cập nhật khi thay đổi | Kiểm soát không còn bao phủ hệ thống mới | Gắn rà soát kiểm soát vào quy trình quản lý thay đổi |
| Thiếu phân tách trách nhiệm | Một người có thể tự thực hiện và tự xác nhận | Bổ sung rà soát độc lập hoặc kiểm soát bù trừ |

## 14. Tự kiểm tra

### Câu hỏi 1

Một tổ chức có chính sách yêu cầu rà soát quyền truy cập hằng quý và có công cụ xuất danh sách tài khoản. Vì sao hai yếu tố này chưa đủ chứng minh kiểm soát có hiệu lực vận hành?

**Gợi ý:** cần xác định danh sách có đầy đủ không, ai rà soát, người đó có thẩm quyền không, kết quả được ghi nhận ra sao, quyền sai có được xử lý và xác minh không, ngoại lệ có được theo dõi và bằng chứng có thể truy xuất không.

### Câu hỏi 2

Phân biệt kiểm tra thiết kế với kiểm tra hiệu lực vận hành của kiểm soát sao lưu.

**Gợi ý:** kiểm tra thiết kế xem phạm vi, tần suất, nơi lưu, bảo vệ bản sao và mục tiêu khôi phục có phù hợp không. Kiểm tra vận hành xem tác vụ có thực hiện trong kỳ, lỗi có được xử lý, bản sao có được bảo vệ và thử khôi phục có đạt kết quả hay không.

### Câu hỏi 3

Một cảnh báo an ninh được tạo tự động nhưng không có người tiếp nhận trong hai ngày. Sai lệch nằm ở đâu và cần xem xét những yếu tố nào?

**Gợi ý:** phần phát hiện có thể hoạt động nhưng khâu tiếp nhận và phản hồi thất bại. Cần xem danh sách người nhận, lịch trực, cơ chế chuyển cấp, thời hạn phản hồi, cảnh báo khi hàng đợi tồn đọng và trách nhiệm của chủ sở hữu kiểm soát.

### Câu hỏi 4

Vì sao không nên đóng một hành động khắc phục ngay khi người phụ trách báo đã hoàn thành?

**Gợi ý:** cần bằng chứng hoàn thành và xác minh rằng hành động xử lý đúng nguyên nhân, kiểm soát đã hoạt động trở lại và sai lệch không tái diễn. Việc cập nhật trạng thái công việc chưa đủ chứng minh hiệu lực.

### Bài tập thực hành

Chọn một kiểm soát trong hệ thống hoặc quy trình giả định, ví dụ phê duyệt quyền truy cập, sao lưu dữ liệu, quản lý thay đổi hoặc giám sát cảnh báo. Hãy viết hướng dẫn vận hành ngắn theo bảng sau:

| Nội dung | Yêu cầu |
|---|---|
| Mục tiêu và rủi ro | Nêu mục tiêu kiểm soát và kịch bản rủi ro liên quan |
| Phạm vi | Xác định hệ thống, dữ liệu, tài khoản hoặc giao dịch |
| Vai trò | Gán chủ sở hữu, người thực hiện và người rà soát |
| Tần suất | Xác định lịch hoặc sự kiện kích hoạt |
| Các bước | Viết trình tự thực hiện và điểm phê duyệt |
| Tiêu chí đạt | Mô tả kết quả cần đạt và cách nhận biết sai lệch |
| Bằng chứng | Nêu hồ sơ cần tạo, nơi lưu và người được truy cập |
| Ngoại lệ | Xác định cách báo cáo, phê duyệt và theo dõi |
| Giám sát | Chọn chỉ số, ngưỡng và hành động khi không đạt |

Sau đó, nhờ một người khác đọc hướng dẫn và mô phỏng việc thực hiện. Nếu họ không xác định được phải bắt đầu từ đâu, kết quả nào cần tạo hoặc khi nào phải báo cáo ngoại lệ, hãy làm rõ mô tả kiểm soát.

## Ghi nhớ

Control operation là quá trình đưa kiểm soát vào hoạt động thực tế và duy trì hiệu lực của nó. Một kiểm soát cần có mục tiêu, phạm vi, chủ sở hữu, người thực hiện, tần suất, tiêu chí đạt, bằng chứng và cách xử lý ngoại lệ. Tổ chức phải theo dõi việc thực hiện, đánh giá thiết kế và hiệu lực vận hành, khắc phục sai lệch và rà soát khi bối cảnh thay đổi. Bằng chứng đầy đủ và có thể truy vết giúp chứng minh kiểm soát đang hỗ trợ quản trị rủi ro an toàn thông tin.
