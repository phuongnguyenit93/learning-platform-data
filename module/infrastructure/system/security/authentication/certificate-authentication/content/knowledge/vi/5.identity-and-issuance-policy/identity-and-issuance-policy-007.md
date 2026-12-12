# Xác định chủ sở hữu, mục đích và nguồn xác nhận danh tính trước khi cấp

Chứng chỉ số liên kết một khóa công khai với danh tính hoặc các thuộc tính của một chủ thể. Chữ ký của CA thể hiện rằng CA đã phát hành chứng chỉ theo chính sách của mình; nó không tự chứng minh mọi thông tin trong yêu cầu cấp chứng chỉ là đúng. Nếu CA không xác định rõ chủ thể, người chịu trách nhiệm, mục đích sử dụng và nguồn xác nhận danh tính, chứng chỉ hợp lệ về mặt kỹ thuật vẫn có thể gắn khóa với sai người, sai thiết bị hoặc sai phạm vi quyền hạn.

Trước khi cấp chứng chỉ, tổ chức cần trả lời bốn câu hỏi: **chứng chỉ được cấp cho ai hoặc cái gì, ai chịu trách nhiệm về chủ thể đó, chứng chỉ sẽ được dùng vào việc gì, và nguồn nào đủ thẩm quyền xác nhận các thông tin được yêu cầu?** Đây là nền tảng của chính sách danh tính và cấp phát trong PKI.

Bài học này trình bày cách xác định chủ thể và chủ sở hữu, phân loại mục đích, đánh giá nguồn xác nhận danh tính, thu thập bằng chứng, phê duyệt yêu cầu và duy trì tính chính xác trong suốt vòng đời chứng chỉ. Các nguyên tắc áp dụng cho con người, tổ chức, thiết bị và dịch vụ, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Phân biệt chủ thể, chủ sở hữu, người yêu cầu và người phê duyệt

Một yêu cầu cấp chứng chỉ có thể liên quan đến nhiều vai trò. Không nên gộp tất cả thành một trường “owner” vì mỗi vai trò trả lời một câu hỏi khác nhau.

| Vai trò | Trách nhiệm | Ví dụ |
|---|---|---|
| Chủ thể (subject) | Danh tính hoặc thực thể mà chứng chỉ đại diện | Nhân viên, máy chủ, thiết bị, dịch vụ |
| Chủ sở hữu nghiệp vụ (business owner) | Chịu trách nhiệm về nhu cầu sử dụng và tính hợp lệ nghiệp vụ | Quản lý hệ thống hoặc trưởng đơn vị |
| Người yêu cầu (requester) | Khởi tạo yêu cầu và cung cấp thông tin, bằng chứng | Nhân viên, quản trị viên thiết bị, nhóm vận hành |
| Người xác nhận (identity verifier) | Kiểm tra nguồn và bằng chứng danh tính theo quy trình | Bộ phận nhân sự, bộ phận quản lý tài sản, đơn vị đăng ký |
| Người phê duyệt (approver) | Cho phép cấp chứng chỉ theo thẩm quyền | Chủ sở hữu dịch vụ hoặc người có quyền phê duyệt |
| CA / RA | Đơn vị hoặc chức năng tiếp nhận, xác minh và phát hành theo chính sách | Registration Authority và Certification Authority |
| Bên dựa vào chứng chỉ (relying party) | Sử dụng chứng chỉ để xác minh danh tính hoặc thuộc tính | Ứng dụng, đối tác, hệ thống xác thực |

**Chủ thể không nhất thiết là người yêu cầu.** Một quản trị viên có thể yêu cầu chứng chỉ cho máy chủ, nhưng chủ thể trong chứng chỉ là máy chủ đó. Một nhà cung cấp dịch vụ có thể gửi yêu cầu cho nhân viên, nhưng điều đó không tự chứng minh nhân viên đồng ý hoặc được phép đại diện tổ chức.

**Chủ sở hữu nghiệp vụ không nhất thiết là chủ thể.** Quản lý hệ thống có thể chịu trách nhiệm về chứng chỉ của một dịch vụ, nhưng chứng chỉ đại diện cho dịch vụ chứ không đại diện cho cá nhân quản lý.

Các vai trò này có thể được một số người kiêm nhiệm trong môi trường nhỏ, nhưng quyền hạn vẫn phải được xác định. Với chứng chỉ có ảnh hưởng lớn, nên tách người yêu cầu, người xác minh và người phê duyệt để giảm nguy cơ tự phê duyệt yêu cầu sai hoặc gian lận.

## 2. Xác định loại chủ thể trước khi thu thập bằng chứng

Phương pháp xác minh phụ thuộc vào loại danh tính cần chứng nhận. Một quy trình phù hợp cho nhân viên có thể không phù hợp với máy chủ hoặc pháp nhân.

| Loại chủ thể | Thông tin cần xác định | Nguồn xác nhận có thể phù hợp |
|---|---|---|
| Cá nhân | Danh tính pháp lý hoặc danh tính nội bộ, trạng thái quan hệ, vai trò và quyền đại diện | Hồ sơ nhân sự, giấy tờ định danh được phép, đơn vị đăng ký có thẩm quyền |
| Tổ chức / pháp nhân | Tên pháp lý, mã đăng ký, địa chỉ hoặc trạng thái tồn tại, người đại diện | Cơ quan đăng ký chính thức, hồ sơ pháp lý, người đại diện được xác minh |
| Thiết bị | Mã tài sản, loại thiết bị, đơn vị quản lý, trạng thái đăng ký và quyền kiểm soát khóa | Hệ thống quản lý tài sản, hồ sơ bàn giao, quy trình đăng ký thiết bị |
| Dịch vụ / workload | Tên dịch vụ, đơn vị sở hữu, phạm vi vận hành, môi trường và người chịu trách nhiệm | Danh mục dịch vụ, hồ sơ kiến trúc, chủ sở hữu nghiệp vụ, quy trình thay đổi |
| Máy chủ hoặc endpoint | Tên định danh, miền quản lý, mục đích kết nối và đơn vị vận hành | Danh mục tài sản, quản lý tên miền, hồ sơ cấp phát và xác nhận kiểm soát |

Không được suy ra danh tính chỉ từ một thuộc tính dễ thay đổi như địa chỉ mạng, tên hiển thị, tên máy do người gửi tự khai hoặc địa chỉ email chưa được xác minh. Mỗi thuộc tính cần một nguồn có thẩm quyền phù hợp với chính sách.

### Danh tính pháp lý và danh tính nội bộ

Một người có thể có danh tính pháp lý, mã nhân viên, tài khoản đăng nhập và vai trò nghiệp vụ. Những định danh này có thể liên kết với nhau nhưng không đồng nghĩa.

Ví dụ, chứng chỉ dành cho nhân viên nội bộ có thể dùng mã nhân viên làm định danh chính trong hệ thống quản trị, trong khi tên pháp lý được lưu trong hồ sơ nhân sự. Nếu chứng chỉ được dùng bên ngoài tổ chức, chính sách có thể yêu cầu một dạng định danh khác và mức xác minh cao hơn.

Tổ chức phải quy định định danh nào được đưa vào chứng chỉ, định danh nào chỉ lưu trong hệ thống quản lý và cách cập nhật khi tên, vai trò hoặc quan hệ lao động thay đổi.

## 3. Xác định chủ sở hữu và quyền yêu cầu cấp chứng chỉ

Trước khi xác minh bằng chứng, cần xác định người hoặc đơn vị nào có quyền yêu cầu chứng chỉ cho chủ thể đó. Điều này đặc biệt quan trọng với chứng chỉ thiết bị, máy chủ và dịch vụ vì người yêu cầu thường là quản trị viên hoặc nhà cung cấp thay mặt chủ thể.

Một quy trình xác định chủ sở hữu nên làm rõ:

1. Chủ thể thuộc đơn vị hoặc cá nhân nào?
2. Ai chịu trách nhiệm nghiệp vụ về việc sử dụng chứng chỉ?
3. Người yêu cầu có được chủ sở hữu ủy quyền không?
4. Ai có quyền xác nhận thông tin danh tính?
5. Ai có quyền phê duyệt mục đích, thời hạn và phạm vi sử dụng?
6. Ai sẽ nhận thông báo gia hạn, thu hồi hoặc sự cố?

Với thiết bị, chủ sở hữu nghiệp vụ có thể là đơn vị quản lý tài sản. Với dịch vụ, đó có thể là chủ sở hữu dịch vụ hoặc người chịu trách nhiệm vận hành. Với cá nhân, tổ chức cần xác định mối quan hệ giữa người đó và tổ chức cấp chứng chỉ.

Không nên chỉ dựa vào việc người yêu cầu có quyền truy cập hệ thống quản lý để kết luận họ có quyền đại diện chủ thể. Quyền truy cập kỹ thuật và thẩm quyền nghiệp vụ là hai điều khác nhau.

## 4. Xác định mục đích sử dụng trước khi chọn loại chứng chỉ

Mục đích sử dụng quyết định những thuộc tính và giới hạn cần có trong chứng chỉ. Một chứng chỉ dành cho xác thực máy chủ có yêu cầu khác với chứng chỉ ký số tài liệu hoặc xác thực client.

Các mục đích thường gặp:

- **Xác thực máy chủ:** giúp bên kết nối xác minh endpoint hoặc dịch vụ đang giao tiếp.
- **Xác thực client:** giúp máy chủ xác minh thiết bị, ứng dụng hoặc thành phần client theo chính sách.
- **Xác thực người dùng:** liên kết khóa với cá nhân theo quy trình xác minh người dùng phù hợp.
- **Ký số:** tạo chữ ký để xác minh nguồn gốc và tính toàn vẹn của dữ liệu.
- **Mã hóa hoặc bảo vệ dữ liệu:** dùng khóa theo cơ chế mật mã và chính sách được xác định.
- **Ký mã hoặc thành phần phần mềm:** xác nhận nguồn phát hành và tính toàn vẹn của sản phẩm.
- **Xác thực dịch vụ:** đại diện cho dịch vụ hoặc workload trong một miền tin cậy.

Một chứng chỉ có thể chứa nhiều mục đích theo chính sách, nhưng không nên cấp quyền sử dụng rộng hơn nhu cầu thực tế. Các trường Key Usage và Extended Key Usage (EKU) hỗ trợ giới hạn mục đích. Certificate Policies có thể thể hiện chính sách cấp phát áp dụng. Bên xác minh cần kiểm tra các trường này theo quy tắc của giao thức và hệ thống.

Ví dụ, một yêu cầu chỉ cần xác thực client không nên tự động nhận chứng chỉ có khả năng ký số tài liệu hoặc xác thực máy chủ nếu không có nhu cầu và phê duyệt riêng.

### Mục đích kỹ thuật và mục đích nghiệp vụ

Mục đích kỹ thuật mô tả cách khóa được sử dụng, chẳng hạn xác thực client hoặc ký dữ liệu. Mục đích nghiệp vụ giải thích vì sao chủ thể cần chứng chỉ, hệ thống nào phụ thuộc vào nó và hậu quả nếu chứng chỉ bị lạm dụng.

Một yêu cầu tốt cần cả hai. “Cần chứng chỉ để kết nối” chưa đủ nếu không xác định kết nối đến đâu, thuộc dịch vụ nào, ai chịu trách nhiệm và quyền gì sẽ được cấp dựa trên chứng chỉ.

## 5. Đánh giá nguồn xác nhận danh tính

Nguồn xác nhận là nơi cung cấp thông tin hoặc bằng chứng để xác minh chủ thể. Một nguồn đáng tin cần có thẩm quyền đối với thuộc tính đang xác minh, có khả năng cập nhật và có quy trình kiểm soát phù hợp.

Không có một nguồn duy nhất phù hợp cho mọi loại chủ thể. Ví dụ:

- Hồ sơ nhân sự có thể xác nhận một cá nhân đang có quan hệ lao động, nhưng không nhất thiết xác nhận người đó kiểm soát một tên miền.
- Cơ quan đăng ký pháp nhân có thể xác nhận tổ chức tồn tại và tên pháp lý, nhưng không nhất thiết xác nhận một người cụ thể có quyền yêu cầu chứng chỉ thay mặt tổ chức.
- Hệ thống quản lý tài sản có thể xác nhận thiết bị đã được đăng ký, nhưng cần bảo đảm dữ liệu được cập nhật và không do chính người yêu cầu tự ý sửa.
- Hồ sơ quản lý tên miền có thể hỗ trợ xác minh quyền kiểm soát tên, nhưng không tự xác minh quyền sở hữu thương hiệu hoặc quyền đại diện pháp lý.

Đánh giá một nguồn theo các tiêu chí:

| Tiêu chí | Câu hỏi cần trả lời |
|---|---|
| Thẩm quyền | Nguồn có thẩm quyền xác nhận đúng thuộc tính này không? |
| Tính độc lập | Nguồn có độc lập với người yêu cầu ở mức cần thiết không? |
| Độ mới | Dữ liệu được cập nhật khi danh tính hoặc quyền hạn thay đổi không? |
| Tính toàn vẹn | Có thể phát hiện sửa đổi trái phép hoặc giả mạo dữ liệu không? |
| Khả năng truy vết | Có ghi nhận ai xác minh, thời điểm và kết quả không? |
| Phạm vi | Nguồn xác nhận điều gì và không xác nhận điều gì? |
| Tính sẵn sàng | Khi nguồn không thể truy cập, quy trình có dừng hoặc dùng nguồn thay thế được phê duyệt không? |

### Không suy diễn vượt quá phạm vi nguồn

Một nguồn có thể đáng tin nhưng chỉ xác nhận một phần thông tin. Ví dụ, xác minh quyền kiểm soát một địa chỉ email chỉ chứng minh người yêu cầu có thể nhận thông điệp tại địa chỉ đó ở thời điểm kiểm tra. Nó không tự chứng minh danh tính pháp lý, quan hệ lao động hay quyền đại diện tổ chức.

Tương tự, một thử thách xác minh quyền kiểm soát tên miền có thể chứng minh khả năng kiểm soát tên miền theo cách thức thử thách. Nó không tự chứng minh chủ thể là một pháp nhân cụ thể hoặc có quyền dùng một thương hiệu.

Kết quả xác minh phải ghi rõ thuộc tính nào đã được xác nhận, nguồn nào được sử dụng và giới hạn của kết luận.

## 6. Thu thập và kiểm tra bằng chứng danh tính

Bằng chứng cần phù hợp với loại chủ thể, mục đích chứng chỉ và mức rủi ro. Quy trình nên xác định trước loại bằng chứng được chấp nhận, cách kiểm tra và điều kiện từ chối.

Một quy trình có thể gồm:

1. **Tiếp nhận yêu cầu:** ghi nhận chủ thể, người yêu cầu, chủ sở hữu nghiệp vụ, mục đích và loại chứng chỉ mong muốn.
2. **Kiểm tra thẩm quyền:** xác minh người yêu cầu có quyền đại diện chủ thể hoặc được ủy quyền.
3. **Đối chiếu nguồn:** kiểm tra thuộc tính chủ thể với nguồn có thẩm quyền, độc lập với thông tin tự khai khi cần.
4. **Xác minh quyền kiểm soát:** nếu chứng chỉ chứa tên miền, endpoint hoặc định danh cần kiểm soát, thực hiện thử thách phù hợp để chứng minh quyền kiểm soát.
5. **Đánh giá mâu thuẫn:** xử lý tên, mã định danh, trạng thái hoặc quyền hạn không khớp giữa các nguồn.
6. **Ghi nhận kết quả:** lưu bằng chứng tối thiểu, nguồn, người xác minh, thời điểm và kết luận.
7. **Phê duyệt:** chuyển yêu cầu cho đúng cấp có thẩm quyền theo chính sách.

Không nên coi việc người yêu cầu tải lên một tài liệu hoặc tự khai một tên định danh là bằng chứng đã được xác minh. Cần kiểm tra tính xác thực, nguồn phát hành và sự liên hệ giữa bằng chứng với đúng chủ thể.

### Xác minh qua kênh độc lập

Khi rủi ro yêu cầu, hãy xác minh qua kênh độc lập với thông tin liên hệ do người yêu cầu cung cấp. Ví dụ, không dùng duy nhất số điện thoại trong cùng một yêu cầu để gọi xác nhận yêu cầu đó. Có thể đối chiếu với hồ sơ đã được xác lập trước hoặc liên hệ đầu mối đã đăng ký.

Kênh độc lập giúp giảm nguy cơ kẻ tấn công kiểm soát cả yêu cầu và kênh xác nhận. Cần lựa chọn mức kiểm tra tương xứng với hậu quả nếu cấp nhầm chứng chỉ.

## 7. Áp dụng mức xác minh theo rủi ro

Không phải chứng chỉ nào cũng cần cùng mức kiểm tra. Mức xác minh nên dựa trên loại chủ thể, mục đích, khả năng gây ảnh hưởng và phạm vi tin cậy mà chứng chỉ mở ra.

| Mức rủi ro | Ví dụ | Kiểm soát thường cần |
|---|---|---|
| Thấp | Chứng chỉ thử nghiệm trong môi trường cô lập, không đại diện danh tính bên ngoài | Chủ sở hữu xác nhận, phạm vi rõ ràng, thời hạn ngắn |
| Trung bình | Chứng chỉ cho thiết bị nội bộ hoặc dịch vụ không xử lý dữ liệu nhạy cảm | Đối chiếu danh mục tài sản/dịch vụ, xác minh người yêu cầu và phê duyệt |
| Cao | Chứng chỉ người dùng có quyền truy cập dữ liệu nhạy cảm hoặc chứng chỉ dịch vụ quan trọng | Nguồn danh tính có thẩm quyền, xác minh độc lập, phê duyệt tách biệt, kiểm soát khóa và rà soát định kỳ |
| Rất cao | Chứng chỉ CA, ký số có giá trị pháp lý hoặc danh tính có quyền quản trị đặc biệt | Quy trình nhận diện tăng cường, kiểm soát nhiều bên, lưu bằng chứng, kiểm toán và bảo vệ khóa ở mức cao |

Bảng trên chỉ là khung tham khảo. Tổ chức phải định nghĩa mức rủi ro và kiểm soát theo pháp luật, tiêu chuẩn ngành, mô hình đe dọa và hậu quả thực tế.

Một nguyên tắc quan trọng là mức xác minh cần phù hợp với **mức bảo đảm mà bên dựa vào chứng chỉ sẽ suy ra**. Nếu chứng chỉ được dùng để cấp quyền rất cao, nguồn xác nhận yếu hoặc phê duyệt không độc lập sẽ tạo ra khoảng trống tin cậy.

## 8. Từ kết quả xác minh đến thuộc tính trong chứng chỉ

Sau khi xác minh, CA hoặc chức năng đăng ký cần quyết định thuộc tính nào được đưa vào chứng chỉ. Không phải mọi thông tin trong hồ sơ đều nên xuất hiện công khai.

Các trường có thể liên quan:

- **Subject:** tên hoặc định danh của chủ thể theo chính sách.
- **Subject Alternative Name (SAN):** các định danh bổ sung như tên DNS, URI, địa chỉ email hoặc định danh khác theo loại chứng chỉ.
- **Key Usage:** giới hạn hoạt động mật mã được phép.
- **Extended Key Usage:** giới hạn mục đích sử dụng theo ứng dụng hoặc giao thức.
- **Certificate Policies:** tham chiếu đến chính sách phát hành và mức bảo đảm áp dụng.
- **Validity:** thời hạn hiệu lực phù hợp với rủi ro và vòng đời chủ thể.
- **Basic Constraints:** xác định vai trò CA nếu chứng chỉ được cấp cho một CA.

Thông tin phải được chuyển từ kết quả xác minh sang chứng chỉ theo quy tắc rõ ràng. Không được sao chép tự do các trường do người yêu cầu gửi vào Subject hoặc SAN mà không kiểm tra. Nếu tên miền đã được xác minh, chỉ cấp các tên thuộc phạm vi đã chứng minh quyền kiểm soát và được chính sách cho phép.

### Tối thiểu hóa dữ liệu

Chứng chỉ thường được phân phối rộng hơn hồ sơ đăng ký. Vì vậy, chỉ đưa vào chứng chỉ những thuộc tính cần thiết cho bên xác minh. Các thông tin nhạy cảm như số giấy tờ định danh, địa chỉ riêng hoặc dữ liệu nội bộ không nên được đưa vào chứng chỉ nếu không có nhu cầu rõ ràng và cơ sở pháp lý phù hợp.

Bằng chứng chi tiết có thể được lưu trong hệ thống đăng ký với quyền truy cập hạn chế và thời hạn lưu trữ xác định. Chứng chỉ công khai không nên trở thành bản sao hồ sơ cá nhân.

## 9. Quy trình cấp chứng chỉ có kiểm soát

Một quy trình tổng thể có thể được chia thành các cổng quyết định. Mỗi cổng phải có tiêu chí đạt, người chịu trách nhiệm và bằng chứng lưu lại.

```mermaid
flowchart TD
    A[Nhận yêu cầu cấp chứng chỉ] --> B[Xác định chủ thể và người yêu cầu]
    B --> C{Có thẩm quyền yêu cầu?}
    C -- Không --> X[Từ chối và ghi nhận lý do]
    C -- Có --> D[Xác định chủ sở hữu và mục đích]
    D --> E[Chọn nguồn xác nhận phù hợp]
    E --> F[Kiểm tra bằng chứng và quyền kiểm soát]
    F --> G{Danh tính đủ tin cậy?}
    G -- Không --> X
    G -- Có --> H[Phê duyệt theo mức rủi ro]
    H --> I{Được phê duyệt?}
    I -- Không --> X
    I -- Có --> J[Áp dụng profile và phát hành]
    J --> K[Thông báo, ghi nhận và theo dõi vòng đời]
```

Các cổng này giúp tránh việc CA phát hành ngay khi nhận được một yêu cầu có định dạng hợp lệ. Một yêu cầu kỹ thuật hợp lệ chưa chắc đã có chủ sở hữu, mục đích hợp lệ hoặc bằng chứng danh tính đầy đủ.

### Phân tách nhiệm vụ

Với chứng chỉ quan trọng, nên phân tách các chức năng:

- Người yêu cầu không tự phê duyệt yêu cầu của mình.
- Người xác minh bằng chứng không tự ý thay đổi profile phát hành.
- Người vận hành CA chỉ phát hành khi các điều kiện và phê duyệt đã được ghi nhận.
- Thay đổi chính sách, mẫu chứng chỉ hoặc quyền CA cần quy trình quản lý thay đổi riêng.

Phân tách nhiệm vụ giảm nguy cơ gian lận nội bộ và lỗi thao tác. Nếu tổ chức nhỏ không thể tách hoàn toàn vai trò, cần có kiểm soát bù như phê duyệt hai người, rà soát sau cấp và nhật ký không thể sửa tùy tiện.

## 10. Ví dụ thực tế theo loại chủ thể

### 10.1. Cấp chứng chỉ cho nhân viên

Một nhân viên cần chứng chỉ để xác thực với dịch vụ nội bộ.

- Chủ thể: cá nhân có mã nhân viên.
- Người yêu cầu: nhân viên hoặc bộ phận hỗ trợ được ủy quyền.
- Chủ sở hữu nghiệp vụ: đơn vị quản lý tài khoản hoặc quản lý trực tiếp theo chính sách.
- Nguồn xác nhận: hồ sơ nhân sự có trạng thái đang hoạt động và quy trình xác minh danh tính phù hợp.
- Mục đích: xác thực người dùng trong phạm vi dịch vụ xác định.
- Phê duyệt: theo quy định của đơn vị quản lý danh tính.

Nếu nhân viên đã nghỉ việc, nguồn nhân sự phải phản ánh trạng thái đó và quy trình cần chặn cấp mới hoặc thu hồi chứng chỉ liên quan. Chứng chỉ còn hạn không làm quan hệ lao động tiếp tục hợp lệ.

### 10.2. Cấp chứng chỉ cho máy chủ

Một nhóm vận hành yêu cầu chứng chỉ xác thực máy chủ cho dịch vụ nội bộ.

- Chủ thể: endpoint hoặc dịch vụ được định danh.
- Người yêu cầu: quản trị viên vận hành.
- Chủ sở hữu nghiệp vụ: chủ sở hữu dịch vụ.
- Nguồn xác nhận: danh mục dịch vụ, danh mục tài sản và cơ chế chứng minh quyền kiểm soát tên định danh.
- Mục đích: xác thực máy chủ trong một phạm vi giao tiếp xác định.
- Phê duyệt: chủ sở hữu dịch vụ và quy trình quản lý thay đổi.

Nếu người yêu cầu có quyền quản trị máy chủ nhưng không được chủ sở hữu dịch vụ ủy quyền, yêu cầu vẫn cần bị giữ lại để xác minh thẩm quyền.

### 10.3. Cấp chứng chỉ cho thiết bị

Một thiết bị đầu cuối được đăng ký để kết nối vào mạng hoặc dịch vụ của tổ chức.

- Chủ thể: thiết bị với mã định danh đã đăng ký.
- Người yêu cầu: đơn vị cấp phát hoặc hệ thống đăng ký thiết bị.
- Chủ sở hữu: đơn vị quản lý tài sản.
- Nguồn xác nhận: hồ sơ mua sắm, bàn giao và hệ thống quản lý thiết bị.
- Mục đích: xác thực thiết bị; không tự động đại diện cho người đang sử dụng.
- Phê duyệt: theo chính sách quản lý endpoint.

Nếu thiết bị bị mất hoặc thanh lý, chủ sở hữu phải kích hoạt quy trình thu hồi chứng chỉ và vô hiệu hóa quyền kết nối tương ứng.

### 10.4. Cấp chứng chỉ cho tổ chức

Một pháp nhân cần chứng chỉ ký hoặc xác thực trong giao dịch với đối tác.

- Chủ thể: tổ chức theo tên pháp lý và định danh được chấp nhận.
- Người yêu cầu: người đại diện hoặc người được ủy quyền.
- Nguồn xác nhận: cơ quan đăng ký pháp nhân và tài liệu chứng minh thẩm quyền đại diện.
- Mục đích: ký hoặc xác thực theo thỏa thuận.
- Phê duyệt: người có thẩm quyền theo quy chế tổ chức.

Việc xác nhận tổ chức tồn tại không tự xác nhận người gửi yêu cầu có quyền đại diện tổ chức. Cần kiểm tra cả hai lớp thông tin.

## 11. Xử lý thay đổi danh tính và sự kiện vòng đời

Thông tin đã đúng tại thời điểm cấp có thể trở nên lỗi thời. Chứng chỉ không tự cập nhật khi chủ thể đổi tên, chuyển đơn vị, thay đổi quyền hoặc không còn tồn tại.

Tổ chức cần xác định sự kiện nào phải dẫn đến đánh giá lại, gia hạn, phát hành mới hoặc thu hồi:

| Sự kiện | Câu hỏi cần xem xét | Hành động có thể cần |
|---|---|---|
| Cá nhân đổi tên | Định danh trong chứng chỉ còn đúng và phù hợp chính sách không? | Cập nhật hồ sơ, cấp lại nếu thuộc tính chứng chỉ thay đổi |
| Nhân viên chuyển đơn vị | Mục đích và quyền truy cập có thay đổi không? | Rà soát chủ sở hữu, quyền và profile |
| Nhân viên nghỉ việc | Cá nhân còn được phép sử dụng chứng chỉ không? | Khóa tài khoản, thu hồi chứng chỉ hoặc vô hiệu hóa theo chính sách |
| Thiết bị đổi chủ hoặc thanh lý | Khóa và định danh cũ còn được phép không? | Thu hồi, xóa dữ liệu khóa theo quy trình và đăng ký lại nếu cần |
| Dịch vụ chuyển chủ sở hữu | Ai chịu trách nhiệm về tên, khóa và vận hành hiện tại? | Xác nhận chủ sở hữu mới và đánh giá lại yêu cầu |
| Tên miền hết quyền kiểm soát | Chủ thể còn có quyền dùng tên trong chứng chỉ không? | Thu hồi hoặc thay chứng chỉ |
| Tổ chức giải thể hoặc đổi tên pháp lý | Danh tính được chứng nhận còn chính xác không? | Xác minh hồ sơ mới và xử lý chứng chỉ đang lưu hành |
| Mục đích sử dụng thay đổi | Key Usage/EKU và chính sách còn phù hợp không? | Cấp chứng chỉ mới theo profile phù hợp |

Gia hạn không nên chỉ là thao tác kéo dài ngày hết hạn. Nếu danh tính, chủ sở hữu, mục đích hoặc nguồn xác nhận đã thay đổi, cần thực hiện đánh giá lại trước khi gia hạn.

## 12. Hồ sơ xác minh, bảo vệ dữ liệu và khả năng kiểm toán

Hồ sơ cấp chứng chỉ cần đủ để chứng minh rằng quyết định đã tuân theo chính sách. Tuy nhiên, lưu quá nhiều dữ liệu cá nhân cũng tạo rủi ro riêng.

Một hồ sơ có thể ghi:

- Mã yêu cầu và thời điểm tiếp nhận.
- Loại chủ thể, định danh được xác minh và mục đích.
- Người yêu cầu, chủ sở hữu nghiệp vụ và người phê duyệt.
- Nguồn xác nhận và thuộc tính nguồn đã xác nhận.
- Loại bằng chứng, kết quả kiểm tra và thời điểm xác minh.
- Quyết định cấp, từ chối hoặc yêu cầu bổ sung.
- Profile, chính sách và thời hạn chứng chỉ được áp dụng.
- Định danh chứng chỉ sau khi phát hành và liên kết với hồ sơ yêu cầu.

Không lưu khóa riêng, bí mật xác thực hoặc dữ liệu vượt quá nhu cầu. Tài liệu định danh nhạy cảm cần được bảo vệ bằng quyền truy cập tối thiểu, mã hóa khi lưu trữ phù hợp, thời hạn lưu giữ và quy trình xóa. Nhật ký kiểm toán nên đủ để truy vết ai đã thực hiện bước nào mà không làm lộ dữ liệu bí mật.

Nếu nguồn xác nhận không thể truy cập, hồ sơ cần ghi rõ quy trình đã dừng hoặc nguồn thay thế được phê duyệt đã sử dụng. Không được đánh dấu xác minh thành công chỉ vì hệ thống không nhận được phản hồi lỗi.

## 13. Những sai lầm thường gặp khi cấp chứng chỉ

| Sai lầm | Hậu quả | Kiểm soát cần có |
|---|---|---|
| Dùng thông tin tự khai làm bằng chứng duy nhất | Có thể cấp chứng chỉ cho danh tính giả | Đối chiếu nguồn có thẩm quyền |
| Nhầm người yêu cầu với chủ thể | Chứng chỉ đại diện sai cá nhân hoặc thiết bị | Ghi rõ các vai trò và quyền đại diện |
| Xác minh tổ chức nhưng không xác minh người đại diện | Người không có thẩm quyền có thể nhận chứng chỉ | Kiểm tra tư cách và ủy quyền |
| Cấp chứng chỉ không có mục đích cụ thể | Phạm vi sử dụng rộng và khó kiểm soát | Yêu cầu mục đích nghiệp vụ và kỹ thuật |
| Coi kiểm soát tên miền là xác minh pháp nhân | Suy diễn sai về quyền sở hữu hoặc đại diện | Ghi rõ thuộc tính mà thử thách chỉ xác nhận |
| Cấp EKU hoặc Key Usage quá rộng | Chứng chỉ có thể được dùng ngoài nhu cầu | Dùng profile tối thiểu theo mục đích |
| Người yêu cầu tự phê duyệt | Tăng nguy cơ gian lận và sai sót | Phân tách nhiệm vụ hoặc kiểm soát bù |
| Không rà soát khi chủ thể thay đổi | Chứng chỉ chứa thông tin lỗi thời | Liên kết với sự kiện vòng đời |
| Lưu hồ sơ quá mức | Tăng nguy cơ lộ dữ liệu cá nhân | Tối thiểu hóa và giới hạn thời gian lưu |
| Gia hạn tự động không đánh giá lại | Duy trì chứng chỉ cho chủ thể không còn hợp lệ | Xác minh lại trạng thái, chủ sở hữu và mục đích |

## 14. Ma trận kiểm thử chính sách cấp phát

Một quy trình cấp chứng chỉ cần kiểm thử cả trường hợp hợp lệ và trường hợp phải từ chối.

| Trường hợp | Thiết lập | Kết quả mong đợi |
|---|---|---|
| Chủ thể và nguồn xác nhận hợp lệ | Thông tin khớp nguồn có thẩm quyền, đúng mục đích và có phê duyệt | Được phép phát hành theo profile |
| Người yêu cầu không có thẩm quyền | Không có ủy quyền hoặc không thuộc vai trò được phép | Từ chối hoặc yêu cầu xác minh bổ sung |
| Nguồn xác nhận không có thẩm quyền | Dùng thông tin từ nguồn không đủ thẩm quyền cho thuộc tính cần xác nhận | Không đánh dấu xác minh thành công |
| Thông tin mâu thuẫn | Tên hoặc mã định danh khác nhau giữa các nguồn | Tạm dừng, điều tra và xử lý sai lệch |
| Không chứng minh được quyền kiểm soát tên | Chủ thể yêu cầu định danh không thuộc phạm vi kiểm soát | Không cấp định danh đó |
| Mục đích không rõ | Không xác định được dịch vụ hoặc hành động cần chứng chỉ | Yêu cầu bổ sung, không chọn profile tùy tiện |
| Profile vượt nhu cầu | EKU hoặc Key Usage rộng hơn mục đích được phê duyệt | Từ chối hoặc thu hẹp profile |
| Người yêu cầu tự phê duyệt | Cùng một vai trò thực hiện yêu cầu và phê duyệt trái chính sách | Chặn hoặc yêu cầu kiểm soát bù |
| Chủ thể đã chấm dứt | Tài khoản, thiết bị hoặc pháp nhân không còn trạng thái hợp lệ | Từ chối cấp mới hoặc xử lý thu hồi |
| Nguồn xác nhận không khả dụng | Không thể truy vấn nguồn chính và chưa có nguồn thay thế được phê duyệt | Dừng an toàn, không bỏ qua xác minh |
| Hồ sơ chứa dữ liệu dư thừa | Thu thập thông tin không cần cho quyết định | Loại bỏ dữ liệu không cần và rà soát quyền lưu |
| Gia hạn sau thay đổi vai trò | Chủ thể hoặc mục đích đã thay đổi kể từ lần cấp trước | Xác minh lại và chọn profile phù hợp |

Ngoài kết quả cấp phát, cần kiểm tra khả năng truy vết: hồ sơ có cho biết ai yêu cầu, ai xác minh, nguồn nào được dùng, ai phê duyệt và profile nào được áp dụng không?

## 15. Checklist trước khi phát hành

Trước khi chuyển yêu cầu sang CA để phát hành, người chịu trách nhiệm nên xác nhận:

1. Chủ thể được xác định rõ và đúng loại danh tính.
2. Người yêu cầu có quyền yêu cầu hoặc có ủy quyền hợp lệ.
3. Chủ sở hữu nghiệp vụ đã được xác định.
4. Mục đích nghiệp vụ và kỹ thuật được mô tả cụ thể.
5. Nguồn xác nhận có thẩm quyền đối với từng thuộc tính cần kiểm tra.
6. Bằng chứng đã được kiểm tra và không còn mâu thuẫn chưa xử lý.
7. Quyền kiểm soát tên hoặc định danh đã được chứng minh khi cần.
8. Mức xác minh tương xứng với rủi ro và mức tin cậy mà bên sử dụng sẽ dựa vào.
9. Profile, Subject, SAN, Key Usage, EKU và Certificate Policies phù hợp với mục đích.
10. Người phê duyệt có thẩm quyền và không vi phạm quy tắc phân tách nhiệm vụ.
11. Hồ sơ và nhật ký được lưu ở mức cần thiết, bảo vệ dữ liệu nhạy cảm.
12. Có chủ sở hữu, thời hạn, quy trình gia hạn, thay đổi và thu hồi sau phát hành.

Nếu một điều kiện quan trọng chưa đạt, yêu cầu nên được giữ lại hoặc từ chối theo chính sách. Áp lực tiến độ không phải là lý do để bỏ qua xác minh danh tính.

## Kết luận

Cấp chứng chỉ an toàn bắt đầu bằng việc xác định đúng chủ thể, chủ sở hữu, người yêu cầu và mục đích sử dụng. Mỗi thuộc tính được chứng nhận phải có nguồn xác nhận phù hợp với thẩm quyền và mức rủi ro. Quy trình cần phân tách xác minh, phê duyệt và phát hành, đồng thời ghi nhận bằng chứng đủ để kiểm toán mà vẫn bảo vệ dữ liệu.

CA không chỉ ký một yêu cầu có định dạng hợp lệ. CA và chức năng đăng ký phải bảo đảm rằng danh tính được chứng nhận có căn cứ, mục đích được cho phép và phạm vi chứng chỉ phù hợp. Khi những quyết định này được duy trì qua toàn bộ vòng đời, chứng chỉ mới trở thành một cơ sở tin cậy có ý nghĩa đối với các bên sử dụng.
