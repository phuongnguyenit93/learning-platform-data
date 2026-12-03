# Security roadmap

Trong chương **Chiến lược bảo mật**, *security roadmap* là lộ trình có thứ tự ưu tiên để đưa năng lực an toàn thông tin từ trạng thái hiện tại đến trạng thái mục tiêu. Lộ trình mô tả những sáng kiến cần thực hiện, lý do cần thực hiện, người chịu trách nhiệm, nguồn lực, mốc thời gian, quan hệ phụ thuộc và kết quả cần đạt. Nó giúp tổ chức chuyển định hướng bảo mật thành một danh mục công việc có thể quản trị và theo dõi.

Trong module **SECURITY_GOVERNANCE_RISK**, security roadmap phải xuất phát từ tài sản và hoạt động cần bảo vệ, khẩu vị rủi ro, đánh giá tác động và các rủi ro còn lại. Lộ trình cần cho thấy tổ chức sẽ xây dựng chính sách, phân định trách nhiệm, triển khai biện pháp ứng phó và tạo bằng chứng như thế nào để hỗ trợ quyết định quản trị và kiểm toán.

## 1. Security roadmap là gì và dùng để làm gì?

Security roadmap là kế hoạch định hướng theo thời gian cho các cải tiến bảo mật. Nó thường bao gồm:

- **Mục tiêu:** trạng thái hoặc năng lực bảo mật cần đạt.
- **Sáng kiến:** nhóm công việc có đầu ra cụ thể, chẳng hạn chuẩn hóa quản lý tài khoản đặc quyền hoặc cải thiện quy trình đánh giá nhà cung cấp.
- **Ưu tiên:** thứ tự thực hiện dựa trên rủi ro, giá trị, yêu cầu bắt buộc, chi phí và khả năng triển khai.
- **Lộ trình:** giai đoạn, mốc quyết định, phụ thuộc và thời hạn.
- **Quyền sở hữu:** người bảo trợ, chủ sở hữu sáng kiến, nhóm thực hiện và người phê duyệt.
- **Nguồn lực:** ngân sách, nhân sự, công nghệ, thời gian và năng lực cần thiết.
- **Đo lường:** chỉ số đầu ra, chỉ số hiệu quả và mức rủi ro còn lại sau khi triển khai.

Roadmap trả lời các câu hỏi: tổ chức cần cải thiện điều gì, tại sao cần cải thiện, việc nào làm trước, ai chịu trách nhiệm, cần nguồn lực gì và làm sao biết kết quả đã đạt.

Một chiến lược bảo mật nêu định hướng, nguyên tắc và lựa chọn dài hạn. Security roadmap cụ thể hóa chiến lược thành các sáng kiến được sắp xếp theo trình tự và thời gian. Kế hoạch dự án đi sâu hơn vào phạm vi, công việc và lịch thực hiện của từng sáng kiến. Ba cấp này liên kết với nhau: roadmap cần phản ánh lựa chọn chiến lược, còn các dự án cần tạo ra kết quả đã cam kết trong roadmap.

## 2. Bắt đầu từ mục tiêu kinh doanh và bối cảnh rủi ro

Lộ trình bảo mật chỉ có ý nghĩa khi gắn với hoạt động mà tổ chức cần duy trì hoặc phát triển. Trước khi đề xuất công nghệ hay biện pháp kiểm soát, cần hiểu:

- Tổ chức cung cấp sản phẩm, dịch vụ hoặc quy trình nào và đâu là hoạt động trọng yếu.
- Tài sản thông tin, dữ liệu, hệ thống, con người và nhà cung cấp nào hỗ trợ các hoạt động đó.
- Những yêu cầu pháp lý, hợp đồng, quy định ngành và cam kết với khách hàng nào cần đáp ứng.
- Các mối đe dọa, điểm yếu, sự cố và thay đổi công nghệ nào có thể ảnh hưởng đến mục tiêu.
- Mức rủi ro nào tổ chức có thể chấp nhận và trường hợp nào phải trình cấp cao hơn.
- Những thay đổi kinh doanh dự kiến trong kỳ, như mở rộng thị trường, chuyển dịch lên đám mây, tích hợp hệ thống hoặc sử dụng nhà cung cấp mới.

Ví dụ, một doanh nghiệp mở rộng dịch vụ trực tuyến có thể cần ưu tiên quản lý danh tính, bảo vệ API, giám sát hoạt động và ứng phó sự cố. Một tổ chức phụ thuộc nhiều vào nhà cung cấp có thể cần nâng cao đánh giá bên thứ ba, quản lý hợp đồng, kiểm soát quyền truy cập và giám sát dịch vụ thuê ngoài.

Mỗi sáng kiến trong roadmap nên chỉ ra mục tiêu hoặc rủi ro mà nó hỗ trợ. Nếu không thể giải thích mối liên hệ này, tổ chức khó đánh giá sáng kiến có thực sự cần thiết hay không.

## 3. Đánh giá hiện trạng và xác định khoảng cách

Roadmap cần dựa trên bằng chứng về trạng thái hiện tại (*current state*). Đánh giá hiện trạng có thể xem xét các nhóm năng lực sau:

| Nhóm năng lực | Nội dung cần xem xét | Bằng chứng tham khảo |
|---|---|---|
| Governance và chính sách | Vai trò, quyền quyết định, chính sách, ngoại lệ và cơ chế giám sát | Chính sách đã phê duyệt, ma trận trách nhiệm, biên bản quản trị |
| Quản lý tài sản và dữ liệu | Danh mục tài sản, chủ sở hữu, phân loại, vòng đời và luồng dữ liệu | Danh mục tài sản, bản đồ dữ liệu, hồ sơ chủ sở hữu |
| Quản trị rủi ro | Phương pháp đánh giá, khẩu vị rủi ro, xử lý và theo dõi rủi ro còn lại | Hồ sơ rủi ro, kế hoạch xử lý, quyết định chấp nhận rủi ro |
| Danh tính và truy cập | Vòng đời tài khoản, xác thực, quyền đặc quyền và rà soát quyền | Báo cáo quyền truy cập, nhật ký cấp và thu hồi tài khoản |
| Bảo vệ hạ tầng và ứng dụng | Cấu hình an toàn, quản lý lỗ hổng, phát triển an toàn và thay đổi | Kết quả quét, hồ sơ thay đổi, báo cáo kiểm thử |
| Giám sát và ứng phó | Thu thập nhật ký, phát hiện, phân loại, xử lý và học hỏi từ sự cố | Nhật ký, cảnh báo, hồ sơ sự cố, kết quả diễn tập |
| Liên tục hoạt động | Sao lưu, khôi phục, khả năng chịu lỗi và kế hoạch duy trì dịch vụ | Kết quả kiểm thử khôi phục, kế hoạch liên tục |
| Nhà cung cấp | Thẩm định, điều khoản bảo mật, giám sát và kết thúc quan hệ | Hồ sơ đánh giá nhà cung cấp, hợp đồng, báo cáo dịch vụ |
| Nhân sự và nhận thức | Đào tạo theo vai trò, quy trình tiếp nhận và thay đổi nhân sự | Kế hoạch đào tạo, kết quả đánh giá, xác nhận chính sách |
| Đảm bảo và bằng chứng | Kiểm tra hiệu lực, lưu hồ sơ, theo dõi phát hiện và khắc phục | Báo cáo kiểm soát, hồ sơ kiểm toán, danh sách hành động |

Không nên chỉ dựa vào tự đánh giá. Cần đối chiếu phỏng vấn, tài liệu, cấu hình, nhật ký, kết quả kiểm tra và mẫu vận hành thực tế. Nếu bằng chứng chưa đủ, ghi nhận đó là khoảng trống thông tin thay vì mặc định năng lực đã tồn tại.

Từ hiện trạng, xác định **khoảng cách (gap)** giữa năng lực đang có và yêu cầu mục tiêu. Một khoảng cách tốt cần mô tả cụ thể:

- Năng lực hoặc kiểm soát nào đang thiếu hoặc chưa hiệu quả.
- Tài sản, quy trình hoặc mục tiêu nào bị ảnh hưởng.
- Rủi ro và tác động có thể phát sinh.
- Bằng chứng nào xác nhận khoảng cách.
- Điều kiện cần đạt để xem khoảng cách đã được đóng.

Ví dụ: “Quyền truy cập đặc quyền chưa được rà soát theo chu kỳ” là mô tả khoảng cách ban đầu. Mô tả có thể hành động hơn là: “Các tài khoản quản trị trên hệ thống trọng yếu chưa có chủ sở hữu xác nhận định kỳ; chưa có quy trình thu hồi quyền khi người dùng chuyển vai trò; bằng chứng rà soát không được lưu tập trung”. Mô tả sau cho thấy rõ phạm vi và đầu ra cần xây dựng.

## 4. Xác định trạng thái mục tiêu

Trạng thái mục tiêu (*target state*) mô tả tổ chức muốn đạt điều gì sau khi thực hiện lộ trình. Mục tiêu cần cụ thể, đo được và gắn với rủi ro hoặc nhu cầu kinh doanh.

Một mục tiêu tốt thường nêu:

1. Phạm vi áp dụng: hệ thống, đơn vị, loại dữ liệu hoặc nhóm nhà cung cấp.
2. Năng lực cần có: quy trình, kiểm soát, công nghệ hoặc cơ chế quản trị.
3. Tiêu chí đạt: mức độ bao phủ, chất lượng, thời gian hoặc ngưỡng hiệu lực.
4. Chủ sở hữu: vai trò chịu trách nhiệm về kết quả.
5. Bằng chứng: hồ sơ dùng để xác nhận kết quả.

Ví dụ, mục tiêu “cải thiện quản lý truy cập” còn quá rộng. Có thể chuyển thành: “Các hệ thống trọng yếu sử dụng xác thực đa yếu tố (MFA) cho tài khoản quản trị; quyền đặc quyền được phê duyệt, ghi nhận chủ sở hữu và rà soát theo chu kỳ; các trường hợp không đáp ứng có ngoại lệ được phê duyệt và thời hạn khắc phục”.

Mục tiêu cũng cần thực tế. Một tổ chức không thể coi mọi năng lực đều phải đạt mức trưởng thành cao ngay lập tức. Trạng thái mục tiêu nên phản ánh khẩu vị rủi ro, nghĩa vụ bắt buộc, nguồn lực và mức độ quan trọng của từng tài sản.

## 5. Xây dựng và mô tả sáng kiến

Khoảng cách thường được nhóm thành các sáng kiến có đầu ra và chủ sở hữu. Một sáng kiến có thể bao gồm nhiều dự án hoặc thay đổi quy trình. Ví dụ:

| Sáng kiến | Khoảng cách được xử lý | Đầu ra mong đợi |
|---|---|---|
| Thiết lập governance và quyền quyết định | Vai trò, thẩm quyền và tuyến nâng cấp chưa rõ | Chính sách, ma trận trách nhiệm, ma trận ủy quyền và lịch rà soát |
| Hoàn thiện quản lý tài sản và dữ liệu | Danh mục thiếu chủ sở hữu hoặc phân loại | Danh mục được xác nhận, quy tắc phân loại và quy trình cập nhật |
| Nâng cao quản lý danh tính | Quyền đặc quyền và vòng đời tài khoản chưa kiểm soát | Quy trình cấp/thu hồi quyền, xác thực phù hợp, rà soát định kỳ |
| Cải thiện quản lý lỗ hổng | Phát hiện nhưng chưa có ưu tiên và thời hạn xử lý nhất quán | Quy trình phân loại, thời hạn xử lý theo mức rủi ro, báo cáo ngoại lệ |
| Nâng cao giám sát và ứng phó | Nhật ký và cảnh báo chưa bao phủ hệ thống trọng yếu | Nguồn nhật ký ưu tiên, kịch bản phát hiện, quy trình ứng phó và diễn tập |
| Tăng cường quản trị nhà cung cấp | Rủi ro bên thứ ba chưa được theo dõi xuyên suốt | Phân loại nhà cung cấp, thẩm định, điều khoản và rà soát định kỳ |
| Nâng cao đảm bảo và bằng chứng | Thiếu bằng chứng vận hành hoặc khắc phục | Danh mục bằng chứng, lịch kiểm tra, quy trình xử lý phát hiện |

Mỗi sáng kiến nên có bản mô tả tối thiểu gồm:

- Mã và tên sáng kiến.
- Vấn đề, rủi ro hoặc yêu cầu mà sáng kiến giải quyết.
- Phạm vi và đơn vị chịu ảnh hưởng.
- Kết quả đầu ra và tiêu chí nghiệm thu.
- Chủ sở hữu nghiệp vụ, người bảo trợ và nhóm thực hiện.
- Nguồn lực, chi phí dự kiến và năng lực cần thiết.
- Phụ thuộc, giả định và rủi ro triển khai.
- Mốc bắt đầu, mốc quyết định và thời điểm hoàn thành dự kiến.
- Chỉ số theo dõi và bằng chứng cần lưu.

Không nên gộp các công việc khác nhau vào một sáng kiến quá lớn đến mức không thể xác định trách nhiệm hoặc kiểm tra tiến độ. Ngược lại, không nên chia roadmap thành hàng trăm đầu việc kỹ thuật nhỏ khiến cấp quản trị không nhìn thấy mục tiêu và kết quả.

## 6. Ưu tiên sáng kiến theo rủi ro và giá trị

Nguồn lực thường có giới hạn, nên không thể triển khai mọi sáng kiến cùng lúc. Ưu tiên cần xét cả mức độ rủi ro và khả năng tạo giá trị.

Các tiêu chí có thể dùng:

- **Mức rủi ro được giảm:** mức độ giảm khả năng xảy ra hoặc tác động của sự cố.
- **Mức độ quan trọng của tài sản:** dữ liệu nhạy cảm, hệ thống trọng yếu và quy trình ảnh hưởng lớn đến khách hàng.
- **Tính bắt buộc:** yêu cầu pháp lý, hợp đồng, quy định hoặc cam kết cần đáp ứng.
- **Mức độ khẩn cấp:** lỗ hổng đang bị khai thác, sự cố gần đây hoặc thời hạn phải hoàn thành.
- **Phạm vi tác động:** số lượng hệ thống, đơn vị và người dùng được bảo vệ.
- **Chi phí và năng lực:** ngân sách, nhân lực, kỹ năng và thời gian triển khai.
- **Phụ thuộc:** sáng kiến nào cần hoàn thành trước để sáng kiến khác có thể bắt đầu.
- **Khả năng duy trì:** chi phí vận hành và năng lực sở hữu sau khi dự án kết thúc.

Có thể sử dụng thang điểm để hỗ trợ thảo luận. Ví dụ, chấm từng tiêu chí từ 1 đến 5, trong đó 5 là mức cao. Điểm ưu tiên minh họa có thể tính như sau:

$$
P = 0.35R + 0.25B + 0.20U + 0.10F + 0.10D
$$

Trong đó:

- **R:** mức giảm rủi ro dự kiến.
- **B:** mức quan trọng đối với hoạt động kinh doanh.
- **U:** tính khẩn cấp hoặc bắt buộc.
- **F:** tính khả thi về nguồn lực.
- **D:** mức đóng góp vào các phụ thuộc hoặc nền tảng cần thiết.

Trọng số chỉ là ví dụ để minh họa. Tổ chức cần thống nhất tiêu chí, thang điểm, trọng số và cách xử lý các yêu cầu bắt buộc. Điểm số không thay thế quyết định quản trị. Một yêu cầu pháp lý có thời hạn hoặc rủi ro vượt khẩu vị có thể cần được ưu tiên theo quy tắc bắt buộc dù điểm tổng thấp.

Ví dụ so sánh hai sáng kiến:

| Tiêu chí | Bảo vệ tài khoản quản trị | Làm mới cổng thông tin đào tạo |
|---|---:|---:|
| Giảm rủi ro | 5 | 2 |
| Quan trọng với hoạt động | 5 | 3 |
| Khẩn cấp | 5 | 2 |
| Khả thi | 4 | 4 |
| Hỗ trợ phụ thuộc | 4 | 2 |

Trong ví dụ này, bảo vệ tài khoản quản trị có ưu tiên cao hơn vì tác động đến hệ thống trọng yếu và khả năng ngăn truy cập trái phép. Điểm chỉ giúp làm rõ căn cứ; chủ sở hữu danh mục vẫn phải xem xét chi phí, thời hạn và các nghĩa vụ liên quan.

## 7. Sắp xếp roadmap theo giai đoạn và phụ thuộc

Một roadmap thường được chia thành các giai đoạn theo kết quả cần đạt, thay vì chỉ liệt kê ngày bắt đầu và kết thúc. Cấu trúc ba giai đoạn dưới đây là ví dụ tham khảo; thời lượng thực tế phụ thuộc quy mô và năng lực tổ chức.

| Giai đoạn | Trọng tâm | Ví dụ sáng kiến và kết quả |
|---|---|---|
| Ngắn hạn: ổn định và xử lý rủi ro cấp thiết | Xử lý rủi ro cao, thiết lập quyền sở hữu và tạo nền tảng kiểm soát | Xác nhận chủ sở hữu hệ thống trọng yếu; rà soát tài khoản đặc quyền; xử lý lỗ hổng nghiêm trọng; phê duyệt quy trình nâng cấp rủi ro |
| Trung hạn: chuẩn hóa và mở rộng | Chuẩn hóa quy trình, mở rộng phạm vi kiểm soát và tích hợp giám sát | Quản lý tài sản tập trung; triển khai rà soát truy cập định kỳ; chuẩn hóa đánh giá nhà cung cấp; cải thiện thu thập nhật ký |
| Dài hạn: tối ưu và nâng cao khả năng thích ứng | Tự động hóa, đo lường hiệu lực và cải tiến liên tục | Tự động hóa vòng đời danh tính; đo lường hiệu quả kiểm soát; diễn tập liên đơn vị; tích hợp dữ liệu rủi ro vào quyết định đầu tư |

Thứ tự triển khai cần phản ánh quan hệ phụ thuộc. Ví dụ, tự động hóa rà soát quyền truy cập cần có danh mục hệ thống, chủ sở hữu, dữ liệu định danh và quy tắc phê duyệt tương đối ổn định. Nếu triển khai công cụ trước khi xác định ai có quyền phê duyệt, hệ thống có thể tự động hóa một quy trình chưa rõ trách nhiệm.

Sơ đồ dưới đây minh họa cách các giai đoạn liên kết:

```mermaid
flowchart LR
    A["Hiện trạng và rủi ro"] --> B["Nền tảng governance"]
    B --> C["Chuẩn hóa kiểm soát"]
    C --> D["Tự động hóa và tối ưu"]
    D --> E["Đo lường và cải tiến liên tục"]
    B --> F["Xử lý rủi ro cấp thiết"]
    F --> C
```

Một số sáng kiến có thể chạy song song nếu không phụ thuộc lẫn nhau và không cạnh tranh cùng nguồn lực khan hiếm. Roadmap cần ghi rõ phụ thuộc kỹ thuật, dữ liệu, hợp đồng, nhân sự và quyết định quản trị để tránh lập lịch thiếu thực tế.

## 8. Gắn roadmap với chủ sở hữu, ngân sách và governance

Roadmap là một danh mục đầu tư và thay đổi. Vì vậy, cần có cơ chế quản trị danh mục:

- **Người bảo trợ (sponsor):** bảo đảm sáng kiến phù hợp với mục tiêu và có sự hỗ trợ ở cấp quản lý.
- **Chủ sở hữu sáng kiến:** chịu trách nhiệm về đầu ra, tiến độ, nguồn lực và báo cáo.
- **Chủ sở hữu rủi ro:** theo dõi rủi ro mà sáng kiến nhằm giảm và đánh giá rủi ro còn lại.
- **Chủ sở hữu kiểm soát:** bảo đảm kiểm soát được thiết kế, vận hành và có bằng chứng sau khi bàn giao.
- **Bộ phận an ninh thông tin hoặc quản trị rủi ro:** hướng dẫn phương pháp, tổng hợp mức độ rủi ro và hỗ trợ giám sát.
- **Tài chính và mua sắm:** xác nhận ngân sách, hợp đồng và chi phí vận hành.
- **Cấp phê duyệt danh mục:** quyết định ưu tiên, thay đổi phạm vi, điều chuyển nguồn lực và chấp nhận rủi ro theo thẩm quyền.

Mỗi sáng kiến cần có ngân sách triển khai và chi phí vận hành sau triển khai. Một giải pháp có chi phí mua sắm thấp nhưng đòi hỏi nhiều nhân lực duy trì có thể không bền vững. Cần tính đến giấy phép, tích hợp, đào tạo, hỗ trợ, lưu trữ, nâng cấp và thay đổi quy trình.

Quyết định tại các cổng quản trị có thể gồm:

1. **Đề xuất:** vấn đề và lợi ích dự kiến đã được mô tả.
2. **Phê duyệt:** phạm vi, người sở hữu, ngân sách và tiêu chí đạt đã được chấp thuận.
3. **Thực hiện:** tiến độ, rủi ro và phụ thuộc được theo dõi.
4. **Nghiệm thu:** đầu ra được kiểm tra bằng tiêu chí và bằng chứng.
5. **Bàn giao vận hành:** có chủ sở hữu kiểm soát, quy trình duy trì và nguồn lực thường xuyên.
6. **Đánh giá lợi ích:** xác nhận rủi ro giảm đến mức dự kiến và các vấn đề còn lại được quản lý.

Nếu sáng kiến làm phát sinh ngoại lệ hoặc rủi ro còn lại vượt khẩu vị, cần có quyết định của đúng cấp được ủy quyền. Việc hoàn thành dự án không đồng nghĩa rủi ro đã được loại bỏ.

## 9. Đo lường tiến độ và hiệu quả roadmap

Roadmap cần theo dõi cả tiến độ thực hiện lẫn kết quả bảo mật. Chỉ số tiến độ cho biết công việc có được thực hiện đúng kế hoạch; chỉ số hiệu quả cho biết rủi ro hoặc năng lực đã thay đổi như thế nào.

| Nhóm chỉ số | Ví dụ | Ý nghĩa |
|---|---|---|
| Tiến độ | Tỷ lệ mốc hoàn thành đúng hạn; số sáng kiến bị trễ | Theo dõi khả năng thực thi |
| Phạm vi | Tỷ lệ hệ thống trọng yếu đã áp dụng kiểm soát | Đo mức độ bao phủ |
| Hiệu lực | Tỷ lệ kiểm soát vượt qua kiểm tra; tỷ lệ phát hiện được khắc phục | Đánh giá chất lượng kiểm soát |
| Rủi ro | Số rủi ro cao còn mở; mức rủi ro còn lại; số ngoại lệ quá hạn | Theo dõi mức phơi nhiễm |
| Vận hành | Thời gian phát hiện và xử lý sự cố; tỷ lệ khôi phục đạt mục tiêu | Đánh giá khả năng vận hành và ứng phó |
| Quản trị | Tỷ lệ sáng kiến có chủ sở hữu; tỷ lệ quyết định có bằng chứng phê duyệt | Đánh giá accountability và governance |
| Giá trị | Mức giảm tổn thất dự kiến, giảm gián đoạn hoặc cải thiện khả năng đáp ứng nghĩa vụ | Liên kết đầu tư với mục tiêu kinh doanh |

Mỗi chỉ số cần có công thức, nguồn dữ liệu, tần suất, người chịu trách nhiệm, đường cơ sở (*baseline*) và mục tiêu. Ví dụ, “tỷ lệ hệ thống trọng yếu bật MFA” cần xác định hệ thống nào được tính, loại tài khoản nào nằm trong mẫu số và cách xử lý ngoại lệ. Nếu định nghĩa thay đổi giữa các kỳ, số liệu có thể tạo ra xu hướng sai lệch.

Cần phân biệt:

- **Đầu ra (output):** thứ được tạo ra, như chính sách, công cụ hoặc quy trình.
- **Kết quả (outcome):** thay đổi sau khi đầu ra được sử dụng, như giảm tài khoản không được kiểm soát.
- **Tác động (impact):** lợi ích rộng hơn, như giảm khả năng gián đoạn dịch vụ hoặc giảm thiệt hại khi xảy ra sự cố.

Một sáng kiến hoàn thành đúng hạn chỉ chứng minh tiến độ. Tổ chức cần kiểm tra kiểm soát có thực sự vận hành và rủi ro có giảm hay không.

## 10. Quản lý thay đổi và cập nhật roadmap

Roadmap là tài liệu sống. Nó cần được xem xét lại khi có thay đổi đáng kể:

- Mục tiêu kinh doanh, mô hình hoạt động hoặc thị trường.
- Tài sản mới, hệ thống mới, dữ liệu mới hoặc nhà cung cấp mới.
- Mối đe dọa, lỗ hổng, sự cố hoặc kết quả kiểm toán.
- Quy định, nghĩa vụ hợp đồng hoặc thời hạn tuân thủ.
- Ngân sách, nhân sự, năng lực hoặc phụ thuộc kỹ thuật.
- Kết quả thực tế khác xa giả định ban đầu.

Một thay đổi trong roadmap cần có lý do, tác động đến rủi ro, chi phí, thời hạn, phụ thuộc và người phê duyệt. Không nên tự động kéo dài sáng kiến bị trễ mà không xem xét liệu mức rủi ro trong thời gian chờ có chấp nhận được hay không.

Tổ chức có thể rà soát tiến độ hằng tháng ở cấp thực hiện, rà soát danh mục theo quý và đánh giá lại định hướng khi lập kế hoạch năm hoặc khi có biến động lớn. Chu kỳ cụ thể cần phù hợp với tốc độ thay đổi và mức rủi ro.

## 11. Ví dụ xây dựng security roadmap cho dịch vụ khách hàng trực tuyến

Một doanh nghiệp đang mở rộng cổng dịch vụ khách hàng. Dịch vụ xử lý thông tin cá nhân, kết nối hệ thống thanh toán và phụ thuộc nhà cung cấp đám mây. Đánh giá ban đầu phát hiện:

- Danh mục dữ liệu và hệ thống chưa đầy đủ.
- Quyền quản trị chưa được rà soát thống nhất.
- Một số dịch vụ chưa gửi nhật ký về hệ thống giám sát tập trung.
- Hồ sơ đánh giá nhà cung cấp chưa được cập nhật theo mức độ quan trọng.
- Kế hoạch ứng phó và khôi phục chưa được diễn tập cùng các nhóm liên quan.

Tổ chức đặt mục tiêu bảo vệ dữ liệu khách hàng, duy trì tính sẵn sàng của dịch vụ và có bằng chứng đáp ứng yêu cầu quản trị. Roadmap minh họa có thể như sau:

| Giai đoạn | Sáng kiến | Chủ sở hữu chính | Kết quả cần xác nhận |
|---|---|---|---|
| Ngắn hạn | Xác nhận danh mục tài sản, dữ liệu và chủ sở hữu | Chủ sở hữu dịch vụ và dữ liệu | Danh mục được xác nhận, phân loại và có người chịu trách nhiệm |
| Ngắn hạn | Rà soát quyền quản trị và xử lý quyền không cần thiết | Chủ sở hữu hệ thống | Danh sách tài khoản, phê duyệt quyền và bằng chứng rà soát |
| Ngắn hạn | Xử lý lỗ hổng nghiêm trọng và thiết lập quy trình ngoại lệ | Vận hành và an ninh thông tin | Lỗ hổng được khắc phục hoặc có ngoại lệ được phê duyệt, thời hạn rõ |
| Trung hạn | Chuẩn hóa giám sát nhật ký và cảnh báo | Chủ sở hữu vận hành bảo mật | Nguồn nhật ký trọng yếu được kết nối và kịch bản cảnh báo được kiểm thử |
| Trung hạn | Cải thiện đánh giá và giám sát nhà cung cấp | Chủ sở hữu nhà cung cấp và pháp chế | Hồ sơ phân loại, đánh giá, điều khoản và kế hoạch xử lý khoảng trống |
| Trung hạn | Diễn tập ứng phó và khôi phục dịch vụ | Chủ sở hữu dịch vụ | Kịch bản diễn tập, kết quả, hành động khắc phục và người phụ trách |
| Dài hạn | Tự động hóa quản lý danh tính và báo cáo kiểm soát | Công nghệ và an ninh thông tin | Quy trình tự động có kiểm soát, nhật ký và chỉ số hiệu quả |
| Dài hạn | Đánh giá hiệu lực và điều chỉnh đầu tư | Ban điều hành và chức năng đảm bảo | Báo cáo rủi ro còn lại, hiệu lực kiểm soát và đề xuất roadmap tiếp theo |

Thứ tự này tạo nền tảng trước khi mở rộng tự động hóa. Nếu danh mục tài sản và chủ sở hữu chưa rõ, việc tự động hóa quyền truy cập có thể áp dụng sai quy tắc. Nếu nhật ký chưa bao phủ hệ thống trọng yếu, tổ chức khó xác nhận hiệu quả phát hiện và ứng phó.

Sau mỗi giai đoạn, cấp quản trị xem xét bằng chứng, mức rủi ro còn lại và năng lực vận hành. Nếu rủi ro cao vẫn tồn tại, roadmap cần điều chỉnh ưu tiên hoặc bổ sung biện pháp trước khi chuyển sang các sáng kiến tối ưu dài hạn.

## 12. Các lỗi thường gặp khi lập roadmap

- **Bắt đầu từ danh sách công cụ:** mua sản phẩm trước khi xác định vấn đề và yêu cầu có thể dẫn đến chi phí cao nhưng không giảm rủi ro tương ứng.
- **Không có đường cơ sở:** không thể chứng minh năng lực đã cải thiện nếu chưa mô tả hiện trạng và nguồn bằng chứng.
- **Mục tiêu quá chung:** các cụm từ như “tăng cường bảo mật” không thể nghiệm thu nếu thiếu phạm vi và tiêu chí đạt.
- **Không có chủ sở hữu:** sáng kiến không có người chịu trách nhiệm về kết quả dễ bị trì hoãn hoặc bỏ dở.
- **Không tính đến phụ thuộc:** lập lịch cho tự động hóa trước khi chuẩn hóa dữ liệu và quy trình có thể tạo thêm công việc sửa chữa.
- **Bỏ qua chi phí vận hành:** giải pháp được triển khai nhưng không có nhân lực, ngân sách hoặc quy trình duy trì.
- **Chỉ đo tiến độ:** hoàn thành dự án không chứng minh kiểm soát có hiệu lực hoặc rủi ro đã giảm.
- **Không xem xét rủi ro trong thời gian chờ:** sáng kiến dài hạn có thể để lại khoảng phơi nhiễm đáng kể nếu không có biện pháp tạm thời.
- **Không cập nhật khi bối cảnh thay đổi:** roadmap nhanh chóng mất phù hợp khi có sự cố, thay đổi kinh doanh hoặc yêu cầu mới.

## 13. Tự kiểm tra một security roadmap

Trước khi phê duyệt hoặc cập nhật roadmap, hãy kiểm tra:

1. Mỗi sáng kiến có liên kết với mục tiêu kinh doanh, tài sản, nghĩa vụ hoặc rủi ro cụ thể không?
2. Hiện trạng và khoảng cách có bằng chứng xác nhận không?
3. Trạng thái mục tiêu có phạm vi và tiêu chí nghiệm thu đo được không?
4. Thứ tự ưu tiên có phản ánh mức rủi ro, tính bắt buộc, chi phí và phụ thuộc không?
5. Mỗi sáng kiến có người bảo trợ, chủ sở hữu, nhóm thực hiện và cấp phê duyệt rõ ràng không?
6. Ngân sách có tính cả triển khai, tích hợp, đào tạo và vận hành lâu dài không?
7. Các giai đoạn có mốc quyết định, điều kiện chuyển tiếp và phương án xử lý khi chậm tiến độ không?
8. Chỉ số có đường cơ sở, mục tiêu, nguồn dữ liệu và người phụ trách không?
9. Bằng chứng nghiệm thu có xác nhận kiểm soát hoạt động và rủi ro còn lại được quản lý không?
10. Có cơ chế cập nhật roadmap khi xảy ra sự cố hoặc thay đổi quan trọng không?

Một security roadmap tốt giúp tổ chức phân bổ nguồn lực theo mức độ rủi ro, làm rõ trách nhiệm và kiểm tra được kết quả đầu tư bảo mật. Khi mỗi sáng kiến có mục tiêu, chủ sở hữu, thời hạn, tiêu chí và bằng chứng, chiến lược bảo mật trở thành lộ trình hành động có thể quản trị và điều chỉnh theo thực tế.
