# Xác minh độ tuổi phù hợp

## 1. Đặt vấn đề: cần biết độ tuổi đến mức nào?

Một nền tảng học tập dành cho nhiều lứa tuổi muốn phân biệt trải nghiệm cho trẻ nhỏ và học sinh lớn hơn. Một dịch vụ có tính năng cộng đồng cần áp dụng các biện pháp an toàn cho người dùng chưa thành niên. Một dịch vụ có nội dung giới hạn độ tuổi phải kiểm soát quyền truy cập theo quy định áp dụng. Ba sản phẩm đều phải quan tâm đến tuổi của người dùng, nhưng **không nhất thiết phải thu thập cùng một loại dữ liệu hoặc dùng cùng một phương pháp xác minh**.

Nếu chỉ cần biết người dùng có đạt ngưỡng tuổi để sử dụng một tính năng, việc lưu ảnh giấy tờ tùy thân, số định danh, ngày sinh đầy đủ hoặc hình ảnh khuôn mặt có thể tạo ra rủi ro quyền riêng tư lớn hơn nhu cầu ban đầu. Ngược lại, nếu tính năng có rủi ro cao đối với trẻ em hoặc chịu yêu cầu xác minh cụ thể, một ô đánh dấu “Tôi đã đủ tuổi” có thể không bảo đảm mức tin cậy cần thiết.

**Xác minh độ tuổi phù hợp** là việc lựa chọn và triển khai các biện pháp xác định hoặc đánh giá người dùng có thuộc nhóm tuổi cần thiết hay không, với **mức độ bảo đảm tương xứng với rủi ro, mục đích và yêu cầu áp dụng**, đồng thời chỉ xử lý dữ liệu cá nhân tối thiểu. Trong tài liệu quốc tế, khái niệm rộng hơn thường được gọi là **age assurance**.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, bài học này thuộc chương **Trẻ em và dữ liệu nhạy cảm**, gắn với bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu: xác định mục đích, giảm thu thập, thông báo minh bạch, Privacy by Design, chia sẻ có kiểm soát, lưu giữ/xóa dữ liệu, thực hiện quyền của chủ thể dữ liệu và đánh giá tác động quyền riêng tư.

### Sau bài học, người học có thể

- Phân biệt tự khai độ tuổi, ước lượng độ tuổi, xác minh dựa trên bằng chứng và cơ chế xác nhận của cha mẹ/người giám hộ.
- Chọn mức bảo đảm phù hợp với tính năng thay vì thu thập giấy tờ cho mọi người dùng.
- Thiết kế API trả lời câu hỏi “đạt ngưỡng tuổi chưa?” mà hạn chế tiết lộ ngày sinh hoặc danh tính.
- Nhận diện rủi ro về sai số, phân biệt đối xử, thu thập quá mức, theo dõi chéo dịch vụ và lạm dụng dữ liệu trẻ em.
- Lập chính sách lưu giữ, xóa, xử lý ngoại lệ và kiểm thử cho quy trình xác minh độ tuổi.

## 2. Thuật ngữ: age assurance không chỉ là nhập ngày sinh

| Khái niệm | Mô tả | Giới hạn |
| --- | --- | --- |
| **Age assurance** | Tên gọi chung cho các phương pháp đánh giá một người có thuộc nhóm tuổi hoặc đáp ứng yêu cầu tuổi không | Bao gồm nhiều mức độ tin cậy; không phải phương pháp nào cũng xác minh chính xác tuổi |
| **Age declaration** (tự khai) | Người dùng tự nhập tuổi, năm sinh, ngày sinh hoặc chọn nhóm tuổi | Dễ dùng, ít tốn kém; có thể khai không chính xác |
| **Age estimation** (ước lượng) | Hệ thống suy đoán nhóm tuổi bằng mô hình hoặc tín hiệu, chẳng hạn biểu hiện hình ảnh nếu được phép | Có sai số, rủi ro thiên lệch, xử lý dữ liệu nhạy cảm; không mặc nhiên xác định đúng tuổi |
| **Age verification** (xác minh) | Sử dụng nguồn bằng chứng hoặc dịch vụ tin cậy để xác nhận yêu cầu độ tuổi cụ thể | Mức bảo đảm phụ thuộc nguồn, cách kiểm tra, thời điểm và khả năng giả mạo |
| **Age threshold** (ngưỡng tuổi) | Điều kiện tuổi để dùng tính năng, đồng ý với một loại xử lý hoặc tiếp cận dịch vụ | Phụ thuộc quy định áp dụng, sản phẩm và mục đích; không có một ngưỡng chung cho mọi trường hợp |
| **Parental/guardian consent** | Sự đồng ý hoặc cho phép của người có thẩm quyền theo bối cảnh áp dụng | Khác với việc xác minh trẻ bao nhiêu tuổi và khác với việc đơn thuần người lớn đánh dấu một ô |
| **Age band** (nhóm tuổi) | Kết quả như “dưới ngưỡng”, “đạt ngưỡng”, hoặc một dải tuổi | Có thể đủ cho quyết định tính năng mà không cần lưu ngày sinh |

Một người dùng có thể **đủ tuổi cho tính năng A** nhưng **chưa đủ tuổi cho tính năng B**, vì yêu cầu tuổi và rủi ro khác nhau. Trong nhiều trường hợp, điều hệ thống cần biết chỉ là một điều kiện, chẳng hạn “đã đáp ứng ngưỡng tuổi của chức năng này”, không phải ngày sinh chính xác.

**Xác minh tuổi không đồng nghĩa xác minh danh tính.** Một bằng chứng đủ tuổi có thể xác nhận điều kiện tuổi mà không tiết lộ tên hoặc mã định danh cho website. Ngược lại, việc có tên và ảnh trên tài liệu không tự động chứng minh người đang sử dụng chính là chủ tài liệu nếu quy trình xác thực nguồn bằng chứng không phù hợp.

## 3. Vì sao trẻ em cần một cách tiếp cận thận trọng?

Trẻ em có thể khó đánh giá hậu quả lâu dài của việc chia sẻ dữ liệu, khó nhận biết hoạt động theo dõi hoặc ít khả năng phản đối các thiết kế gây áp lực. Một quy trình xác minh tuổi thiếu cân nhắc có thể khiến trẻ cung cấp thêm thông tin nhạy cảm chỉ để sử dụng một tính năng đơn giản.

Những rủi ro đặc trưng gồm:

1. **Thu thập quá mức:** yêu cầu ảnh giấy tờ hoặc khuôn mặt cho mọi lượt truy cập dù chỉ cần phân biệt hai nhóm tuổi.
2. **Liên kết danh tính không cần thiết:** dùng cùng mã xác minh tuổi trên nhiều ứng dụng, từ đó theo dõi người dùng xuyên dịch vụ.
3. **Rò rỉ bằng chứng:** ảnh giấy tờ, ngày sinh, thông tin người giám hộ và kết quả xác minh được lưu trong logs, backup hoặc bên thứ ba.
4. **Sai số và bất công:** người có vẻ ngoài trẻ hơn, môi trường ánh sáng kém hoặc thiết bị cũ có thể bị đánh giá nhầm; trẻ không có giấy tờ phù hợp cũng có thể bị loại trừ.
5. **Thiết kế ép buộc:** người dùng phải khai nhiều dữ liệu hoặc chấp thuận mục đích quảng cáo mới được tiếp cận dịch vụ.
6. **Mơ hồ về người giám hộ:** coi bất kỳ người lớn nào tự xưng là phụ huynh đều có thẩm quyền mà không kiểm tra theo mức cần thiết.

Vì thế, chọn cách xác minh tuổi là một quyết định **an toàn sản phẩm và quyền riêng tư**, không chỉ là một trường dữ liệu trong biểu mẫu đăng ký.

## 4. Bắt đầu từ mục đích, ngưỡng tuổi và rủi ro

Trước khi chọn SDK xác minh, nhóm sản phẩm phải xác định:

- **Tính năng nào** thực sự cần áp dụng điều kiện tuổi?
- **Vì sao** cần giới hạn: luật áp dụng, an toàn trẻ em, quy tắc dịch vụ, điều kiện đồng ý cho xử lý dữ liệu hay quản lý nội dung?
- **Ngưỡng nào** áp dụng cho chức năng này, ở khu vực pháp lý và bối cảnh cụ thể?
- **Điều gì xảy ra khi xác minh sai** theo cả hai chiều: trẻ được cấp quyền quá mức hoặc người đủ điều kiện bị từ chối?
- **Kết quả tối thiểu** cần trả về là gì: đạt ngưỡng, chưa đạt, hay chưa đủ bằng chứng?
- **Ai** được xử lý bằng chứng, **giữ bao lâu**, **chia sẻ tới đâu** và người dùng có lựa chọn thay thế nào?

Ngưỡng tuổi trong các quy định có thể khác nhau giữa các quốc gia, nhóm dịch vụ, loại dữ liệu và mục đích xử lý. Phải kiểm tra nguồn pháp lý, quy định ngành, chính sách nền tảng hiện hành và ý kiến đơn vị chuyên trách khi xác lập chính sách. **Các độ tuổi 13, 16 hay 18 xuất hiện trong ví dụ sau chỉ mang tính minh họa thiết kế, không phải ngưỡng pháp lý áp dụng mặc định.**

### Ma trận nhu cầu minh họa

| Bối cảnh | Mục tiêu | Phương án có thể xem xét | Điều cần tránh |
| --- | --- | --- | --- |
| Trang thông tin chung phù hợp mọi lứa tuổi | Cung cấp nội dung phổ thông | Không cần thu thập tuổi nếu không có mục đích cần thiết | Bắt mọi khách truy cập nộp ngày sinh |
| Cá nhân hóa nội dung học theo nhóm tuổi | Chọn nội dung phù hợp khả năng học | Người dùng/chăm sóc chọn nhóm tuổi, quy trình điều chỉnh phù hợp | Lưu giấy tờ hoặc định danh trẻ chỉ để chọn mức bài |
| Tính năng tương tác có thể gây rủi ro | Áp biện pháp an toàn và điều kiện truy cập | Xác định nhóm tuổi và mức bảo đảm dựa trên rủi ro, kết hợp bảo vệ nội dung | Chỉ dựa vào checkbox nếu rủi ro và yêu cầu áp dụng đòi mức cao hơn |
| Tính năng bị hạn chế tuổi theo quy định áp dụng | Chỉ cho phép người đáp ứng điều kiện | Xác minh đủ tin cậy theo nghĩa vụ và rủi ro | Cho phép bỏ qua kiểm tra chỉ bằng thay đổi UI |
| Quy trình cần sự đồng ý của người giám hộ | Ghi nhận người có thẩm quyền và phạm vi chấp thuận | Luồng đồng ý riêng với kiểm tra phù hợp | Coi xác minh tuổi của trẻ là đã có đồng ý của phụ huynh |

Mức bảo đảm nên tăng khi hậu quả của quyết định sai tăng. Đồng thời, ngay cả quy trình có mức bảo đảm cao vẫn phải hạn chế xử lý dữ liệu ngoài mục đích đã định.

## 5. Các phương pháp xác minh và đánh đổi

| Phương pháp | Lợi ích | Rủi ro / hạn chế | Hoàn cảnh cân nhắc |
| --- | --- | --- | --- |
| Chọn nhóm tuổi hoặc tự khai | Ít ma sát, có thể tránh thu ngày sinh đầy đủ | Có thể khai sai; độ tin cậy thấp | Cá nhân hóa rủi ro thấp, khi không cần mức đảm bảo cao |
| Nhập năm sinh hoặc ngày sinh | Có thể tính điều kiện tuổi và ngưỡng thay đổi theo thời gian | Dữ liệu cá nhân chính xác hơn mức cần thiết; tự khai vẫn không chắc đúng | Chỉ khi việc tính tuổi chính xác thực sự cần và có căn cứ |
| Xác nhận thuộc nhóm tuổi từ nguồn đáng tin | Chỉ cung cấp kết quả “đạt ngưỡng”, không cần lộ ngày sinh cho dịch vụ | Phải kiểm tra nguồn, chứng cứ, tính ràng buộc phiên và bên cung cấp | Khi cần mức tin cậy cao và hỗ trợ công nghệ phù hợp |
| Xác minh bằng giấy tờ | Có thể kiểm tra ngày sinh theo nguồn chứng cứ | Rủi ro cao với ảnh, mã định danh và tài liệu trẻ em; nguy cơ loại trừ người không có giấy tờ | Chỉ khi tương xứng, cần thiết và có quy trình bảo vệ chặt |
| Ước lượng độ tuổi bằng hình ảnh | Có thể không cần giấy tờ trong một số thiết kế | Sai số, thiên lệch, xử lý ảnh khuôn mặt; có thể không đáp ứng mức bảo đảm cần thiết | Chỉ sau đánh giá rủi ro riêng, phương án thay thế và cơ sở phù hợp |
| Xác nhận qua tài khoản có thiết lập gia đình | Giảm bước lặp lại khi nguồn có quan hệ xác minh phù hợp | Tài khoản có thể dùng chung; quyền người giám hộ và chất lượng nguồn cần kiểm tra | Khi nền tảng hỗ trợ và điều kiện xác minh được hiểu rõ |
| Sử dụng kết quả xác minh trước đó với thời hạn | Ít yêu cầu người dùng xác minh lại | Nguy cơ liên kết lâu dài, sai phạm vi hoặc hết hạn | Khi token giới hạn mục đích, người nhận và thời gian |

Không có phương pháp luôn tốt nhất. Một bằng chứng xác minh từ nhà cung cấp ngoài có thể phù hợp với chức năng hạn chế tuổi, nhưng nhà cung cấp đó không nên được mặc nhiên nhận dữ liệu về mọi hành vi người dùng sau xác minh.

### 5.1. Tự khai tuổi khác với xác minh tuổi

Nếu người dùng nhập “18 tuổi” và server lưu nguyên giá trị đó, hệ thống mới nhận **lời khai**. Không nên gắn nhãn kết quả là verified chỉ vì dữ liệu được gửi qua HTTPS hoặc được lưu trên máy chủ.

Nếu tự khai là đủ cho mục đích rủi ro thấp, hãy đặt tên và hiển thị đúng độ tin cậy, chẳng hạn **ageBandDeclared**. Nếu phải xác minh, cần bước bổ sung có thể đưa ra một **ageClaimVerified** từ nguồn phù hợp.

### 5.2. Ước lượng tuổi không phải kết quả tuyệt đối

Mô hình ước lượng độ tuổi có thể bị ảnh hưởng bởi điều kiện thiết bị, hình ảnh, ánh sáng và sự khác biệt giữa nhóm người dùng. Kết quả dạng “ước lượng khoảng 15–19 tuổi” không chứng minh người đó đã đủ 18 tuổi. Cần xác định ngưỡng sai số, tình huống không chắc chắn, cách chuyển sang phương án thay thế và cơ chế phản hồi.

Nếu sử dụng hình ảnh khuôn mặt, cần đánh giá kỹ xử lý hình ảnh và dữ liệu có thể nhạy cảm, việc lưu ảnh/mẫu dẫn xuất, bên thứ ba xử lý, nguy cơ kết hợp nhận diện danh tính và thời hạn xóa. Không mặc định mọi xử lý ảnh đều là cùng một loại xử lý sinh trắc học theo mọi quy định; vai trò và phân loại pháp lý phải được đánh giá cụ thể.

## 6. Nguyên tắc tối thiểu hóa: chứng minh điều kiện, hạn chế lấy dữ liệu gốc

Một kiến trúc tốt thường tách **bằng chứng** khỏi **kết quả quyết định**.

Người dùng có thể cung cấp bằng chứng cho đơn vị xác minh đáng tin theo cách đã được đánh giá. Đơn vị cung cấp dịch vụ chỉ nhận một xác nhận có phạm vi phù hợp, ví dụ “đáp ứng ngưỡng 16 tuổi cho tính năng này”, thay vì nhận họ tên, số giấy tờ và ngày sinh chính xác.

~~~mermaid
flowchart TD
    U[Người dùng yêu cầu tính năng] --> A[API tra chính sách tuổi theo tính năng]
    A --> B{Có cần xác minh?}
    B -->|Không| C[Áp bảo vệ mặc định phù hợp]
    B -->|Có| D[Khởi tạo quy trình xác minh]
    D --> E[Bên xác minh được đánh giá hoặc cơ chế nội bộ]
    E --> F[Trả khẳng định độ tuổi phạm vi hẹp]
    F --> G[Server kiểm tra chữ ký, nguồn, ràng buộc, thời hạn]
    G --> H{Đạt yêu cầu?}
    H -->|Đạt| I[Chỉ cấp quyền tính năng tương ứng]
    H -->|Chưa rõ| J[Đề xuất cách xác minh khác]
    H -->|Không đạt| K[Trải nghiệm an toàn/giới hạn phù hợp]
    G --> L[Không lưu bằng chứng gốc nếu không cần]
    L --> M[Áp chính sách retention và xóa]
~~~

**Thiết kế tối thiểu hóa** cần xem toàn bộ luồng:

1. Client chỉ yêu cầu kiểm tra điều kiện cho một tính năng xác định.
2. Server chọn ngưỡng và mức bảo đảm theo cấu hình tin cậy, không nhận ngưỡng do client tự đặt.
3. Hệ thống xác minh chỉ thu dữ liệu đúng mức cần thiết; tránh thu giấy tờ cho mục đích chỉ cần nhóm tuổi.
4. Server nhận kết quả **đạt ngưỡng**, **không đạt** hoặc **chưa xác định** cùng metadata kiểm chứng phù hợp.
5. Server chỉ cấp quyền sử dụng tính năng, không mặc nhiên mở rộng sang tính năng khác hoặc hoạt động theo dõi.
6. Bằng chứng thô, token, bản ghi tạm và trạng thái được xử lý theo hạn lưu và mục đích riêng.

## 7. Thiết kế chính sách tuổi theo từng tính năng

Không nên viết cố định một lệnh **if (age >= 18)** cho toàn bộ hệ thống. Chính sách phải xác định theo tính năng, nơi áp dụng, căn cứ và mức bảo đảm.

Ví dụ bảng chính sách **giả định**:

| Tính năng | Nhóm người dùng dự kiến | Điều kiện tuổi minh họa | Độ tin cậy cần thiết |
| --- | --- | --- | --- |
| Đọc nội dung phổ thông | Mọi lứa tuổi nếu phù hợp | Không yêu cầu xác minh | Không thu tuổi |
| Gợi ý bài học theo nhóm | Học sinh | Tự khai nhóm tuổi khi đủ mục đích | Thấp; gắn đúng nhãn “tự khai” |
| Giao tiếp cộng đồng có giới hạn | Nhóm tuổi được xác định trong chính sách sản phẩm | Ngưỡng do quy định và đánh giá rủi ro xác lập | Tùy rủi ro; có điều khiển an toàn bổ sung |
| Chức năng có giới hạn độ tuổi | Người vượt ngưỡng hợp lệ | Ví dụ 18 trong bối cảnh giả định | Mức bảo đảm cao hơn theo nghĩa vụ |
| Tạo tài khoản cho trẻ với sự đồng ý cần thiết | Người dùng thuộc phạm vi luật yêu cầu người giám hộ | Ngưỡng theo quy định hiện hành | Xác định tuổi và luồng guardian consent riêng |

Ngoài **minAge**, chính sách thực tế nên có: mã tính năng, khu vực pháp lý áp dụng, căn cứ, phương thức chấp nhận, thời gian hiệu lực xác minh, người phê duyệt, phiên bản, cách xử lý trường hợp chưa rõ và thời điểm rà soát.

**Không suy ra quốc gia áp dụng từ IP là chắc chắn.** VPN, roaming, mạng doanh nghiệp và di chuyển có thể làm thông tin vị trí không ổn định. Khi phải áp quy tắc theo khu vực pháp lý, cần mô tả phương pháp xác định phù hợp, độ tin cậy và tình huống thiếu dữ liệu; hạn chế lưu vị trí chi tiết khi không cần.

## 8. Server-side enforcement: không chỉ chặn ở giao diện

Một màn hình có nút “Tôi đã đủ tuổi” là tín hiệu giao diện. Bất kỳ người nào cũng có thể sửa request, gọi API trực tiếp hoặc thay giá trị trong ứng dụng client. Khi có tính năng cần xác minh, quyền phải được kiểm tra tại **máy chủ sở hữu tính năng**, đồng thời với quyền tài khoản và các ràng buộc khác.

### 8.1. Ví dụ hợp đồng kết quả tối thiểu

Một dịch vụ xác minh có thể phát hành kết quả khẳng định rằng người dùng đáp ứng ngưỡng tuổi, được xác thực và giới hạn cho đúng bên nhận:

~~~json
{
  "claimType": "age_at_least",
  "minimumAgeProven": 16,
  "assuranceLevel": "verified",
  "audience": "learning-service",
  "expiresAt": "2026-12-01T00:00:00Z",
  "requestBinding": "nonce-for-this-verification"
}
~~~

Đây là **dữ liệu minh họa sau khi chứng cứ đã được xác minh**, không phải JSON do client có thể tự điền rồi gửi để lấy quyền. Trong thực tế, kết quả phải được bảo vệ bằng chữ ký hoặc phương tiện xác thực phù hợp; server kiểm tra đơn vị phát hành, mục đích, đối tượng nhận, nonce/chống phát lại, tính toàn vẹn, thời hạn và mức bảo đảm. Tùy kiến trúc, cần ràng buộc kết quả với phiên/tài khoản mà không tạo một định danh theo dõi chung giữa nhiều dịch vụ.

Nếu API trả trạng thái **ageEligible=true** cho client, giá trị đó chỉ có tác dụng hiển thị. Backend vẫn phải áp chính sách mỗi khi thực hiện hành động được bảo vệ.

### 8.2. Ví dụ TypeScript: quyết định điều kiện tuổi tại server

Đoạn mã sau giả định thành phần **proofVerifier** đã kiểm tra mật mã, nguồn phát, người nhận, ràng buộc yêu cầu và thời hạn. Nó thể hiện phần ra quyết định của dịch vụ; không phải triển khai hoàn chỉnh cơ chế xác minh chứng cứ.

~~~ts
type AssuranceLevel = "declared" | "verified";

type AgePolicy = {
  minimumAge: number;
  requiredAssurance: AssuranceLevel;
};

type TrustedAgeClaim = {
  minimumAgeProven: number;   // >= ngưỡng này, do bên kiểm chứng xác nhận
  assuranceLevel: AssuranceLevel;
  expiresAtMillis: number;
  // Chỉ tồn tại sau bước proofVerifier xác minh đầy đủ.
};

type AgeDecision =
  | { outcome: "allowed" }
  | { outcome: "verification_required" }
  | { outcome: "not_eligible" };

// Chính sách ví dụ. Nguồn cấu hình thực cần phê duyệt và phiên bản.
const policies: Record<string, AgePolicy> = {
  "public-guide": { minimumAge: 0, requiredAssurance: "declared" },
  "restricted-feature": { minimumAge: 16, requiredAssurance: "verified" }
};

function assuranceSatisfies(
  actual: AssuranceLevel,
  required: AssuranceLevel
): boolean {
  return actual === "verified" || required === "declared";
}

async function checkAgeForFeature(
  feature: string,
  proofToken: string | null,
  proofVerifier: {
    verifyForThisRequest: (token: string) => Promise<TrustedAgeClaim | null>;
  }
): Promise<AgeDecision> {
  const policy = policies[feature];
  if (!policy) return { outcome: "not_eligible" }; // Không biết tính năng: deny
  if (policy.minimumAge === 0) return { outcome: "allowed" };
  if (!proofToken) return { outcome: "verification_required" };

  const claim = await proofVerifier.verifyForThisRequest(proofToken);
  if (!claim || claim.expiresAtMillis <= Date.now()) {
    return { outcome: "verification_required" };
  }
  if (!assuranceSatisfies(
    claim.assuranceLevel,
    policy.requiredAssurance
  )) {
    return { outcome: "verification_required" };
  }
  if (claim.minimumAgeProven < policy.minimumAge) {
    // Claim chứng minh >=16 không đủ để cấp quyền cần >=18.
    // Thiếu bằng chứng đạt ngưỡng không đồng nghĩa đã xác minh dưới tuổi.
    return { outcome: "verification_required" };
  }
  return { outcome: "allowed" };
}
~~~

Mã ví dụ cố ý phân biệt **chưa có bằng chứng đạt ngưỡng** với **đã chứng minh không đủ điều kiện**. Để trả **not_eligible** theo tuổi, quy trình thực tế cần kết quả đáng tin về việc dưới ngưỡng và một chính sách rõ ràng; thiếu token không phải bằng chứng người dùng là trẻ em. Cách phản hồi khi không đủ điều kiện còn phụ thuộc yêu cầu sản phẩm, quyền của trẻ em và quy định áp dụng.

Với người dùng đã được cấp quyền, backend vẫn cần kiểm tra đăng nhập, quyền tính năng, hạn phiên và điều kiện riêng; một token đủ tuổi không phải token xác thực thay thế. Trạng thái xác minh có thể cần đánh giá lại khi ngưỡng hoặc điều kiện pháp lý thay đổi.

## 9. Bảo vệ tính toàn vẹn và chống dùng lại kết quả sai phạm vi

Khi sử dụng chứng cứ từ nguồn xác minh, những kiểm tra quan trọng gồm:

| Kiểm tra | Mục đích |
| --- | --- |
| **Issuer / trust source** | Chỉ chấp nhận kết quả từ nguồn đã đánh giá và được ủy quyền |
| **Signature / integrity** | Phát hiện chứng cứ bị sửa hoặc giả mạo |
| **Audience** | Ngăn dùng kết quả dành cho dịch vụ A để lấy quyền ở dịch vụ B ngoài phạm vi |
| **Purpose / policy version** | Xác định kết quả được cấp cho ngưỡng và ngữ cảnh phù hợp |
| **Expiration** | Không tiếp tục dùng chứng cứ đã hết hiệu lực |
| **Nonce / request binding** | Giảm rủi ro phát lại hoặc chuyển kết quả sang phiên khác |
| **Assurance level** | Phân biệt tự khai, ước lượng và xác minh bằng chứng phù hợp |
| **Account/session binding khi cần** | Giảm nguy cơ người dùng chuyển kết quả của người khác để mở tính năng |
| **Revocation khi được hỗ trợ** | Phản ánh kết quả đã bị thu hồi hoặc phát hiện không còn đáng tin |

Tránh đặt mã xác minh bền vững ở URL, chuỗi truy vấn, bản ghi phân tích, log hoặc referrer. Nếu dùng token, cần hạn chế thời gian tồn tại và phạm vi chấp nhận; không sử dụng một định danh toàn cục để liên kết người dùng trẻ em ở nhiều website.

**Xác minh một lần không đồng nghĩa được phép theo dõi suốt đời.** Không dùng dữ liệu đã thu để xây dựng hồ sơ hành vi, quảng cáo hoặc chia sẻ cho bên khác khi mục đích đó không có căn cứ riêng.

## 10. Phân biệt xác minh tuổi và đồng ý của người giám hộ

Một quy trình có thể cần biết **độ tuổi của trẻ**, và riêng biệt cần biết **ai có quyền đồng ý thay hoặc cùng với trẻ** trong phạm vi pháp luật áp dụng. Đây là hai quyết định khác nhau.

Ví dụ trong một bối cảnh pháp lý yêu cầu đồng ý của người có trách nhiệm giám hộ cho một hoạt động xử lý dữ liệu cụ thể:

1. Xác định liệu người dùng có thuộc nhóm tuổi mà quy định đó áp dụng hay không bằng cách tương xứng với rủi ro.
2. Trình bày mục đích, dữ liệu xử lý, quyền lựa chọn và tác động theo ngôn ngữ dễ hiểu.
3. Xác định và kiểm tra người được coi là phụ huynh/người giám hộ theo mức bảo đảm cần thiết, không chỉ dựa vào việc họ nhập email của mình.
4. Ghi nhận phạm vi và thời điểm đồng ý; tránh gộp đồng ý cho mọi chức năng hoặc chuyển dữ liệu sang quảng cáo.
5. Có cách rút lại đồng ý, cập nhật quyền giám hộ khi phù hợp và xử lý dữ liệu đã thu theo chính sách.
6. Khi trẻ đến độ tuổi có quyền tự quyết theo phạm vi pháp lý áp dụng, xem xét chuyển đổi quyền quản lý minh bạch và an toàn.

**Không mặc định mọi hoạt động xử lý dữ liệu trẻ em đều dựa trên đồng ý của phụ huynh.** Căn cứ xử lý, người có thẩm quyền, giới hạn tuổi và trách nhiệm của tổ chức thay đổi theo ngữ cảnh và luật áp dụng. Quy trình cần được xác định bởi đơn vị có trách nhiệm về quyền riêng tư và pháp lý, không suy từ một quy tắc chung trên internet.

### Tránh để cha mẹ vô tình lộ dữ liệu trẻ em

Thông báo cho phụ huynh không nên liệt kê toàn bộ lịch sử xem trang, nội dung tin nhắn hoặc các hành vi nhạy cảm của trẻ nếu không cần cho việc đồng ý. Cần thiết kế quyền truy cập cho người giám hộ theo phạm vi phù hợp, cân nhắc quyền riêng tư và lợi ích của trẻ trong từng loại dữ liệu.

## 11. Trải nghiệm người dùng: rõ ràng, dễ tiếp cận và có phương án thay thế

Một luồng xác minh tuổi được xem là phù hợp khi người dùng hiểu **vì sao** cần xác minh, **cần cung cấp gì**, **ai nhận thông tin**, **sau bao lâu sẽ xóa**, **điều gì xảy ra nếu không xác minh** và **có cách khác để hoàn thành mục đích hay không**.

Các nguyên tắc trải nghiệm:

- **Ngôn ngữ theo độ tuổi:** giải thích ngắn gọn, tránh thuật ngữ pháp lý khó hiểu; có phần giải thích chi tiết cho phụ huynh và người dùng lớn tuổi hơn.
- **Không tạo áp lực:** không dùng nội dung gây sợ hãi hoặc bố cục ép người dùng chia sẻ ảnh/giấy tờ quá mức.
- **Có lựa chọn hợp lý:** nếu phương pháp chính yêu cầu camera hoặc giấy tờ mà người dùng không có, cân nhắc phương pháp khác đạt mức bảo đảm tương đương nếu được phép.
- **Khả năng tiếp cận:** điều hướng bằng bàn phím, trình đọc màn hình, thiết bị cấu hình thấp, mạng yếu; không bắt buộc một hình thức chỉ dựa trên khuôn mặt khi có phương án an toàn khác.
- **Trạng thái rõ:** phân biệt “chưa xác minh”, “không thể xác minh”, “không đủ điều kiện” và “cần người giám hộ” theo cách không làm lộ dữ liệu không cần thiết.
- **Không khuyến khích nói dối:** khi một người chưa đạt ngưỡng, cung cấp lựa chọn trải nghiệm an toàn thay vì hướng dẫn nhập ngày sinh khác.
- **Giữ riêng quyền quảng cáo:** không biến đồng ý tracking thành điều kiện bắt buộc của quy trình xác minh tuổi khi hai mục đích không liên quan.

Một ví dụ lời giải thích:

> “Tính năng này dành cho người đáp ứng điều kiện độ tuổi. Chúng tôi cần kiểm tra điều kiện đó, nhưng không yêu cầu bạn cung cấp ngày sinh cho ứng dụng nếu có cách xác minh phù hợp khác. Bạn có thể chọn một phương thức xác minh được hỗ trợ hoặc sử dụng các tính năng khác.”

Nội dung thực tế phải phản ánh đúng phương pháp, bên nhận dữ liệu và các lựa chọn đang được hệ thống hỗ trợ. Không hứa “chúng tôi không lưu gì” nếu vẫn còn log hoặc dữ liệu ở nhà cung cấp.

## 12. Khi không xác minh được hoặc có kết quả không chắc chắn

Những tình huống cần thiết kế cụ thể:

| Tình huống | Không nên | Cách xử lý phù hợp |
| --- | --- | --- |
| Người dùng không có giấy tờ | Mặc định coi là gian lận | Cung cấp phương án thay thế đáng tin nếu có |
| Mô hình ước lượng có độ tin cậy thấp | Tự động kết luận người dùng dưới tuổi | Trạng thái chưa xác định, xác minh bổ sung |
| Dịch vụ xác minh gặp lỗi | Cho phép truy cập chức năng nhạy cảm để “khỏi làm phiền” | Fail closed với chức năng yêu cầu chứng minh; vẫn duy trì trải nghiệm an toàn khác |
| Token hết hạn | Tự gia hạn vô hạn | Thực hiện lại quy trình theo mức cần thiết, có UX rõ |
| Người đủ tuổi bị từ chối nhầm | Không có đường giải quyết | Quy trình khiếu nại, kiểm tra lại và phương thức thay thế |
| Người dùng đổi quốc gia/ngữ cảnh | Giữ nguyên quyền không xét quy định | Đánh giá lại chính sách phù hợp nhưng hạn chế thu thêm thông tin |
| Người dùng chuyển sang nhóm tuổi khác theo thời gian | Giữ cố định nhãn “trẻ em” vĩnh viễn | Rà soát hiệu lực, quyền và dữ liệu liên quan đến tuổi |

**Fail closed** không đồng nghĩa phải khóa tất cả dịch vụ. Khi không đủ bằng chứng cho một tính năng bị giới hạn, hệ thống có thể chỉ không cấp tính năng đó, đồng thời vẫn cung cấp những nội dung hoặc chức năng an toàn hợp lệ.

Không nên tạo một danh sách người “đáng ngờ” chỉ vì họ gặp lỗi kết nối hoặc không dùng được camera. Việc phân biệt chống gian lận với xác minh tuổi giúp tránh hậu quả ngoài dự kiến.

## 13. Lưu giữ và xóa dữ liệu xác minh tuổi

Quy trình xác minh có thể tạo dữ liệu ở nhiều tầng: ứng dụng, máy chủ, bên xác minh, bộ nhớ đệm, hệ thống hỗ trợ khách hàng, logs và bản sao lưu. Mỗi loại dữ liệu cần mục đích và thời hạn được phê duyệt.

| Dữ liệu | Nhu cầu có thể có | Cách giảm rủi ro |
| --- | --- | --- |
| Ngày sinh người dùng tự khai | Tính nhóm tuổi nếu thật sự cần | Nếu chỉ cần nhóm tuổi, ưu tiên chuyển thành nhóm rồi loại bỏ giá trị chính xác khi không còn cần |
| Ảnh giấy tờ | Xác minh bằng chứng trong một quy trình cụ thể | Tránh để ứng dụng chính nhận ảnh nếu nhà cung cấp đáng tin có thể xử lý; xóa đúng hạn và hạn chế quyền |
| Ảnh/kết quả ước lượng tuổi | Đưa ra kết quả ước lượng | Không giữ ảnh/mẫu dẫn xuất dài hạn nếu mục đích chỉ cần kết quả ngắn hạn |
| Token chứng minh đạt ngưỡng | Cho phép tính năng theo phiên hoặc trong khoảng hợp lệ | Giới hạn người nhận, thời hạn, chống phát lại; tránh ID theo dõi xuyên dịch vụ |
| Trạng thái quyền theo tuổi | Cấp quyền tính năng cần thiết | Lưu tối thiểu theo mục đích, kiểm tra hiệu lực khi chính sách đổi |
| Bằng chứng đồng ý của người giám hộ | Giải trình và thực thi lựa chọn theo quy định | Lưu thông tin chứng minh cần thiết, không ghi nội dung đời sống riêng tư của trẻ |
| Audit log xác minh | Điều tra lỗi, lạm dụng và kiểm toán | Chỉ ghi mã hành động/kết quả, không ghi giấy tờ hoặc token đầy đủ; retention riêng |

Không có một thời hạn lưu giữ đúng cho mọi hoạt động xác minh tuổi. Các thời hạn phải gắn với mục đích, nghĩa vụ cụ thể, rủi ro và cơ chế xóa có thể thực thi. Ví dụ, token theo phiên có thể có tuổi thọ rất ngắn, nhưng một số chứng cứ cần thiết cho trách nhiệm giải trình có thể có thời hạn khác nếu có căn cứ hợp lệ.

**Đã xác minh tuổi thành công không phải lý do để giữ giấy tờ mãi mãi.** Trạng thái đạt ngưỡng có thể được lưu trong khoảng cần thiết để tránh bắt người dùng xác minh lại liên tục; việc lưu trạng thái phải có mục đích, phân quyền và hạn rõ ràng.

### Xóa phải xem cả dữ liệu dẫn xuất và bên thứ ba

Khi đến hạn hoặc có yêu cầu xóa hợp lệ, cần kiểm tra:

1. Bằng chứng ban đầu, ảnh, dữ liệu nhận dạng và bản ghi yêu cầu.
2. Token, bảng liên kết và bộ nhớ đệm.
3. Log ứng dụng, API gateway, công cụ giám sát, crash reporting và hệ thống hỗ trợ.
4. Bản xuất, dữ liệu tại nhà cung cấp và nhà thầu phụ theo hợp đồng.
5. Sao lưu và khả năng khôi phục đưa dữ liệu đã hết hạn trở lại hệ thống.

Một bản ghi “đã xóa khỏi giao diện” chưa chứng minh dữ liệu đã được xóa khỏi toàn bộ nơi lưu. Trường hợp có nghĩa vụ giữ hoặc ngoại lệ hợp lệ cần ghi rõ phạm vi, thời hạn, quyền truy cập và lý do tiếp tục lưu; không tự kết luận có thể miễn thực hiện mọi yêu cầu quyền riêng tư.

## 14. Kiểm soát nhà cung cấp xác minh tuổi

Sử dụng dịch vụ bên ngoài có thể giúp ứng dụng tránh trực tiếp nhận giấy tờ, nhưng không loại bỏ trách nhiệm đánh giá việc xử lý và chia sẻ dữ liệu.

Những câu hỏi cần được trả lời trước khi tích hợp:

- Nhà cung cấp xử lý **những trường nào** và có cần ảnh giấy tờ, ảnh khuôn mặt hoặc số định danh không?
- Có thể chỉ trả kết quả “đạt ngưỡng” thay vì ngày sinh, tên và số tài liệu không?
- Dữ liệu có được sử dụng để đào tạo mô hình, quảng cáo, phân tích hành vi hoặc cung cấp dịch vụ cho các khách hàng khác không?
- Nhà cung cấp có thể liên kết một người qua nhiều dịch vụ nhờ định danh hoặc mã xác minh dùng chung không?
- Họ có nhà thầu phụ nào, dữ liệu được xử lý ở đâu và trách nhiệm khi chuyển dữ liệu ra ngoài phạm vi pháp lý áp dụng là gì?
- Thời hạn lưu ảnh, dữ liệu thô, token, bản sao, audit log và backup được mô tả ra sao? Có cơ chế xóa và bằng chứng xóa không?
- Có cơ chế xác minh mật mã, chống replay, xử lý lỗi, khiếu nại và phương án xác minh thay thế không?
- Vai trò của các bên trong xử lý dữ liệu, hợp đồng và trách nhiệm trả lời yêu cầu chủ thể dữ liệu được xác định như thế nào?

Ngay cả khi tên miền của dịch vụ xác minh được đặt dưới domain của ứng dụng, dữ liệu vẫn có thể đi tới một bên ngoài qua proxy hoặc SDK. **Kiểm tra luồng dữ liệu thực tế** bằng network capture, cấu hình server-to-server và tài liệu của nhà cung cấp, không chỉ dựa vào tên miền hoặc nhãn quảng bá.

## 15. Đánh giá tác động quyền riêng tư

Xác minh tuổi có thể xử lý dữ liệu trẻ em và trong một số phương pháp còn liên quan đến hình ảnh, giấy tờ hoặc dữ liệu có khả năng nhận diện cao. Khi hoạt động có rủi ro lớn hoặc thuộc trường hợp cần đánh giá theo quy định, cần thực hiện đánh giá tác động quyền riêng tư trước khi đưa vào vận hành.

Một bản đánh giá nên xem xét:

1. **Sự cần thiết:** tính năng thật sự cần mức xác minh nào; có phương án ít dữ liệu hơn không?
2. **Tính tương xứng:** hậu quả khi trẻ vượt qua kiểm tra so với hậu quả khi người đủ điều kiện bị từ chối nhầm.
3. **Dữ liệu và nguồn:** trường nào được thu, độ chính xác, ai cung cấp, có cần lưu bằng chứng gốc không?
4. **Rủi ro cá nhân:** nguy cơ lộ giấy tờ, nhận diện xuyên dịch vụ, sai số tuổi, thiên lệch, loại trừ và cảm giác bị ép buộc.
5. **Quyền của trẻ:** minh bạch, lựa chọn phù hợp, hỗ trợ khiếu nại, quyền truy cập, sửa, hạn chế hoặc xóa theo quy định áp dụng.
6. **Người giám hộ:** khi nào cần có vai trò của người giám hộ, cách xác định thẩm quyền và tránh tiết lộ quá mức thông tin của trẻ.
7. **Chia sẻ:** bên xác minh, nhà thầu phụ, nơi xử lý, mục đích riêng của các bên và giới hạn hợp đồng.
8. **Vòng đời:** thời hạn giữ từng loại dữ liệu, xóa dữ liệu dẫn xuất, bản sao và cơ chế khôi phục.
9. **Kiểm soát:** xác thực bằng chứng, chống phát lại, phân quyền, mã hóa, kiểm toán và phương án xử lý sự cố.
10. **Rà soát:** thời điểm cần đánh giá lại khi đổi tính năng, ngưỡng tuổi, luật áp dụng, phương pháp AI hoặc nhà cung cấp.

Mục tiêu của đánh giá là giảm rủi ro cho người dùng, đặc biệt trẻ em, chứ không chỉ chứng minh có một nút “Xác minh tuổi” trên giao diện.

## 16. Tình huống thực hành: nền tảng học tập có tính năng cộng đồng

**Bối cảnh:** một nền tảng dạy học có nội dung cho nhiều nhóm tuổi. Mọi người có thể đọc bài hướng dẫn, nhưng tính năng nhắn tin với người lạ và tham gia cộng đồng công khai có điều kiện tuổi và biện pháp bảo vệ riêng theo chính sách sản phẩm.

**Thiết kế ban đầu:**

- Mọi người dùng phải nhập ngày sinh đầy đủ ngay khi mở trang.
- Frontend quyết định đủ tuổi bằng điều kiện JavaScript; API nhắn tin không kiểm tra lại.
- Ảnh giấy tờ được yêu cầu với mọi người dùng dù nhiều người chỉ đọc tài liệu.
- Ảnh và ngày sinh được lưu cùng bảng hồ sơ, được đưa sang hệ thống analytics.
- Người không có camera hoặc bị ước lượng sai không có cách xác minh thay thế.

**Thiết kế cải tiến:**

1. **Tách tính năng:** nội dung phổ thông không yêu cầu xác minh nếu không cần; các tính năng cộng đồng được phân loại rủi ro riêng.
2. **Xác lập chính sách:** xác định ngưỡng và mức bảo đảm theo bối cảnh pháp lý, loại tương tác, quyền trẻ em và yêu cầu an toàn.
3. **Thu kết quả tối thiểu:** với tính năng chỉ cần biết đạt ngưỡng, ưu tiên bằng chứng “đạt ngưỡng” có phạm vi, tránh lưu toàn bộ ngày sinh hoặc ảnh tại dịch vụ chính.
4. **Áp quyền ở backend:** API nhắn tin, tìm kiếm người dùng và tham gia nhóm phải kiểm tra cùng chính sách; không tin điều kiện từ UI.
5. **Bảo vệ mặc định:** giới hạn tìm kiếm/liên hệ, kiểm soát nội dung, báo cáo lạm dụng và các biện pháp an toàn khác vẫn cần thiết; xác minh tuổi không thay thế quản trị an toàn trẻ em.
6. **Phương án thay thế:** khi không xác minh được, cung cấp nội dung an toàn khác, hướng dẫn rõ và con đường kiểm tra lại hợp lý.
7. **Hạn lưu và chia sẻ:** không gửi ảnh/tuổi chính xác vào analytics; giới hạn bên nhận, xóa dữ liệu tạm và kiểm tra vendor.
8. **Xử lý thay đổi:** khi người dùng chuyển nhóm tuổi hoặc chính sách thay đổi, đánh giá lại điều kiện và điều chỉnh quyền; tránh giữ nhãn trẻ em vô thời hạn.

### Câu hỏi tự đánh giá

1. Nếu mục tiêu là biết người dùng có đạt ngưỡng tuổi cho một tính năng, vì sao không nên mặc định lưu ảnh giấy tờ và ngày sinh đầy đủ?
2. Nếu người dùng khai “Tôi 18 tuổi”, kết quả đó có thể được coi là đã xác minh không?
3. Nếu một mô hình cho kết quả “khoảng 15–19 tuổi”, có thể dùng kết quả đó để khẳng định người dùng đủ 18 tuổi không?
4. Có giấy tờ chứng minh người dùng đủ tuổi có đồng nghĩa đã có đồng ý của người giám hộ khi hoạt động xử lý cần đồng ý đó không?
5. Vì sao một token đủ tuổi không được dùng thay cho token đăng nhập hoặc quyền truy cập tài khoản?
6. Khi dịch vụ xác minh ngoài chỉ trả kết quả đạt ngưỡng, tổ chức còn cần kiểm tra điều gì về dữ liệu mà nhà cung cấp đã xử lý?
7. Nếu người dùng không có camera hoặc bị xác minh nhầm, một quy trình phù hợp phải cung cấp điều gì?

## 17. Checklist triển khai và kiểm thử

| Nhóm kiểm tra | Tiêu chí đạt |
| --- | --- |
| Mục đích | Mỗi tính năng có lý do cần biết tuổi và ngưỡng được phê duyệt; không thu tuổi ở nơi không cần |
| Pháp lý | Chính sách xác định khu vực, dịch vụ, người có thẩm quyền và căn cứ áp dụng, có ngày rà soát |
| Mức bảo đảm | Chọn phương pháp tương xứng với rủi ro, phân biệt rõ tự khai, ước lượng và xác minh |
| Dữ liệu | Ưu tiên age-band/đạt ngưỡng; giảm ngày sinh, giấy tờ, ảnh và các định danh không cần |
| Server | API chức năng được bảo vệ kiểm tra quyền ở server; client không tự đặt ngưỡng hoặc trạng thái verified |
| Chứng cứ | Xác minh issuer, chữ ký, audience, nonce, hạn dùng, mức bảo đảm và phạm vi phiên |
| Sai số | Có kiểm thử âm/dương, trường hợp ranh giới, lỗi ước lượng, thiên lệch và đường xác minh khác |
| Người giám hộ | Khi cần, quy trình đồng ý riêng kiểm tra vai trò và thẩm quyền phù hợp, hỗ trợ rút lại |
| UX | Ngôn ngữ rõ, dễ tiếp cận, không ép thu thập quá mức hoặc gây áp lực không cần |
| Quyền riêng tư | Có thông báo dữ liệu, mục đích, bên nhận, lựa chọn và quy trình thực hiện quyền hợp lệ |
| Bảo mật | Không log ảnh, số giấy tờ, token đầy đủ hoặc ngày sinh không cần; quyền theo trường và mã hóa phù hợp |
| Retention | Có thời hạn cho bằng chứng, token, trạng thái, log, bản xuất, nhà cung cấp và backup |
| Xóa | Có đối soát kho gốc, dữ liệu dẫn xuất, bên thứ ba và quy trình sau khôi phục |
| Chia sẻ | Không dùng dữ liệu xác minh tuổi cho quảng cáo, tracking hoặc mục đích mới khi chưa có cơ sở phù hợp |
| Đánh giá tác động | Rủi ro dữ liệu trẻ em, quyết định sai, loại trừ, theo dõi và nhà cung cấp đã được đánh giá |
| Vận hành | Có giám sát lỗi, quy trình xử lý khiếu nại, thay đổi chính sách và hết hạn bằng chứng |

### Gợi ý bộ kiểm thử tích hợp

1. **Không cần kiểm tra:** truy cập nội dung phổ thông không bị yêu cầu gửi ảnh hoặc ngày sinh nếu chính sách không cần tuổi.
2. **Chưa có bằng chứng:** gọi API tính năng hạn chế trực tiếp; hệ thống trả trạng thái cần xác minh, không cho phép bỏ qua bằng thay đổi frontend.
3. **Chứng cứ hợp lệ:** thử claim đạt đúng ngưỡng, đúng issuer, đúng audience, còn hạn và ràng buộc phiên; chỉ cấp đúng tính năng được phép.
4. **Chứng cứ sai:** thử token bị sửa, hết hạn, dành cho dịch vụ khác, nonce sai, replay hoặc chỉ có mức tự khai; hệ thống từ chối cấp quyền khi không đủ mức bảo đảm.
5. **Ranh giới tuổi:** thử trước/sau sinh nhật, ngày 29/02, chênh lệch múi giờ, ngưỡng thay đổi và vùng pháp lý chưa xác định; không tự suy từ IP rằng đã biết chắc quốc gia.
6. **Kết quả không chắc chắn:** giả lập lỗi camera, sai ước lượng, không có giấy tờ, mất kết nối; không kết luận người dùng gian lận hoặc mặc định dưới tuổi.
7. **Guardian flow:** thử xác nhận từ người không có thẩm quyền, rút lại đồng ý và thay đổi trạng thái khi trẻ lớn lên.
8. **Luồng dữ liệu:** kiểm tra request, log, crash reporting, analytics và vendor không nhận dữ liệu gốc ngoài danh sách được phê duyệt.
9. **Vòng đời:** kiểm tra bằng chứng hết hạn, xóa dữ liệu tạm, xóa ở bên xử lý và cách ngăn backup khôi phục dữ liệu đã quá hạn.

## 18. Ghi nhớ

- **Xác minh độ tuổi phù hợp bắt đầu từ mục đích và rủi ro của từng tính năng.** Không có một mức xác minh hay ngưỡng tuổi chung áp dụng cho mọi sản phẩm.
- **Age assurance có nhiều mức tin cậy:** tự khai, ước lượng và xác minh từ nguồn bằng chứng là các phương pháp khác nhau.
- **Chỉ cần chứng minh điều kiện thì ưu tiên kết quả đạt ngưỡng.** Tránh thu thập và lưu giấy tờ, ngày sinh, ảnh khuôn mặt hoặc danh tính khi không cần.
- **Backend phải kiểm tra quyền và độ tin cậy của chứng cứ.** Một nút trên UI, giá trị do client gửi hoặc token chưa xác minh không phải bằng chứng đủ tuổi.
- **Xác minh tuổi khác với đồng ý của người giám hộ.** Mỗi quy trình có điều kiện và trách nhiệm riêng theo bối cảnh áp dụng.
- **Bảo vệ trẻ em đòi hỏi thiết kế xuyên suốt vòng đời:** minh bạch, không ép buộc, phương án thay thế, hạn chế chia sẻ, lưu giữ/xóa, quyền của chủ thể dữ liệu và đánh giá tác động quyền riêng tư.
