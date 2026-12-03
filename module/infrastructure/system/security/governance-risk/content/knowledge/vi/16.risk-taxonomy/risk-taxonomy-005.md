# Cybersecurity risk (Rủi ro an ninh mạng)

Rủi ro an ninh mạng có thể xuất hiện khi một tài khoản bị chiếm, dữ liệu bị tiết lộ, phần mềm bị khai thác, dịch vụ bị gián đoạn hoặc nhà cung cấp làm lộ một điểm yếu trong chuỗi cung ứng. Những sự kiện này có thể ảnh hưởng đến mục tiêu kinh doanh, nghĩa vụ pháp lý, quyền lợi khách hàng và khả năng vận hành của tổ chức. Khi mỗi bộ phận mô tả rủi ro theo một cách khác nhau, lãnh đạo khó so sánh mức độ ưu tiên, nhận ra các rủi ro có cùng nguyên nhân hoặc quyết định đầu tư phù hợp.

**Taxonomy rủi ro an ninh mạng (cybersecurity risk taxonomy)** là hệ thống phân loại có cấu trúc để mô tả và nhóm các rủi ro an ninh mạng theo những chiều thông tin nhất quán. Taxonomy tạo ra ngôn ngữ chung giữa đơn vị kinh doanh, công nghệ, an toàn thông tin, quản trị rủi ro và kiểm toán. Nó giúp tổ chức nhận diện các nhóm rủi ro, so sánh kịch bản, tổng hợp xu hướng và xác định những nơi có mức phơi nhiễm tập trung.

Trong module **SECURITY_GOVERNANCE_RISK**, taxonomy hỗ trợ việc nhận diện tài sản, xây dựng kịch bản, đánh giá khả năng và tác động, xác định chủ sở hữu, lựa chọn biện pháp ứng phó và theo dõi rủi ro còn lại. Taxonomy chỉ có giá trị khi gắn với mục tiêu và quyết định quản trị; một danh sách thuật ngữ dài nhưng không giúp phân tích hoặc hành động sẽ không cải thiện quản lý rủi ro.

## 1. Rủi ro an ninh mạng là gì?

**Rủi ro an ninh mạng (cybersecurity risk)** là rủi ro phát sinh từ việc sử dụng, vận hành, kết nối hoặc phụ thuộc vào hệ thống số, mạng, phần mềm, dữ liệu và các công nghệ liên quan, khi sự kiện có thể xảy ra làm ảnh hưởng đến mục tiêu của tổ chức. Ảnh hưởng có thể liên quan đến bí mật, toàn vẹn và sẵn sàng của thông tin, nhưng cũng có thể lan sang hoạt động, tài chính, pháp lý, quyền riêng tư, an toàn con người, khách hàng và uy tín.

Rủi ro an ninh mạng không chỉ là “nguy cơ bị hacker tấn công”. Sự cố có thể đến từ tác nhân bên ngoài, người nội bộ, lỗi con người, lỗi cấu hình, nhà cung cấp, thiết bị hỏng hoặc thiên tai. Một thay đổi kỹ thuật tưởng như nhỏ cũng có thể tạo rủi ro lớn nếu ảnh hưởng đến dịch vụ trọng yếu hoặc dữ liệu nhạy cảm.

Một số khái niệm cần phân biệt:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Mối đe dọa (threat) | Tác nhân hoặc sự kiện có khả năng gây hại | Kẻ tấn công, mã độc, lỗi con người, mất điện |
| Điểm yếu (vulnerability) | Điều kiện có thể bị khai thác hoặc làm tăng khả năng xảy ra sự cố | Phần mềm chưa vá, quyền quá rộng, quy trình phê duyệt thiếu bước xác minh |
| Sự kiện rủi ro (risk event) | Điều có thể xảy ra và làm ảnh hưởng mục tiêu | Tài khoản quản trị bị chiếm, dữ liệu bị xuất trái phép, dịch vụ ngừng hoạt động |
| Tác động (impact) | Hậu quả nếu sự kiện xảy ra | Mất dữ liệu, gián đoạn thanh toán, vi phạm nghĩa vụ thông báo |
| Rủi ro (risk) | Ảnh hưởng của sự không chắc chắn đối với mục tiêu, xét trong bối cảnh và kiểm soát | Khả năng tài khoản bị chiếm cùng mức thiệt hại có thể gây ra |
| Kiểm soát (control) | Biện pháp làm thay đổi khả năng xảy ra hoặc tác động | MFA, phân quyền tối thiểu, sao lưu, giám sát và ứng phó |

Một mối đe dọa hoặc điểm yếu riêng lẻ chưa phải là mô tả rủi ro đầy đủ. Cần kết nối chúng với tài sản, sự kiện có thể xảy ra và hậu quả đối với mục tiêu.

## 2. Taxonomy rủi ro dùng để làm gì?

Taxonomy tạo cấu trúc chung để tổ chức ghi nhận và phân tích rủi ro nhất quán. Nó hỗ trợ nhiều hoạt động quản trị:

- **Nhận diện có hệ thống:** nhắc người đánh giá xem xét nhiều nguồn rủi ro, tránh chỉ tập trung vào tấn công mạng hoặc lỗ hổng kỹ thuật.
- **Dùng ngôn ngữ chung:** các nhóm mô tả cùng một loại rủi ro bằng thuật ngữ và định nghĩa thống nhất.
- **So sánh và ưu tiên:** tổng hợp các kịch bản có đặc điểm tương tự để nhận ra nhóm cần đầu tư hoặc xử lý trước.
- **Nhận diện rủi ro tập trung:** phát hiện nhiều hệ thống cùng phụ thuộc một nhà cung cấp, một dịch vụ định danh hoặc một nhóm kiểm soát.
- **Phân định trách nhiệm:** gắn nhóm rủi ro với chủ sở hữu tài sản, chủ sở hữu rủi ro và chức năng kiểm soát phù hợp.
- **Báo cáo cho lãnh đạo:** tổng hợp xu hướng theo loại tài sản, nguồn đe dọa, sự kiện, tác động hoặc miền kiểm soát.
- **Hỗ trợ kiểm toán:** giúp xác định phạm vi, lựa chọn mẫu và đánh giá mức độ bao phủ của chương trình quản lý rủi ro.
- **Theo dõi thay đổi:** nhận ra nhóm rủi ro tăng lên khi công nghệ, mô hình kinh doanh, môi trường đe dọa hoặc chuỗi cung ứng thay đổi.

Taxonomy không tự đánh giá khả năng xảy ra, tác động hoặc mức rủi ro. Nó cung cấp cấu trúc để lưu thông tin và phân tích; việc đánh giá vẫn cần tiêu chí, bằng chứng, nhận định chuyên môn và quyết định của người có thẩm quyền.

## 3. Nguyên tắc thiết kế taxonomy

Taxonomy cần đủ rõ để sử dụng nhất quán nhưng đủ linh hoạt để phản ánh môi trường thay đổi. Khi thiết kế hoặc lựa chọn taxonomy, tổ chức nên áp dụng các nguyên tắc sau:

1. **Gắn với mục tiêu quản trị:** mỗi nhóm phải giúp trả lời một câu hỏi thực tế như rủi ro tập trung ở đâu, ai sở hữu hoặc cần kiểm soát gì.
2. **Có định nghĩa rõ:** tên nhóm cần đi kèm mô tả, phạm vi bao gồm, trường hợp loại trừ và ví dụ.
3. **Phân loại theo nhiều chiều:** không ép một kịch bản phức tạp vào một nhãn duy nhất khi nó liên quan đồng thời đến tài sản, nguồn đe dọa, sự kiện và tác động.
4. **Tránh chồng lấn không cần thiết:** các nhóm cùng một chiều cần có ranh giới đủ rõ để hai người đánh giá có thể phân loại tương tự.
5. **Có mức chi tiết phù hợp:** nhóm cấp cao hỗ trợ báo cáo; nhóm cấp thấp hỗ trợ phân tích và hành động. Không tạo quá nhiều nhãn khiến người dùng khó chọn.
6. **Ổn định nhưng có thể mở rộng:** thay đổi taxonomy cần được quản trị phiên bản và có cách ánh xạ dữ liệu cũ sang cấu trúc mới.
7. **Tách phân loại khỏi mức độ:** loại rủi ro và mức nghiêm trọng là hai thuộc tính khác nhau. Một nhóm rủi ro không mặc nhiên luôn cao hoặc thấp.
8. **Có thể truy vết:** mỗi phân loại cần liên kết với kịch bản, tài sản, bằng chứng, chủ sở hữu và quyết định.
9. **Phù hợp bối cảnh:** taxonomy cần phản ánh ngành, mô hình hoạt động, quy mô, nghĩa vụ và khẩu vị rủi ro của tổ chức.

Taxonomy thường dùng cấu trúc phân cấp, nhưng không nên giả định mọi rủi ro chỉ thuộc một nhánh. Có thể dùng một nhóm chính để tổng hợp và nhiều nhãn phụ cho các chiều khác nhau.

## 4. Cấu trúc phân loại đa chiều

Một taxonomy thực dụng có thể tổ chức rủi ro theo nhiều chiều. Các chiều này mô tả những khía cạnh khác nhau của cùng một kịch bản và không nên bị trộn thành một danh sách phẳng.

| Chiều phân loại | Câu hỏi | Ví dụ nhãn |
|---|---|---|
| Mục tiêu hoặc tác động | Điều gì có thể bị ảnh hưởng? | Bí mật, toàn vẹn, sẵn sàng, tài chính, pháp lý, quyền riêng tư, uy tín |
| Tài sản hoặc hoạt động | Tài sản, quy trình hay dịch vụ nào chịu rủi ro? | Dữ liệu khách hàng, danh tính, ứng dụng, mạng, thanh toán, OT/IoT |
| Nguồn đe dọa | Sự kiện bắt nguồn từ đâu hoặc từ ai? | Tội phạm mạng, nội bộ, nhà cung cấp, lỗi vô ý, môi trường |
| Sự kiện hoặc phương thức | Điều gì có thể xảy ra? | Chiếm tài khoản, khai thác lỗ hổng, mã hóa dữ liệu, rò rỉ, từ chối dịch vụ |
| Điểm yếu hoặc điều kiện | Điều gì khiến sự kiện có thể xảy ra hoặc lan rộng? | Chưa vá, xác thực yếu, quyền rộng, thiếu phân đoạn, thiếu sao lưu |
| Bề mặt hoặc kênh phơi nhiễm | Sự kiện có thể đi qua đâu? | Email, VPN, API, ứng dụng web, thiết bị đầu cuối, đám mây, chuỗi cung ứng |
| Miền kiểm soát | Năng lực bảo vệ nào liên quan? | IAM, bảo vệ dữ liệu, bảo mật ứng dụng, giám sát, ứng phó, phục hồi |
| Phạm vi và trách nhiệm | Ai sở hữu hoặc chịu ảnh hưởng? | Đơn vị kinh doanh, bộ phận công nghệ, nhà cung cấp, khu vực địa lý |

Ví dụ, kịch bản “tài khoản hỗ trợ của nhà cung cấp bị chiếm và dữ liệu khách hàng bị xuất trái phép” có thể được phân loại đồng thời là rủi ro bên thứ ba, rủi ro danh tính và truy cập, sự kiện chiếm tài khoản, phơi nhiễm qua truy cập từ xa, tác động đến bí mật và quyền riêng tư. Việc có nhiều nhãn không có nghĩa đây là nhiều rủi ro độc lập; đó là nhiều góc nhìn về cùng một kịch bản.

## 5. Nhóm rủi ro an ninh mạng phổ biến

Tổ chức có thể xây dựng nhóm cấp cao dựa trên các miền rủi ro dưới đây. Danh mục là điểm khởi đầu và cần điều chỉnh theo bối cảnh.

### 5.1. Rủi ro quản trị và chiến lược

Nhóm này liên quan đến định hướng, trách nhiệm, nguồn lực và cơ chế giám sát an toàn thông tin.

Ví dụ:

- Chiến lược bảo mật không theo kịp thay đổi trong mô hình kinh doanh.
- Không xác định rõ chủ sở hữu rủi ro hoặc chủ sở hữu tài sản.
- Khẩu vị rủi ro chưa được chuyển thành tiêu chí và ngưỡng quyết định.
- Ngoại lệ bảo mật không có thời hạn hoặc không được chuyển cấp.
- Ngân sách không đủ để duy trì kiểm soát đã triển khai.
- Báo cáo rủi ro không đầy đủ khiến lãnh đạo đánh giá sai mức phơi nhiễm.

Nhóm này thường cần sự tham gia của lãnh đạo, chức năng quản trị rủi ro, an toàn thông tin và kiểm toán nội bộ.

### 5.2. Rủi ro danh tính và kiểm soát truy cập

Nhóm này phát sinh khi danh tính không được xác minh phù hợp, quyền vượt nhu cầu hoặc hoạt động truy cập không được kiểm soát.

Ví dụ:

- Mật khẩu bị lộ hoặc tài khoản bị chiếm.
- Tài khoản dùng chung làm mất khả năng quy trách nhiệm.
- Quyền đặc quyền quá rộng hoặc không được rà soát.
- Tài khoản không bị thu hồi khi nhân sự nghỉ việc hoặc nhà cung cấp kết thúc hợp đồng.
- Tài khoản dịch vụ không có chủ sở hữu hoặc bí mật được lưu không an toàn.
- Quy trình khôi phục tài khoản bị lợi dụng để vượt qua xác thực.

Các kiểm soát liên quan gồm quản lý danh tính, MFA, quyền tối thiểu, phân tách nhiệm vụ, quản lý tài khoản đặc quyền, rà soát quyền và giám sát đăng nhập.

### 5.3. Rủi ro dữ liệu và quyền riêng tư

Nhóm này liên quan đến việc thu thập, lưu trữ, xử lý, chia sẻ, truyền tải và hủy dữ liệu.

Ví dụ:

- Dữ liệu nhạy cảm bị truy cập hoặc xuất trái phép.
- Dữ liệu bị sửa sai hoặc mất tính toàn vẹn.
- Mã hóa hoặc quản lý khóa không phù hợp.
- Dữ liệu lưu lâu hơn nhu cầu hoặc không được hủy đúng cách.
- Dữ liệu được gửi nhầm người nhận hoặc chia sẻ qua kênh không được phê duyệt.
- Dữ liệu cá nhân được xử lý vượt mục đích hoặc thiếu cơ chế kiểm soát phù hợp.

Nhóm này cần xem xét phân loại dữ liệu, chủ sở hữu, luồng dữ liệu, quyền truy cập, mã hóa, lưu giữ, sao lưu và nghĩa vụ pháp lý.

### 5.4. Rủi ro hạ tầng, mạng và thiết bị

Nhóm này bao gồm máy chủ, mạng, thiết bị đầu cuối, trung tâm dữ liệu và thành phần hạ tầng hỗ trợ.

Ví dụ:

- Thiết bị hoặc hệ điều hành không còn được hỗ trợ.
- Lỗ hổng nghiêm trọng không được vá đúng hạn.
- Cấu hình sai làm dịch vụ quản trị hoặc dữ liệu bị phơi lộ.
- Phân đoạn mạng không phù hợp khiến sự cố lan rộng.
- Thiết bị đầu cuối bị mã độc hoặc mất cắp.
- Mất điện, hỏng phần cứng hoặc sự cố kết nối làm gián đoạn dịch vụ.

Nhóm này cần liên kết kết quả quản lý tài sản, cấu hình, lỗ hổng, bản vá, giám sát, dự phòng và phục hồi.

### 5.5. Rủi ro ứng dụng và phát triển phần mềm

Rủi ro có thể xuất hiện trong thiết kế, phát triển, kiểm thử, triển khai và bảo trì ứng dụng.

Ví dụ:

- Lỗi xác thực hoặc phân quyền cho phép người dùng truy cập dữ liệu không thuộc phạm vi.
- Lỗ hổng trong API làm lộ hoặc thay đổi dữ liệu.
- Thư viện hoặc thành phần phụ thuộc chứa lỗ hổng.
- Bí mật hoặc khóa được đưa vào mã nguồn.
- Quy trình phát hành thiếu kiểm tra bảo mật hoặc phê duyệt.
- Môi trường phát triển và sản xuất không được tách biệt phù hợp.

Kiểm soát có thể gồm yêu cầu bảo mật trong vòng đời phát triển, rà soát mã, kiểm thử, quản lý phụ thuộc, quản lý bí mật và kiểm soát thay đổi.

### 5.6. Rủi ro đám mây và dịch vụ số

Nhóm này liên quan đến cấu hình, quyền, dữ liệu và phụ thuộc trong hạ tầng đám mây, SaaS, nền tảng và dịch vụ số.

Ví dụ:

- Kho lưu trữ hoặc cơ sở dữ liệu bị cấu hình công khai.
- Quyền quản trị đám mây quá rộng hoặc không được giám sát.
- Khóa và token truy cập dịch vụ bị lộ.
- Thiếu hiểu biết về phân chia trách nhiệm giữa khách hàng và nhà cung cấp.
- Dịch vụ dùng chung hoặc vùng triển khai gặp sự cố gây ảnh hưởng nhiều hệ thống.
- Không thể xuất dữ liệu hoặc chuyển đổi nhà cung cấp khi cần.

Phân loại cần xác định rõ phần trách nhiệm của tổ chức, phần trách nhiệm của nhà cung cấp và các điểm giao nhau cần kiểm soát.

### 5.7. Rủi ro bên thứ ba và chuỗi cung ứng

Nhóm này phát sinh từ nhà cung cấp, đối tác, phần mềm, dịch vụ thuê ngoài hoặc thành phần được tích hợp vào sản phẩm.

Ví dụ:

- Nhà cung cấp bị xâm nhập và trở thành đường vào hệ thống của tổ chức.
- Nhà cung cấp không thông báo sự cố đúng hạn hoặc không cung cấp bằng chứng cần thiết.
- Thành phần phần mềm có nguồn gốc hoặc tính toàn vẹn không được xác minh.
- Một dịch vụ trọng yếu phụ thuộc vào một nhà cung cấp duy nhất.
- Quyền truy cập hỗ trợ của bên thứ ba không được giới hạn hoặc thu hồi.
- Nhà cung cấp ngừng hoạt động khiến tổ chức không thể duy trì dịch vụ.

Nhóm này cần xem xét thẩm định, hợp đồng, quyền kiểm tra, giám sát liên tục, phương án thay thế và kế hoạch thoát.

### 5.8. Rủi ro con người và kỹ thuật xã hội

Nhóm này liên quan đến hành vi, nhận thức, sai sót, lạm dụng quyền và thao túng con người.

Ví dụ:

- Nhân viên bị lừa cung cấp thông tin xác thực qua email hoặc cuộc gọi giả mạo.
- Người dùng mở tệp hoặc liên kết độc hại.
- Nhân viên gửi nhầm dữ liệu hoặc dùng dịch vụ không được phê duyệt.
- Người nội bộ cố ý sao chép hoặc tiết lộ dữ liệu.
- Thiếu đào tạo theo vai trò làm tăng lỗi trong thao tác nhạy cảm.
- Quy trình làm việc tạo áp lực khiến nhân viên bỏ qua bước kiểm soát.

Không nên quy mọi sự cố cho “lỗi con người”. Cần xem xét thiết kế quy trình, giao diện, khối lượng công việc, đào tạo, quyền hạn và điều kiện khiến hành vi xảy ra.

### 5.9. Rủi ro giám sát, phát hiện và ứng phó

Nhóm này phản ánh khả năng tổ chức không phát hiện hoặc không xử lý kịp thời sự kiện bất thường.

Ví dụ:

- Hệ thống trọng yếu không gửi nhật ký về nơi giám sát.
- Cảnh báo không có người tiếp nhận hoặc bị bỏ qua.
- Thời gian phát hiện và cô lập sự cố vượt mục tiêu.
- Bằng chứng bị xóa hoặc không được bảo toàn.
- Quy trình ứng phó không rõ vai trò và quyền quyết định.
- Bài học sau sự cố không được chuyển thành hành động cải tiến.

Nhóm này cần đánh giá độ bao phủ nhật ký, chất lượng cảnh báo, năng lực trực, quy trình chuyển cấp, diễn tập và khả năng điều tra.

### 5.10. Rủi ro liên tục hoạt động và phục hồi

Nhóm này tập trung vào khả năng duy trì và khôi phục dịch vụ khi xảy ra gián đoạn.

Ví dụ:

- Bản sao lưu bị mã hóa hoặc xóa cùng môi trường chính.
- Không thể khôi phục dữ liệu trong mục tiêu RPO.
- Dịch vụ không thể phục hồi trong mục tiêu RTO.
- Phương án dự phòng dùng chung điểm lỗi với hệ thống chính.
- Thiếu nhân sự hoặc quyền truy cập để thực hiện phục hồi.
- Nhà cung cấp trọng yếu không đáp ứng cam kết phục hồi.

Nhóm này cần kết nối với BIA, RTO/RPO, BCP, DRP, thử nghiệm khôi phục và quản lý phụ thuộc.

### 5.11. Rủi ro công nghệ vận hành và thiết bị kết nối

Hệ thống OT, IoT và thiết bị công nghiệp có thể có yêu cầu an toàn, sẵn sàng và vòng đời khác với hệ thống văn phòng.

Ví dụ:

- Thiết bị cũ không thể cập nhật hoặc không hỗ trợ xác thực hiện đại.
- Kết nối giữa mạng IT và OT cho phép sự cố lan sang quy trình vật lý.
- Truy cập từ xa của nhà cung cấp không được giám sát.
- Thay đổi cấu hình có thể ảnh hưởng an toàn hoặc dừng dây chuyền.
- Thiết bị cảm biến hoặc điều khiển gửi dữ liệu sai làm ảnh hưởng quyết định vận hành.

Khi phân loại nhóm này, cần xem xét an toàn con người, môi trường, tính liên tục và giới hạn của việc áp dụng biện pháp bảo mật thông thường.

## 6. Phân loại theo nguồn đe dọa

Ngoài nhóm theo miền rủi ro, tổ chức có thể phân loại nguồn đe dọa để hiểu tác nhân hoặc điều kiện khởi phát sự kiện. Một kịch bản có thể có nhiều nguồn liên quan.

| Nhóm nguồn | Mô tả | Ví dụ |
|---|---|---|
| Tác nhân bên ngoài có chủ đích | Cá nhân hoặc nhóm cố tình gây hại hoặc thu lợi | Tội phạm mạng, nhóm tống tiền, đối thủ, tác nhân được nhà nước hậu thuẫn |
| Người nội bộ có chủ đích | Người có quyền hợp lệ lạm dụng hoặc vượt quyền | Nhân viên sao chép dữ liệu, quản trị viên thay đổi cấu hình trái phép |
| Người nội bộ vô ý | Sai sót hoặc hành vi không chủ đích | Gửi nhầm tệp, cấu hình sai, làm lộ thông tin xác thực |
| Nhà cung cấp hoặc đối tác | Sự kiện bắt nguồn từ bên thứ ba hoặc phụ thuộc của họ | Nhà cung cấp bị xâm nhập, nhân viên hỗ trợ dùng quyền sai mục đích |
| Lỗi công nghệ hoặc quy trình | Hỏng hóc, sai cấu hình, lỗi phần mềm hoặc thiết kế | Cơ sở dữ liệu lỗi, cập nhật gây gián đoạn, quy trình triển khai thiếu kiểm tra |
| Môi trường và vật lý | Điều kiện tự nhiên hoặc vật lý gây ảnh hưởng | Cháy, ngập, mất điện, mất thiết bị, truy cập trái phép vào phòng máy |

Phân loại nguồn đe dọa không đồng nghĩa với kết luận trách nhiệm. Khi chưa xác minh được nguyên nhân, nên ghi “chưa xác định” hoặc “đang điều tra” thay vì suy đoán tác nhân. Taxonomy cần cho phép cập nhật nguồn sau khi có bằng chứng mới.

## 7. Phân loại theo sự kiện và phương thức tấn công

Sự kiện mô tả điều có thể xảy ra trong kịch bản. Một số nhóm sự kiện thường gặp:

- **Chiếm danh tính hoặc tài khoản:** đánh cắp thông tin xác thực, chiếm phiên, lạm dụng quyền hoặc vượt qua xác thực.
- **Truy cập trái phép:** xem, sửa, xóa hoặc xuất dữ liệu ngoài phạm vi được phép.
- **Khai thác lỗ hổng:** lợi dụng lỗi phần mềm, cấu hình hoặc thành phần phụ thuộc.
- **Mã độc và phá hoại:** cài mã độc, mã hóa dữ liệu, xóa dữ liệu hoặc làm suy giảm hệ thống.
- **Từ chối dịch vụ:** làm cạn tài nguyên hoặc khiến dịch vụ không đáp ứng yêu cầu hợp lệ.
- **Rò rỉ hoặc thất thoát dữ liệu:** dữ liệu rời khỏi phạm vi kiểm soát do tấn công, sai sót hoặc chia sẻ không phù hợp.
- **Thay đổi trái phép:** sửa cấu hình, giao dịch, hồ sơ hoặc dữ liệu làm mất tính toàn vẹn.
- **Gián đoạn dịch vụ:** hệ thống, mạng, nhà cung cấp hoặc nguồn lực không sẵn sàng.
- **Lạm dụng chuỗi cung ứng:** sử dụng phần mềm, cập nhật, tài khoản hoặc dịch vụ bên thứ ba làm đường xâm nhập.
- **Xâm nhập vật lý:** truy cập thiết bị, phương tiện hoặc khu vực hạn chế để tác động đến hệ thống và dữ liệu.

Không nên coi tên kỹ thuật của một phương thức tấn công là toàn bộ rủi ro. Ví dụ, “phishing” là một phương thức lừa đảo; rủi ro cần nêu được tài khoản hoặc dữ liệu nào có thể bị ảnh hưởng, sự kiện sau khi người dùng bị lừa và hậu quả đối với mục tiêu.

## 8. Phân loại theo tài sản và mục tiêu bị ảnh hưởng

Phân loại theo tài sản giúp xác định nơi rủi ro hiện diện; phân loại theo mục tiêu hoặc tác động giúp hiểu vì sao kịch bản quan trọng. Hai chiều này bổ sung cho nhau.

### Theo loại tài sản

- **Dữ liệu:** dữ liệu cá nhân, tài chính, khách hàng, nhân sự, sở hữu trí tuệ, dữ liệu vận hành.
- **Danh tính và thông tin xác thực:** tài khoản người dùng, tài khoản quản trị, khóa, chứng thư, token.
- **Ứng dụng và phần mềm:** ứng dụng nghiệp vụ, API, nền tảng, thư viện và phần mềm điều khiển.
- **Hạ tầng và mạng:** máy chủ, thiết bị mạng, vùng đám mây, đường truyền và trung tâm dữ liệu.
- **Thiết bị đầu cuối:** máy tính, thiết bị di động, máy trạm kỹ thuật và thiết bị IoT.
- **Dịch vụ và quy trình:** thanh toán, bán hàng, chăm sóc khách hàng, sản xuất và hỗ trợ.
- **Nhà cung cấp và quan hệ phụ thuộc:** dịch vụ định danh, lưu trữ, xử lý dữ liệu, thanh toán và hỗ trợ.

### Theo mục tiêu hoặc tác động

- **Bí mật:** thông tin bị tiết lộ cho người không có thẩm quyền.
- **Toàn vẹn:** dữ liệu hoặc cấu hình bị thay đổi sai lệch, trái phép hoặc không thể xác minh.
- **Sẵn sàng:** dữ liệu hoặc dịch vụ không thể sử dụng khi cần.
- **Xác thực và trách nhiệm giải trình:** không thể xác minh ai đã thực hiện hành động hoặc chứng minh hành động hợp lệ.
- **Quyền riêng tư:** dữ liệu cá nhân bị xử lý, sử dụng hoặc tiết lộ không phù hợp.
- **Tuân thủ và pháp lý:** tổ chức không đáp ứng nghĩa vụ theo quy định hoặc hợp đồng.
- **Tài chính và vận hành:** mất doanh thu, tăng chi phí hoặc gián đoạn hoạt động.
- **Uy tín và niềm tin:** khách hàng, đối tác hoặc công chúng mất niềm tin.
- **An toàn con người và môi trường:** sự kiện số gây ảnh hưởng đến hoạt động vật lý, sức khỏe hoặc môi trường.

Một kịch bản có thể ảnh hưởng nhiều mục tiêu cùng lúc. Ví dụ, thay đổi trái phép thông tin nhận lương có thể tác động đến tính toàn vẹn, tài chính, quyền riêng tư và uy tín.

## 9. Phân loại theo điểm yếu và miền kiểm soát

Chiều điểm yếu giúp hiểu điều kiện làm tăng khả năng xảy ra hoặc mức độ tác động. Chiều miền kiểm soát giúp xác định năng lực cần được xem xét hoặc cải thiện.

| Nhóm điểm yếu/điều kiện | Ví dụ | Miền kiểm soát liên quan |
|---|---|---|
| Danh tính và quyền | Mật khẩu yếu, tài khoản dùng chung, quyền đặc quyền rộng | IAM, MFA, PAM, rà soát quyền, phân tách nhiệm vụ |
| Cấu hình và tài sản | Thiết lập mặc định, tài sản không kiểm kê, dịch vụ phơi lộ | Quản lý tài sản, cấu hình an toàn, quản lý thay đổi |
| Phần mềm và lỗ hổng | Thành phần lỗi thời, lỗi mã, thư viện dễ bị khai thác | SSDLC, vá lỗi, kiểm thử, quản lý phụ thuộc |
| Dữ liệu và khóa | Không phân loại, mã hóa thiếu, khóa không được quản lý | Quản trị dữ liệu, mã hóa, quản lý khóa, lưu giữ |
| Mạng và kết nối | Phân đoạn yếu, truy cập từ xa không kiểm soát | Bảo vệ mạng, Zero Trust theo bối cảnh, giám sát kết nối |
| Con người và quy trình | Đào tạo thiếu, phê duyệt không rõ, thao tác thủ công dễ sai | Nhận thức, quy trình, phân tách nhiệm vụ, kiểm tra chéo |
| Giám sát và ứng phó | Thiếu log, cảnh báo không có người xử lý | Logging, SIEM, phát hiện, ứng phó sự cố |
| Phục hồi và phụ thuộc | Sao lưu không kiểm thử, điểm lỗi đơn lẻ | Backup, DR, BCP, quản lý nhà cung cấp |

Một kịch bản có thể liên quan nhiều miền kiểm soát. Không nên gán trách nhiệm chỉ dựa trên tên nhóm kỹ thuật; cần xác định ai sở hữu tài sản, ai sở hữu rủi ro và ai chịu trách nhiệm vận hành từng kiểm soát.

## 10. Từ taxonomy đến phát biểu rủi ro có thể đánh giá

Taxonomy cần hỗ trợ xây dựng phát biểu rủi ro cụ thể. Một cấu trúc hữu ích là:

> Do **[nguồn đe dọa hoặc điều kiện]**, **[sự kiện rủi ro]** có thể xảy ra đối với **[tài sản/quy trình]**, dẫn đến **[tác động đến mục tiêu]**.

Ví dụ:

> Do tài khoản quản trị của nhà cung cấp không được giới hạn theo thời gian và chưa áp dụng xác thực mạnh, tài khoản có thể bị chiếm dụng để truy cập hệ thống quản lý khách hàng, dẫn đến việc dữ liệu cá nhân bị xem hoặc xuất trái phép và ảnh hưởng đến nghĩa vụ bảo vệ dữ liệu.

Từ phát biểu này, có thể gắn các nhãn taxonomy:

| Chiều | Phân loại ví dụ |
|---|---|
| Nhóm rủi ro chính | Bên thứ ba và chuỗi cung ứng |
| Nhóm liên quan | Danh tính và kiểm soát truy cập; dữ liệu và quyền riêng tư |
| Tài sản | Tài khoản hỗ trợ; hệ thống quản lý khách hàng; dữ liệu cá nhân |
| Nguồn đe dọa | Nhà cung cấp hoặc tác nhân bên ngoài chiếm tài khoản |
| Sự kiện | Chiếm tài khoản; truy cập và xuất dữ liệu trái phép |
| Điểm yếu | Thiếu MFA; quyền rộng; thiếu giới hạn thời gian |
| Bề mặt phơi nhiễm | Truy cập từ xa của bên thứ ba |
| Tác động | Mất bí mật; ảnh hưởng quyền riêng tư; nghĩa vụ pháp lý và uy tín |
| Miền kiểm soát | IAM/PAM; quản lý nhà cung cấp; giám sát truy cập; bảo vệ dữ liệu |

Taxonomy giúp phân tích sâu hơn nhưng không thay thế đánh giá. Nhóm đánh giá vẫn cần xác định khả năng xảy ra, tác động, kiểm soát hiện tại, mức rủi ro và quyết định xử lý dựa trên bằng chứng.

## 11. Taxonomy khác gì risk register và danh mục mối đe dọa?

Các công cụ này thường được dùng cùng nhau nhưng có mục đích khác nhau.

| Thành phần | Nội dung | Câu hỏi trả lời |
|---|---|---|
| Risk taxonomy | Cấu trúc nhóm và nhãn phân loại rủi ro | Rủi ro thuộc loại nào và có thể nhìn theo những chiều nào? |
| Risk register | Hồ sơ các rủi ro cụ thể, chủ sở hữu, đánh giá, quyết định và hành động | Rủi ro nào đang tồn tại, mức độ ra sao và ai xử lý? |
| Threat catalogue/intelligence | Danh sách tác nhân, mối đe dọa, xu hướng và thông tin về khả năng tấn công | Ai hoặc điều gì có thể gây hại và đang có xu hướng nào? |
| Vulnerability inventory | Danh sách điểm yếu kỹ thuật hoặc cấu hình được phát hiện | Tài sản nào có điểm yếu cần xác minh hoặc khắc phục? |
| Incident classification | Phân loại sự cố đã xảy ra để điều phối và báo cáo | Sự cố đang diễn ra thuộc loại nào và cần xử lý theo quy trình nào? |

Một lỗ hổng có thể được ghi trong hệ thống quản lý lỗ hổng, liên kết với tài sản, gắn một hoặc nhiều nhãn taxonomy và tạo đầu vào cho một hoặc nhiều kịch bản rủi ro. Một sự cố thực tế có thể được phân loại theo taxonomy để cập nhật risk register và phân tích xu hướng.

## 12. Phân loại một kịch bản theo nhiều chiều: ví dụ ransomware

Giả sử một tổ chức vận hành hệ thống quản lý đơn hàng và dữ liệu khách hàng. Một tài khoản quản trị bị chiếm, mã độc lan đến máy chủ và mã hóa dữ liệu. Dịch vụ xử lý đơn hàng bị gián đoạn; một số bản sao lưu trực tuyến có nguy cơ bị ảnh hưởng.

Kịch bản có thể được phân loại như sau:

| Chiều | Phân loại |
|---|---|
| Nhóm chính | Rủi ro hạ tầng và vận hành |
| Nhóm liên quan | Danh tính và truy cập; dữ liệu; liên tục hoạt động và phục hồi |
| Tài sản | Máy chủ ứng dụng; cơ sở dữ liệu đơn hàng; bản sao lưu; tài khoản quản trị |
| Nguồn đe dọa | Tác nhân bên ngoài có chủ đích |
| Sự kiện | Chiếm tài khoản; triển khai mã độc; mã hóa dữ liệu; gián đoạn dịch vụ |
| Điểm yếu | Tài khoản đặc quyền thiếu bảo vệ; phân đoạn chưa đủ; bản sao lưu kết nối với môi trường chính |
| Bề mặt phơi nhiễm | Truy cập từ xa hoặc thiết bị đầu cuối quản trị |
| Tác động | Mất sẵn sàng; có thể mất toàn vẹn; tổn thất tài chính và ảnh hưởng khách hàng |
| Miền kiểm soát | IAM/PAM; bảo vệ đầu cuối; phân đoạn mạng; backup; giám sát; ứng phó và DR |

Việc gắn nhiều nhãn giúp tổ chức thấy rằng xử lý mã độc đơn thuần có thể chưa đủ. Nếu nguyên nhân liên quan đến tài khoản đặc quyền và bản sao lưu, kế hoạch xử lý cần cải thiện cả quản lý danh tính lẫn khả năng phục hồi. Khi tổng hợp nhiều kịch bản ransomware, tổ chức có thể xác định các điểm yếu lặp lại và ưu tiên đầu tư ở cấp chương trình.

## 13. Quy trình xây dựng và áp dụng taxonomy

Taxonomy nên được thiết kế dựa trên mục tiêu quản trị và cách tổ chức thực sự ghi nhận rủi ro. Có thể triển khai theo các bước sau:

### Bước 1: Xác định mục đích và người sử dụng

Làm rõ taxonomy sẽ hỗ trợ việc gì: đăng ký rủi ro, báo cáo lãnh đạo, phân tích xu hướng, lập kế hoạch kiểm toán, quản lý nhà cung cấp hay ưu tiên đầu tư. Xác định nhóm người dùng như chủ sở hữu rủi ro, chuyên gia an toàn thông tin, quản lý hệ thống và kiểm toán.

### Bước 2: Xác định phạm vi

Quyết định phạm vi gồm toàn tổ chức, một đơn vị, một dịch vụ hay một nhóm tài sản. Xác định ranh giới giữa an ninh mạng, an toàn thông tin, quyền riêng tư, rủi ro công nghệ, rủi ro vận hành và rủi ro bên thứ ba. Các miền có thể giao nhau; cần quy định cách gắn nhãn và chủ sở hữu khi có nhiều bên liên quan.

### Bước 3: Chọn các chiều phân loại

Chọn các chiều cần thiết như nhóm rủi ro chính, tài sản, nguồn đe dọa, sự kiện, điểm yếu, tác động, miền kiểm soát và chủ sở hữu. Không nhất thiết triển khai mọi chiều ngay từ đầu. Ưu tiên những chiều giúp ra quyết định và có thể thu thập dữ liệu đáng tin cậy.

### Bước 4: Xây dựng định nghĩa và ví dụ

Mỗi nhóm cần mã, tên, định nghĩa, phạm vi bao gồm, trường hợp loại trừ, ví dụ và hướng dẫn gắn nhãn. Cần xác định một kịch bản có thể mang nhiều nhãn hay phải chọn nhóm chính cùng nhóm phụ.

### Bước 5: Thử nghiệm với rủi ro thực tế

Áp dụng taxonomy cho một tập kịch bản đại diện từ các đơn vị khác nhau. Kiểm tra xem người đánh giá có phân loại nhất quán không, có nhóm quá rộng hoặc quá hẹp không và có nhiều trường hợp không biết xếp vào đâu không. Điều chỉnh định nghĩa dựa trên kết quả thử nghiệm.

### Bước 6: Tích hợp vào quy trình và công cụ

Đưa mã và nhãn taxonomy vào mẫu đánh giá, risk register, quy trình sự cố, hồ sơ nhà cung cấp và báo cáo. Nếu dùng công cụ quản lý rủi ro, cần cấu hình danh mục và trường dữ liệu để tránh mỗi nhóm tự tạo tên khác nhau cho cùng một loại rủi ro.

### Bước 7: Đào tạo và hướng dẫn

Hướng dẫn người dùng cách chọn nhóm chính, gắn nhãn phụ, ghi nhận trường hợp chưa xác định và yêu cầu bằng chứng. Sử dụng ví dụ thực tế để giảm cách hiểu khác nhau giữa các đơn vị.

### Bước 8: Theo dõi chất lượng và cải tiến

Định kỳ phân tích nhãn được dùng nhiều, nhãn không được dùng, trường hợp phân loại khác nhau và rủi ro không có nhóm phù hợp. Cập nhật taxonomy có kiểm soát, thông báo thay đổi và giữ khả năng so sánh dữ liệu lịch sử.

## 14. Quản trị taxonomy và chất lượng dữ liệu

Taxonomy là một tài sản quản trị cần có chủ sở hữu và quy trình duy trì. Nếu không có quản trị, các nhóm có thể tự tạo nhãn, thay đổi định nghĩa hoặc sử dụng cùng một thuật ngữ với ý nghĩa khác nhau.

Một mô hình quản trị có thể bao gồm:

- **Chủ sở hữu taxonomy:** chịu trách nhiệm về cấu trúc, định nghĩa, phiên bản và tính phù hợp với mục tiêu quản trị.
- **Hội đồng hoặc nhóm quản trị rủi ro:** xem xét thay đổi quan trọng, nhóm mới và tác động đến báo cáo.
- **Chủ sở hữu dữ liệu rủi ro:** bảo đảm thông tin được nhập đầy đủ, đúng định dạng và có bằng chứng.
- **Người đánh giá:** áp dụng hướng dẫn, ghi rõ giả định và đề xuất nhãn mới khi taxonomy chưa bao phủ.
- **Kiểm toán hoặc đảm bảo độc lập:** đánh giá mức độ tuân thủ quy trình và chất lượng phân loại khi phù hợp.

### Định nghĩa, mã và phiên bản

Mỗi mục nên có mã ổn định, tên hiển thị, định nghĩa, nhóm cha (nếu có), ngày hiệu lực, trạng thái và người phê duyệt. Khi thay đổi, cần ghi lịch sử, lý do, ánh xạ từ mã cũ sang mã mới và cách xử lý báo cáo lịch sử.

Không nên đổi mã chỉ vì đổi cách viết tên. Nếu một nhóm được tách thành hai nhóm con, cần xác định cách phân loại lại dữ liệu cũ và ghi nhận những trường hợp không đủ thông tin để ánh xạ chính xác.

### Kiểm soát chất lượng phân loại

Chất lượng taxonomy có thể được theo dõi qua:

- Tỷ lệ hồ sơ có nhóm rủi ro chính và các chiều bắt buộc.
- Tỷ lệ hồ sơ có định nghĩa kịch bản rõ ràng thay vì chỉ có nhãn chung.
- Số lượng nhãn “khác” hoặc “chưa xác định” và nguyên nhân.
- Mức độ nhất quán khi nhiều người phân loại cùng một loại kịch bản.
- Tỷ lệ rủi ro không có chủ sở hữu hoặc không liên kết với tài sản.
- Số lần thay đổi taxonomy và mức ảnh hưởng đến báo cáo lịch sử.

Không nên đặt mục tiêu loại bỏ hoàn toàn nhãn “chưa xác định”. Trong điều tra ban đầu, nguồn đe dọa hoặc phương thức có thể chưa rõ. Ghi nhận sự không chắc chắn trung thực tốt hơn là ép người dùng chọn một nhãn sai.

## 15. Sử dụng taxonomy để tổng hợp và báo cáo rủi ro

Taxonomy giúp tổng hợp rủi ro theo nhiều chiều để lãnh đạo nhận diện xu hướng. Ví dụ, tổ chức có thể xem:

- Nhóm rủi ro nào có nhiều kịch bản vượt khẩu vị nhất?
- Tài sản hoặc dịch vụ nào xuất hiện trong nhiều kịch bản nghiêm trọng?
- Bao nhiêu rủi ro liên quan đến tài khoản đặc quyền hoặc nhà cung cấp?
- Nhóm tác động nào tăng trong quý gần nhất?
- Những miền kiểm soát nào thường xuyên xuất hiện trong các phát hiện kiểm toán?
- Rủi ro nào cùng phụ thuộc một nền tảng hoặc nhà cung cấp?
- Nhóm rủi ro nào có nhiều hành động khắc phục quá hạn?

### Phân tích tập trung và tương quan

Nhiều rủi ro có thể cùng chia sẻ một nguyên nhân hoặc phụ thuộc. Chẳng hạn, nhiều ứng dụng cùng dùng một dịch vụ định danh; nếu dịch vụ đó bị gián đoạn hoặc bị xâm nhập, nhiều tài sản có thể chịu ảnh hưởng đồng thời. Taxonomy theo tài sản, phụ thuộc, sự kiện và miền kiểm soát giúp phát hiện sự tập trung này.

Không nên cộng điểm của các rủi ro riêng lẻ một cách máy móc để suy ra rủi ro tổng thể. Các kịch bản có thể phụ thuộc, trùng lặp hoặc cùng phát sinh từ một nguyên nhân. Cần phân tích tương quan, phạm vi ảnh hưởng và khả năng xảy ra đồng thời trước khi tổng hợp.

### Chỉ số có thể theo dõi

| Chỉ số | Ý nghĩa |
|---|---|
| Số rủi ro theo nhóm taxonomy và mức độ | Cho thấy phân bố rủi ro theo loại và mức ưu tiên |
| Tỷ lệ rủi ro vượt ngưỡng theo từng nhóm | Nhận diện nhóm cần chuyển cấp hoặc đầu tư |
| Tỷ lệ rủi ro có chủ sở hữu theo nhóm | Đánh giá mức độ rõ ràng của trách nhiệm |
| Số kịch bản liên quan cùng tài sản hoặc nhà cung cấp | Phát hiện điểm tập trung và phụ thuộc |
| Xu hướng sự cố theo nhóm sự kiện | Theo dõi thay đổi của môi trường đe dọa và hiệu quả kiểm soát |
| Tỷ lệ hành động quá hạn theo miền kiểm soát | Xác định năng lực xử lý còn yếu |
| Tỷ lệ hồ sơ có nhãn chưa xác định hoặc khác | Đánh giá độ phù hợp của taxonomy và hướng dẫn |

Chỉ số cần được xem cùng chất lượng dữ liệu và phạm vi. Số lượng rủi ro trong một nhóm tăng có thể do môi trường xấu đi, do tổ chức cải thiện khả năng phát hiện hoặc do thay đổi cách phân loại. Cần ghi nhận các thay đổi phương pháp để diễn giải xu hướng chính xác.

## 16. Những sai lầm thường gặp khi dùng taxonomy

- **Coi taxonomy là danh sách mối đe dọa:** taxonomy cần bao gồm nhiều chiều như tài sản, sự kiện, điểm yếu, tác động và miền kiểm soát.
- **Gộp loại rủi ro với mức độ rủi ro:** “rủi ro dữ liệu” là nhóm phân loại; “cao” là mức đánh giá. Hai thuộc tính cần được lưu riêng.
- **Ép mỗi kịch bản chỉ có một nhãn:** rủi ro thường liên quan nhiều tài sản, nguồn, sự kiện và tác động. Nên hỗ trợ nhãn chính và nhãn phụ.
- **Nhóm quá rộng:** nhãn như “rủi ro công nghệ” không đủ hữu ích nếu không có định nghĩa hoặc phân nhóm phù hợp.
- **Nhóm quá chi tiết:** quá nhiều nhãn làm người dùng khó chọn và dữ liệu bị phân mảnh.
- **Dùng thuật ngữ không có định nghĩa:** cùng một tên có thể được hiểu khác nhau giữa các bộ phận.
- **Phân loại theo giải pháp thay vì rủi ro:** “rủi ro firewall” không cho biết tài sản, sự kiện và hậu quả nào cần quản lý.
- **Suy đoán nguồn đe dọa khi chưa có bằng chứng:** cần dùng trạng thái chưa xác định và cập nhật khi có thông tin mới.
- **Thay đổi taxonomy mà không quản lý lịch sử:** làm mất khả năng so sánh và truy vết dữ liệu qua các kỳ.
- **Cho rằng báo cáo theo taxonomy tự động thể hiện mức rủi ro:** cần phân tích khả năng, tác động, kiểm soát và rủi ro còn lại.

## 17. Ví dụ tổng hợp: phân loại rủi ro cho nền tảng bán hàng trực tuyến

Giả sử một doanh nghiệp vận hành nền tảng bán hàng trực tuyến gồm ứng dụng khách hàng, hệ thống quản lý đơn hàng, cổng thanh toán, cơ sở dữ liệu khách hàng và dịch vụ đám mây. Tổ chức muốn sử dụng taxonomy chung để các đơn vị kinh doanh, công nghệ và an toàn thông tin có thể ghi nhận rủi ro nhất quán.

Một số kịch bản có thể được phân loại như sau:

| Kịch bản | Nhóm chính | Nhãn liên quan | Tác động chính |
|---|---|---|---|
| Tài khoản quản trị bị chiếm và dữ liệu khách hàng bị xuất | Danh tính và truy cập | Dữ liệu; bên thứ ba nếu tài khoản thuộc nhà cung cấp; truy cập trái phép | Bí mật, quyền riêng tư, pháp lý, uy tín |
| API kiểm tra đơn hàng cho phép người dùng xem đơn của người khác | Ứng dụng và phát triển phần mềm | Phân quyền; dữ liệu; khai thác API | Bí mật, quyền riêng tư, tuân thủ |
| Cấu hình lưu trữ đám mây làm dữ liệu đơn hàng bị phơi lộ | Đám mây và dịch vụ số | Cấu hình; dữ liệu; phơi nhiễm internet | Bí mật, pháp lý, uy tín |
| Nhà cung cấp thanh toán ngừng dịch vụ trong giờ cao điểm | Bên thứ ba và chuỗi cung ứng | Sẵn sàng; phụ thuộc tập trung; liên tục hoạt động | Vận hành, tài chính, khách hàng |
| Mã độc mã hóa máy chủ quản lý đơn hàng | Hạ tầng và vận hành | Danh tính; mã độc; phục hồi | Sẵn sàng, toàn vẹn, tài chính |
| Nhân viên gửi nhầm bảng dữ liệu khách hàng cho đối tác | Con người và kỹ thuật xã hội | Dữ liệu; quy trình; chia sẻ thông tin | Bí mật, quyền riêng tư, hợp đồng |

Với taxonomy, doanh nghiệp có thể tổng hợp để thấy rằng nhiều kịch bản cùng ảnh hưởng dữ liệu khách hàng, một số kịch bản cùng phụ thuộc vào nhà cung cấp và nhiều vấn đề có liên quan đến phân quyền. Từ đó, tổ chức có thể cân nhắc chương trình chung như phân loại dữ liệu, quản lý danh tính, rà soát API, giám sát nhà cung cấp và diễn tập phục hồi.

Mỗi kịch bản vẫn cần một hồ sơ riêng với chủ sở hữu, đánh giá, quyết định và hành động. Việc hai rủi ro có cùng nhãn không có nghĩa chúng có cùng mức độ hoặc có thể dùng chung một kế hoạch xử lý.

## 18. Cách triển khai taxonomy theo từng giai đoạn

Đối với tổ chức chưa có taxonomy thống nhất, có thể triển khai từng bước:

1. **Bắt đầu từ nhóm cấp cao:** xác định các miền rủi ro chính phù hợp với mô hình kinh doanh và tài sản.
2. **Định nghĩa một số chiều cốt lõi:** tài sản, nguồn đe dọa, sự kiện, điểm yếu, tác động và miền kiểm soát.
3. **Viết hướng dẫn phân loại:** định nghĩa, ví dụ, trường hợp loại trừ và quy tắc nhãn chính/phụ.
4. **Thử với hồ sơ thực tế:** dùng các kịch bản từ nhiều đơn vị để kiểm tra tính rõ ràng và nhất quán.
5. **Liên kết với risk register:** bổ sung trường taxonomy mà không làm mất thông tin về chủ sở hữu, mức rủi ro, hành động và bằng chứng.
6. **Đào tạo người dùng:** hướng dẫn phân loại, cách xử lý thông tin chưa xác định và cách đề xuất nhóm mới.
7. **Báo cáo theo nhiều chiều:** sử dụng taxonomy để nhận diện xu hướng, rủi ro tập trung và khoảng trống kiểm soát.
8. **Quản trị thay đổi:** chỉ định chủ sở hữu, kiểm soát phiên bản và duy trì ánh xạ dữ liệu lịch sử.
9. **Đánh giá hiệu quả:** kiểm tra taxonomy có hỗ trợ quyết định, giảm nhầm lẫn và cải thiện chất lượng hồ sơ hay không.

Taxonomy rủi ro an ninh mạng tạo nền tảng ngôn ngữ và cấu trúc chung cho quản trị rủi ro. Khi các kịch bản được phân loại theo tài sản, nguồn đe dọa, sự kiện, điểm yếu, tác động và miền kiểm soát, tổ chức có thể nhìn thấy mối liên hệ giữa các rủi ro, xác định nơi tập trung và phân bổ nguồn lực có căn cứ. Kết hợp taxonomy với đánh giá, trách nhiệm rõ ràng, quyết định xử lý và bằng chứng sẽ giúp lãnh đạo theo dõi rủi ro an ninh mạng một cách nhất quán và có thể giải trình.
