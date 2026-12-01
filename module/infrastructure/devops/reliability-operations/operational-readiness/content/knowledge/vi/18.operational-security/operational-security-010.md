# Ghi nhận ngoại lệ bảo mật với người chấp nhận rủi ro và thời hạn

Trong vận hành production, đôi khi một dịch vụ chưa thể đáp ứng đầy đủ một yêu cầu bảo mật. Ví dụ, một thiết bị cũ chưa hỗ trợ phiên bản TLS bắt buộc; một agent bảo vệ chưa tương thích với nền tảng chuyên dụng; một bản vá có nguy cơ làm gián đoạn hệ thống quan trọng; hoặc một tích hợp bên ngoài cần thêm thời gian để thay đổi. Nhóm kỹ thuật có thể cần tiếp tục vận hành trong một khoảng thời gian, nhưng việc tiếp tục đó phải dựa trên quyết định có thẩm quyền, phạm vi giới hạn, biện pháp giảm thiểu và ngày hết hạn rõ ràng.

**Ngoại lệ bảo mật (security exception)** là một quyết định được ghi nhận cho phép một tài sản, dịch vụ hoặc quy trình tạm thời không đáp ứng một yêu cầu kiểm soát đã xác định, trong các điều kiện và thời hạn cụ thể. **Chấp nhận rủi ro (risk acceptance)** là quyết định của người có thẩm quyền nhận trách nhiệm đối với rủi ro còn lại sau khi đã xem xét tác động, khả năng xảy ra, biện pháp giảm thiểu và các lựa chọn khác. Hai khái niệm liên quan nhưng không thay thế nhau: ngoại lệ mô tả điều kiện được phép sai khác; chấp nhận rủi ro xác định ai có quyền đồng ý chịu phần rủi ro đó.

Một yêu cầu ngoại lệ không tự động biến một cấu hình yếu thành an toàn. Nó cũng không xóa trách nhiệm khắc phục, không thay đổi nghĩa vụ pháp lý và không cấp quyền vượt ngoài phạm vi đã phê duyệt. Mục tiêu là làm cho rủi ro nhìn thấy được, có người chịu trách nhiệm, có biện pháp kiểm soát thay thế, có thời điểm xem xét lại và có bằng chứng đóng ngoại lệ.

Trong Operational Readiness Review (ORR), hồ sơ ngoại lệ giúp người đánh giá biết dịch vụ còn khoảng trống bảo mật nào, ai đã chấp nhận rủi ro, quyết định có còn hiệu lực không và điều gì sẽ xảy ra khi hết hạn. Dịch vụ chỉ có thể được xem xét bàn giao khi các ngoại lệ trọng yếu được công khai, có chủ sở hữu, có thời hạn và có kế hoạch xử lý phù hợp với mức rủi ro.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, ghi nhận ngoại lệ bảo mật là một phần của quản trị vận hành: kết nối phát hiện kỹ thuật với trách nhiệm quản lý, kiểm soát thay thế, kế hoạch khắc phục và quyết định readiness.

## 1. Phân biệt ngoại lệ, chấp nhận rủi ro và các quyết định liên quan

Các thuật ngữ thường bị dùng lẫn nhau. Cần thống nhất ý nghĩa trước khi thiết kế quy trình:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Security exception | Cho phép sai khác có giới hạn so với một kiểm soát bảo mật | Một máy chủ cũ chưa cài được cơ chế xác thực mới trong 30 ngày |
| Risk acceptance | Người có thẩm quyền chấp nhận rủi ro còn lại sau đánh giá | Business risk owner đồng ý tiếp tục vận hành đến ngày thay thiết bị |
| Risk mitigation | Giảm khả năng xảy ra hoặc mức độ tác động | Cô lập mạng, giới hạn nguồn truy cập, tăng giám sát |
| Risk transfer/sharing | Chuyển giao hoặc chia sẻ một phần hậu quả theo hợp đồng/cơ chế phù hợp | Điều khoản bảo hiểm hoặc trách nhiệm nhà cung cấp |
| Risk avoidance | Loại bỏ hoạt động tạo ra rủi ro | Ngừng sử dụng thành phần không thể bảo vệ |
| False-positive disposition | Xác minh phát hiện không phản ánh một lỗ hổng hoặc vi phạm thực tế | Scanner nhận nhầm phiên bản do banner tùy biến |
| Control waiver | Cho phép không áp dụng một kiểm soát trong điều kiện được định nghĩa | Miễn một bước kiểm tra trong môi trường thử nghiệm không chứa dữ liệu thật |
| Compensating control | Biện pháp thay thế làm giảm rủi ro khi kiểm soát gốc chưa thể áp dụng | Network isolation và allowlist thay cho agent chưa tương thích |

Một phát hiện false positive không nên được xử lý như một risk acceptance. Nếu kiểm soát thực sự không được đáp ứng, cần đánh giá rủi ro. Nếu phát hiện sai, cần lưu bằng chứng xác minh và đóng theo quy trình triage phù hợp.

Không dùng từ waiver để che đi việc chưa có người nhận trách nhiệm. Mỗi ngoại lệ phải chỉ ra yêu cầu gốc, phạm vi sai khác, rủi ro còn lại và người có thẩm quyền chấp nhận.

## 2. Khi nào cần mở hồ sơ ngoại lệ?

Mở hồ sơ khi một yêu cầu bảo mật được phê duyệt áp dụng cho tài sản hoặc dịch vụ nhưng hiện tại không thể đáp ứng đầy đủ, và nhóm muốn tiếp tục hoạt động trong điều kiện sai khác đó.

Các tình huống thường gặp:

- Hệ điều hành hoặc thiết bị không còn nhận bản vá nhưng vẫn cần vận hành trong thời gian thay thế.
- Agent EDR, vulnerability scanner hoặc logging agent chưa tương thích với thiết bị chuyên dụng.
- Một giao thức hoặc cipher cũ còn cần cho tích hợp với đối tác.
- Một dịch vụ chưa thể bật MFA hoặc workload identity do giới hạn kỹ thuật đã được chứng minh.
- Một cổng mạng cần mở tạm thời cho migration hoặc kết nối hỗ trợ.
- Một lỗ hổng chưa thể vá ngay vì bản vá có nguy cơ làm hỏng chức năng trọng yếu.
- Một yêu cầu lưu log hoặc retention chưa thể đáp ứng do giới hạn nền tảng.
- Một dependency bên thứ ba chưa cung cấp bằng chứng kiểm soát theo yêu cầu.
- Một quy trình backup, restore hoặc key rotation còn thiếu một kiểm soát trong giai đoạn chuyển tiếp.

Không phải mọi việc chưa hoàn tất đều cần ngoại lệ. Nếu tài sản chưa production, chưa có dữ liệu nhạy cảm và chưa được phép kết nối, có thể giữ nó ngoài phạm vi vận hành cho đến khi đáp ứng yêu cầu. Ngoại lệ chỉ nên được dùng khi có quyết định tiếp tục hoạt động với rủi ro đã được xem xét.

### Những trường hợp không thể được hợp thức hóa bằng risk acceptance

Người chấp nhận rủi ro nội bộ không thể miễn trừ nghĩa vụ pháp lý, quy định bắt buộc, điều khoản hợp đồng hoặc yêu cầu của cơ quan quản lý nếu họ không có thẩm quyền đó. Nếu yêu cầu là bắt buộc, phải có ý kiến của pháp chế, compliance hoặc cơ quan có thẩm quyền theo quy trình tổ chức.

Một hồ sơ không được dùng để:

- Cho phép hành vi bị pháp luật cấm.
- Bỏ qua nghĩa vụ thông báo sự cố hoặc bảo vệ dữ liệu.
- Hợp thức hóa việc sử dụng tài khoản hoặc secret bị lộ.
- Cho phép truy cập trái phép hoặc vượt quyền.
- Thay thế điều tra khi có dấu hiệu xâm nhập đang diễn ra.
- Duy trì một lỗ hổng nghiêm trọng mà không có biện pháp giảm thiểu khả thi.

Nếu rủi ro đang bị khai thác hoặc có dấu hiệu compromise, xử lý incident và containment trước. Quy trình ngoại lệ không thay thế ứng phó sự cố.

## 3. Nguyên tắc quản trị ngoại lệ

Một quy trình đáng tin cậy cần giữ các nguyên tắc:

1. **Có lý do cụ thể:** mô tả vì sao kiểm soát chưa thể đáp ứng và vì sao cần tiếp tục hoạt động.
2. **Có phạm vi chính xác:** chỉ rõ tài sản, môi trường, dữ liệu, phiên bản và luồng kết nối bị ảnh hưởng.
3. **Có người chịu trách nhiệm:** requester, control owner, service owner và risk acceptor được xác định riêng.
4. **Có đánh giá rủi ro:** phân tích tác động, khả năng xảy ra, mối đe dọa và rủi ro còn lại.
5. **Có kiểm soát bù trừ:** nêu biện pháp, owner, cách xác minh và giới hạn.
6. **Có thời hạn:** ngày bắt đầu, ngày hết hạn và thời điểm review được ghi rõ.
7. **Có kế hoạch khắc phục:** xác định bước, owner, milestone và điều kiện đóng.
8. **Có bằng chứng:** lưu dữ liệu hỗ trợ quyết định và lịch sử phê duyệt.
9. **Có rà soát khi thay đổi:** đánh giá lại khi phạm vi, threat, dependency hoặc mức độ rủi ro thay đổi.
10. **Có cơ chế hết hạn:** ngoại lệ hết hiệu lực phải dẫn đến hành động đã định trước, không tự kéo dài.

Ngoại lệ nên là tạm thời và hiếm. Nếu một sai khác kéo dài lâu hoặc áp dụng cho nhiều dịch vụ, cần xem xét thay đổi chuẩn kiểm soát, đầu tư nền tảng hoặc xử lý rủi ro ở cấp chương trình thay vì lặp lại hàng loạt ngoại lệ giống nhau.

## 4. Xác định yêu cầu kiểm soát bị ngoại lệ

Không ghi yêu cầu chung chung như "security chưa đạt" hoặc "cần thêm thời gian". Hồ sơ phải chỉ ra kiểm soát nào đang không được đáp ứng.

Thông tin cần ghi:

- Control ID hoặc policy ID.
- Tên và phiên bản tiêu chuẩn/chính sách.
- Yêu cầu cụ thể phải đáp ứng.
- Phạm vi áp dụng: production, staging, network zone, data class hoặc asset tier.
- Kết quả kiểm tra hiện tại.
- Bằng chứng cho thấy sai khác.
- Lý do kiểm soát chưa thể thực hiện.
- Ngày phát hiện và nguồn phát hiện.
- Người hoặc nhóm sở hữu kiểm soát.

Ví dụ:

| Mô tả chưa đủ | Mô tả có thể đánh giá |
|---|---|
| Máy chủ chưa an toàn | Asset legacy-billing-01 chưa cài được EDR agent phiên bản được hỗ trợ vì kernel vendor chưa tương thích |
| Cần mở port | Cổng TCP 9443 cần được mở từ gateway hỗ trợ của nhà cung cấp đến một endpoint migration trong cửa sổ đã xác định |
| Chưa bật MFA | Tài khoản kỹ thuật của thiết bị điều khiển chưa hỗ trợ MFA; truy cập chỉ qua bastion, chứng thư thiết bị và phê duyệt hai người |
| Chưa vá được | CVE cụ thể ảnh hưởng phiên bản package đang dùng; bản vá đã thử nghiệm gây lỗi chức năng, có ticket thay thế và biện pháp cô lập |

Control owner cần xác nhận cách diễn giải yêu cầu và phạm vi sai khác. Nếu nhóm requester hiểu sai policy, cần sửa cách triển khai thay vì mở ngoại lệ không cần thiết.

## 5. Mô tả tài sản và phạm vi ngoại lệ

Phạm vi mơ hồ là nguyên nhân phổ biến khiến một ngoại lệ được dùng rộng hơn quyết định ban đầu.

Ghi rõ:

- Asset ID, service ID hoặc workload identity.
- Môi trường và region.
- Account, subscription, cluster, namespace hoặc network zone.
- Phiên bản phần mềm, firmware hoặc image digest.
- Data classification và loại dữ liệu có thể đi qua.
- Người dùng, service account hoặc nhóm có quyền truy cập.
- Source/destination và protocol/port nếu liên quan đến mạng.
- Dependency và nhà cung cấp liên quan.
- Số lượng instance hoặc tenant bị ảnh hưởng.
- Những tài sản tương tự nhưng không nằm trong phạm vi.

Không viết "toàn bộ hệ thống legacy" nếu chỉ một nhóm thiết bị cụ thể cần ngoại lệ. Không cho phép một ngoại lệ trên staging tự động áp dụng cho production. Nếu phạm vi tăng, phải mở rộng hồ sơ và đánh giá lại trước khi áp dụng.

### Scope theo thời gian và sự kiện

Ngoài ngày hết hạn, có thể cần điều kiện kết thúc sớm:

- Hoàn tất migration.
- Nhà cung cấp phát hành phiên bản tương thích.
- Tài sản được thay thế hoặc ngừng hoạt động.
- Kết nối hỗ trợ kết thúc.
- Một threat mới làm rủi ro vượt ngưỡng.
- Biện pháp bù trừ không còn hoạt động.

Điều kiện kết thúc sớm cần được giám sát hoặc gắn với change event để ngoại lệ không tồn tại sau khi lý do ban đầu đã thay đổi.

## 6. Phân biệt requester, control owner và risk acceptor

Không nên gộp tất cả trách nhiệm vào người tạo yêu cầu.

| Vai trò | Trách nhiệm |
|---|---|
| Requester | Nêu nhu cầu, lý do, phạm vi và thời gian cần ngoại lệ |
| Service/asset owner | Chịu trách nhiệm vận hành tài sản, triển khai kiểm soát bù trừ và kế hoạch khắc phục |
| Control owner | Giải thích yêu cầu kiểm soát, xác nhận sai khác và tiêu chí đáp ứng |
| Security reviewer | Phân tích threat, mức phơi nhiễm, rủi ro và biện pháp giảm thiểu |
| Risk acceptor | Người có thẩm quyền chấp nhận rủi ro còn lại trong giới hạn được giao |
| Compliance/legal | Đánh giá nghĩa vụ pháp lý, quy định và hợp đồng khi cần |
| Approver/committee | Phê duyệt theo ngưỡng rủi ro hoặc loại tài sản |
| Operator | Thực hiện biện pháp, theo dõi và lưu bằng chứng |
| Auditor/reviewer | Kiểm tra tính đầy đủ, thời hạn, phê duyệt và việc đóng ngoại lệ |

Requester có thể là người quản lý dịch vụ nhưng không mặc nhiên có quyền chấp nhận rủi ro. Security reviewer tư vấn và đánh giá; họ cũng không tự động trở thành người chịu rủi ro nghiệp vụ.

### Risk acceptor phải có thẩm quyền

Risk acceptor cần:

- Hiểu tác động kinh doanh và kỹ thuật của rủi ro.
- Có quyền quyết định trong phạm vi tài sản hoặc hoạt động liên quan.
- Có hạn mức chấp nhận rủi ro phù hợp với mức độ ảnh hưởng.
- Có khả năng yêu cầu ngân sách, remediation hoặc dừng dịch vụ.
- Không có xung đột lợi ích không được kiểm soát.

Nếu rủi ro vượt thẩm quyền cá nhân, hồ sơ phải được chuyển lên cấp quản lý hoặc hội đồng phù hợp. Một email "đồng ý" từ người không có quyền không tạo thành phê duyệt hợp lệ.

## 7. Xác định người chấp nhận rủi ro theo mức độ

Tổ chức cần có ma trận thẩm quyền riêng. Ví dụ minh họa:

| Mức rủi ro còn lại | Cấp phê duyệt có thể áp dụng | Điều kiện |
|---|---|---|
| Thấp | Service owner hoặc manager được ủy quyền | Phạm vi nhỏ, thời hạn ngắn, không ảnh hưởng nghĩa vụ bắt buộc |
| Trung bình | Head of engineering/service owner cấp cao cùng security reviewer | Có kiểm soát bù trừ và kế hoạch khắc phục |
| Cao | Business risk owner cấp giám đốc hoặc risk committee | Có phân tích tác động, lựa chọn thay thế và theo dõi chặt |
| Rất cao/không thể chấp nhận | Không phê duyệt theo quy trình thông thường; chuyển cấp điều hành hoặc dừng hoạt động | Chỉ xem xét nếu chính sách cho phép và có thẩm quyền đặc biệt |

Các cấp và ngưỡng phải lấy từ risk appetite và delegation of authority của tổ chức. Bảng trên chỉ là ví dụ để thiết kế quy trình, không phải quy định áp dụng chung.

### Phê duyệt nhiều bên

Một số ngoại lệ cần nhiều xác nhận:

- Service owner xác nhận khả năng vận hành.
- Security xác nhận đánh giá threat và kiểm soát bù trừ.
- Data owner xác nhận loại dữ liệu và tác động.
- Compliance/legal xác nhận không vi phạm nghĩa vụ bắt buộc.
- Business risk acceptor chấp nhận rủi ro còn lại.

Các xác nhận này có mục đích khác nhau. Không thay thế risk acceptor bằng việc thu thập nhiều chữ ký kỹ thuật.

## 8. Đánh giá rủi ro trước khi xin chấp nhận

Không nên chỉ ghi một điểm số mà không giải thích. Đánh giá cần cho thấy kịch bản rủi ro, tác động và điều kiện làm rủi ro tăng hoặc giảm.

### Mô tả risk scenario

Một kịch bản tốt trả lời:

1. Tài sản hoặc quy trình nào có thể bị ảnh hưởng?
2. Mối đe dọa hoặc tác nhân nào có thể khai thác sai khác?
3. Lỗ hổng hoặc điều kiện nào tạo cơ hội?
4. Sự kiện nào có thể xảy ra?
5. Tác động đến tính bí mật, toàn vẹn, sẵn sàng, an toàn hoặc nghĩa vụ nghiệp vụ là gì?
6. Những kiểm soát hiện có nào làm giảm khả năng hoặc tác động?
7. Rủi ro còn lại sau các biện pháp đó là gì?

Ví dụ: một máy chủ cũ chưa cài được EDR có thể bị xâm nhập qua dịch vụ dễ bị khai thác; nếu bị kiểm soát, kẻ tấn công có thể truy cập dữ liệu hóa đơn và dùng máy chủ làm điểm pivot vào mạng nội bộ. Network segmentation, allowlist, application control và log tập trung có thể giảm khả năng lan rộng nhưng không loại bỏ hoàn toàn rủi ro.

### Inherent risk và residual risk

- **Inherent risk:** rủi ro trước khi tính đến các biện pháp kiểm soát hiện có hoặc bổ sung.
- **Residual risk:** rủi ro còn lại sau khi tính đến kiểm soát đang hoạt động và biện pháp bù trừ đã được xác minh.

Risk acceptor phải chấp nhận residual risk. Không dùng điểm inherent risk để làm người phê duyệt hiểu nhầm rằng biện pháp bù trừ đã loại bỏ rủi ro.

### Các yếu tố cần đánh giá

- Khả năng khai thác và mức độ dễ tiếp cận.
- Mức độ phơi bày ra Internet hoặc mạng nội bộ.
- Quyền và đặc quyền của tài khoản liên quan.
- Loại dữ liệu và số lượng người dùng bị ảnh hưởng.
- Tác động tài chính, nghiệp vụ, an toàn và uy tín.
- Khả năng phát hiện, containment và phục hồi.
- Dependency và blast radius nếu tài sản bị compromise.
- Threat intelligence hoặc hoạt động khai thác đã biết.
- Thời gian tồn tại của ngoại lệ.
- Độ tin cậy của kiểm soát bù trừ.

## 9. Đánh giá likelihood và impact

Tổ chức có thể dùng ma trận định tính, định lượng hoặc kết hợp. Điều quan trọng là định nghĩa rõ tiêu chí và dùng nhất quán.

Ví dụ ma trận 5x5:

| Likelihood \ Impact | 1 - Không đáng kể | 2 - Nhỏ | 3 - Trung bình | 4 - Lớn | 5 - Nghiêm trọng |
|---|---:|---:|---:|---:|---:|
| 5 - Gần như chắc chắn | 5 | 10 | 15 | 20 | 25 |
| 4 - Có khả năng cao | 4 | 8 | 12 | 16 | 20 |
| 3 - Có thể xảy ra | 3 | 6 | 9 | 12 | 15 |
| 2 - Ít khả năng | 2 | 4 | 6 | 8 | 10 |
| 1 - Hiếm | 1 | 2 | 3 | 4 | 5 |

Điểm bằng likelihood nhân impact chỉ là cách sắp xếp ưu tiên, không phải xác suất chính xác. Một tổ chức có thể định nghĩa các dải Low/Medium/High/Critical và yêu cầu phê duyệt khác nhau. Không so sánh điểm giữa hai phương pháp khác nhau nếu chưa chuẩn hóa.

### Ghi rõ cơ sở đánh giá

Hồ sơ nên có:

- Mức likelihood và lý do.
- Mức impact và lý do.
- Inherent risk.
- Kiểm soát hiện hữu và bằng chứng hiệu lực.
- Biện pháp bù trừ đề xuất.
- Residual risk.
- Mức rủi ro được phép theo risk appetite.
- Sự không chắc chắn hoặc giả định còn lại.

Nếu thiếu dữ liệu để đánh giá, ghi rõ uncertainty và dùng giả định thận trọng. Không tự hạ mức rủi ro chỉ vì chưa có bằng chứng về sự cố.

## 10. Đánh giá các lựa chọn trước khi chấp nhận

Risk acceptance không nên là lựa chọn mặc định đầu tiên. Requester cần xem xét các phương án:

- Khắc phục ngay.
- Nâng cấp hoặc thay thế tài sản.
- Tắt tính năng hoặc dịch vụ bị ảnh hưởng.
- Cô lập tài sản khỏi mạng hoặc dữ liệu nhạy cảm.
- Chuyển workload sang nền tảng được hỗ trợ.
- Thay đổi quy trình nghiệp vụ.
- Dùng nhà cung cấp hoặc giải pháp khác.
- Giảm phạm vi và thời gian cần ngoại lệ.
- Chấp nhận rủi ro còn lại trong thời hạn ngắn với kiểm soát bù trừ.

Ghi lý do vì sao các phương án khác không khả thi, chi phí hoặc thời gian tương ứng và tác động nếu không cấp ngoại lệ. Điều này giúp risk acceptor hiểu quyết định là một lựa chọn có cân nhắc.

## 11. Thiết kế compensating controls

Compensating controls là biện pháp thay thế nhằm giảm rủi ro khi kiểm soát gốc chưa thể đáp ứng. Biện pháp phải trực tiếp giảm khả năng xảy ra hoặc mức độ tác động của risk scenario.

Ví dụ:

| Kiểm soát gốc chưa đáp ứng | Biện pháp bù trừ có thể xem xét |
|---|---|
| EDR agent chưa tương thích | Network isolation, allowlist kết nối, application control, log tập trung và giám sát tăng cường |
| Chưa hỗ trợ MFA trên thiết bị | Bastion, chứng thư thiết bị, giới hạn nguồn truy cập, phê duyệt hai người và session recording |
| Chưa vá được lỗ hổng | Tắt chức năng dễ bị ảnh hưởng, chặn đường truy cập, WAF/IPS rule phù hợp, giám sát IOC và kế hoạch vá |
| Chưa đáp ứng log forwarding | Local append-only log, giới hạn quyền xóa, đồng bộ theo batch và kiểm tra độ trễ |
| Dependency chưa có chứng nhận kiểm soát | Giới hạn dữ liệu chia sẻ, token scope nhỏ, egress allowlist, audit API và điều khoản hợp đồng |
| Chưa thể bật mã hóa mới | Giới hạn đường truyền, dùng kênh bảo vệ thay thế đã phê duyệt, không truyền dữ liệu nhạy cảm nếu không cần |

Không phải biện pháp nào cũng tương đương kiểm soát gốc. Ví dụ, network isolation không thay thế đầy đủ EDR; nó chỉ giảm khả năng kết nối và lan rộng. Hồ sơ phải ghi rõ phần rủi ro vẫn còn.

### Tiêu chí của một kiểm soát bù trừ tốt

- Liên quan trực tiếp đến risk scenario.
- Có owner và trạng thái triển khai.
- Có phạm vi áp dụng chính xác.
- Có thể kiểm tra hiệu lực bằng bằng chứng.
- Có cảnh báo khi mất hiệu lực.
- Không phụ thuộc cùng một failure mode với kiểm soát bị thiếu.
- Không tạo rủi ro lớn hơn ở hệ thống khác.
- Có ngày review và kế hoạch duy trì.

### Kiểm soát bù trừ không được chỉ là lời hứa

"Sẽ theo dõi kỹ hơn" chưa phải kiểm soát đủ cụ thể. Cần nêu ai theo dõi, bằng công cụ nào, tín hiệu nào kích hoạt hành động, thời gian phản ứng và nơi lưu bằng chứng.

Ví dụ rõ hơn: "SOC nhận log xác thực và network flow từ asset mỗi phút; cảnh báo được tạo nếu xuất hiện kết nối ngoài allowlist; on-call security xác nhận trong 15 phút; dashboard và ticket được lưu trong hệ thống incident".

## 12. Thiết lập thời hạn ngoại lệ

Mọi ngoại lệ phải có ngày hết hạn. Thời hạn phải phản ánh khoảng thời gian thực sự cần để khắc phục hoặc thay thế, không phải khoảng thời gian thuận tiện cho người xin.

Hồ sơ nên có:

- Requested start date.
- Approved effective date.
- Expiry date/time và timezone.
- Review date sớm hơn expiry.
- Remediation milestone.
- Điều kiện kết thúc sớm.
- Người chịu trách nhiệm theo dõi.

### Vì sao không dùng ngoại lệ vô thời hạn?

- Threat landscape thay đổi.
- Dependency hoặc dữ liệu có thể tăng mức nhạy cảm.
- Người chấp nhận rủi ro có thể đổi vai trò.
- Kiểm soát bù trừ có thể bị tắt hoặc mất hiệu lực.
- Công nghệ thay thế có thể đã sẵn sàng.
- Một ngoại lệ cũ có thể trở thành rủi ro không còn được chấp nhận.

Không dùng giá trị như 2099-12-31, until further notice hoặc permanent để né việc review. Nếu tổ chức có cơ chế chấp nhận sai khác dài hạn, cần quản trị như một quyết định policy/architecture riêng, có đánh giá định kỳ và thẩm quyền cấp cao.

### Chọn thời hạn theo mức rủi ro

Thời hạn tối đa cần dựa trên policy nội bộ và risk appetite. Ví dụ, một ngoại lệ mức cao có thể chỉ được cấp trong vài tuần, trong khi sai khác mức thấp có thể có cửa sổ dài hơn. Không lấy ví dụ thời hạn này làm chuẩn chung nếu tổ chức chưa ban hành.

Thời hạn không được dài hơn mức cần thiết để hoàn thành remediation milestone. Nếu milestone không khả thi, phải đánh giá lại lựa chọn và rủi ro thay vì tự động gia hạn.

## 13. Quy trình tạo và phê duyệt ngoại lệ

Một workflow có thể gồm:

1. **Phát hiện:** scanner, audit, penetration test, change review, service owner hoặc vendor assessment phát hiện sai khác.
2. **Triage:** xác minh yêu cầu kiểm soát, phạm vi và tính đúng của phát hiện.
3. **Tạo hồ sơ:** requester ghi control ID, asset, lý do, thời hạn và kế hoạch.
4. **Đánh giá kỹ thuật:** control owner và security reviewer phân tích threat, likelihood, impact và biện pháp bù trừ.
5. **Đánh giá nghĩa vụ:** compliance/legal/data owner tham gia nếu liên quan.
6. **Xác định thẩm quyền:** tìm risk acceptor phù hợp với residual risk và delegation of authority.
7. **Phê duyệt hoặc từ chối:** quyết định được ghi cùng điều kiện và thời hạn.
8. **Triển khai kiểm soát bù trừ:** owner cung cấp bằng chứng trước khi ngoại lệ có hiệu lực nếu điều kiện yêu cầu.
9. **Theo dõi:** dashboard và workflow nhắc review, milestone và expiry.
10. **Khắc phục hoặc gia hạn:** đánh giá lại trước khi hết hạn.
11. **Đóng:** xác minh kiểm soát gốc đã đáp ứng hoặc tài sản đã được loại bỏ khỏi phạm vi.

Không đánh dấu ngoại lệ là approved chỉ vì ticket đã được tạo hoặc security reviewer đã comment. Trạng thái phải phản ánh quyết định của đúng người có thẩm quyền.

## 14. Trạng thái vòng đời của ngoại lệ

Một state machine rõ giúp tránh ngoại lệ ở trạng thái mơ hồ:

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Submitted: requester submits
    Submitted --> Triage: validate scope and control
    Triage --> Rejected: invalid or prohibited
    Triage --> Assessment: valid request
    Assessment --> MoreEvidence: information missing
    MoreEvidence --> Assessment: evidence supplied
    Assessment --> PendingApproval: residual risk assessed
    PendingApproval --> Approved: authorized acceptor approves
    PendingApproval --> Rejected: approval denied
    Approved --> Active: conditions and controls verified
    Active --> ReviewDue: review date reached
    ReviewDue --> Active: reviewed, still valid
    ReviewDue --> Remediation: control restored or fix underway
    ReviewDue --> Expired: expiry reached
    Active --> Expired: expiry reached
    Active --> Revoked: risk or scope changed
    Active --> Suspended: compensating control failed
    Suspended --> Active: control restored and revalidated
    Suspended --> Remediation: fix or containment required
    Active --> Closed: control restored and verified
    Expired --> Remediation: remediation required
    Revoked --> Remediation: containment and fix
    Remediation --> Closed: evidence accepted
    Rejected --> [*]
    Closed --> [*]
~~~

Các trạng thái có thể được đặt tên khác trong công cụ quản lý, nhưng ý nghĩa cần rõ:

- Draft: đang soạn, chưa được đánh giá.
- Submitted: requester đã gửi.
- Triage: xác minh tính hợp lệ và phạm vi.
- Assessment: phân tích rủi ro và kiểm soát bù trừ.
- Pending approval: chờ đúng risk acceptor.
- Approved: đã có quyết định, có thể còn điều kiện chưa hoàn tất.
- Active: ngoại lệ có hiệu lực và điều kiện bắt buộc đã được xác minh.
- Review due: đến hạn rà soát.
- Expired: đã hết thời hạn.
- Revoked: bị thu hồi trước ngày hết hạn.
- Remediation: đang khắc phục.
- Closed: đã xác minh hoàn tất.
- Rejected: không được phép áp dụng.

Phân biệt Approved với Active rất quan trọng. Nếu quyết định yêu cầu triển khai network isolation trước, ngoại lệ chỉ nên có hiệu lực sau khi biện pháp đó được xác minh.

## 15. Hồ sơ ngoại lệ cần chứa những trường nào?

Một record đủ dùng cho vận hành và kiểm toán có thể gồm:

| Nhóm | Trường |
|---|---|
| Identity | Exception ID, title, status, created_at, updated_at |
| Control | Control ID, policy/version, requirement, control owner |
| Scope | Service ID, asset IDs, environment, region, data class, versions |
| Finding | Finding ID, source, observed state, evidence reference |
| Justification | Business need, technical constraint, alternatives considered |
| Risk | Threat scenario, likelihood, impact, inherent risk, residual risk |
| Mitigation | Compensating controls, owner, implementation evidence, monitoring |
| Approval | Requester, reviewers, risk acceptor, authority level, decision |
| Time | Effective date, expiry date, review date, timezone |
| Remediation | Action, owner, ticket, milestones, target completion |
| Conditions | Usage restrictions, trigger for revocation, early termination |
| Audit | Approval timestamp, comments, revisions, renewal history |
| Closure | Closure reason, validation evidence, closed_by, closed_at |

Mỗi trường cần có nguồn dữ liệu và người cập nhật. Không chỉ lưu tên người; nên lưu định danh tổ chức ổn định và vai trò tại thời điểm phê duyệt để có thể truy vết sau khi nhân sự thay đổi.

## 16. Ví dụ record ngoại lệ

Ví dụ YAML dưới đây minh họa cấu trúc dữ liệu. Tên, ID, thời hạn và điểm rủi ro là giả định; phải thay bằng dữ liệu đã được xác minh trong tổ chức.

~~~yaml
exception:
  id: SEC-EXC-2026-0042
  title: Temporary EDR coverage gap on legacy billing appliance
  status: active

control:
  id: ENDPOINT-EDR-01
  requirement: Managed production endpoints must report to approved EDR
  policy_version: "3.2"

scope:
  service_id: billing-platform
  assets:
    - legacy-billing-01
  environment: production
  data_classification: confidential
  excluded_assets:
    - billing-api
    - billing-worker

justification:
  reason: Vendor-supported kernel does not support the current EDR agent
  alternatives_considered:
    - replace appliance immediately
    - move workload to supported virtual infrastructure
  business_need: Keep settlement processing available during migration

risk:
  scenario: >
    Compromise of the appliance could expose billing data and provide
    a pivot into adjacent production services.
  inherent_level: high
  residual_level: medium
  assessment_reference: RISK-2026-018

compensating_controls:
  - id: CC-01
    description: Restrict ingress and egress to approved endpoints
    owner: network-operations
    evidence: EVIDENCE-CC-01
  - id: CC-02
    description: Forward authentication and system logs to central monitoring
    owner: security-operations
    evidence: EVIDENCE-CC-02

approval:
  requester: service-owner-id
  security_reviewer: security-reviewer-id
  risk_acceptor: business-risk-owner-id
  authority: director-level
  decision: accepted
  approved_at: "2026-12-01T09:00:00Z"

dates:
  effective_at: "2026-12-01T09:00:00Z"
  review_at: "2026-12-15T09:00:00Z"
  expires_at: "2027-01-15T09:00:00Z"

remediation:
  ticket: MIG-2026-031
  owner: billing-platform
  target_date: "2027-01-10"

conditions:
  - No direct internet ingress
  - No new confidential data flow without reassessment
  - Revoke if central log forwarding stops
~~~

Ví dụ không chứa credential hoặc dữ liệu cá nhân. Trong hệ thống thực tế, approval và evidence nên liên kết đến bản ghi được bảo vệ, có quyền truy cập và audit.

## 17. Ghi nhận bằng chứng và giữ tính toàn vẹn hồ sơ

Hồ sơ ngoại lệ cần chứng minh điều gì đã được quan sát, ai đánh giá, ai phê duyệt và điều kiện nào đang được thực hiện.

Các bằng chứng có thể gồm:

- Kết quả scanner hoặc compliance assessment.
- Asset inventory và phiên bản phần mềm.
- Log chứng minh cấu hình hiện tại.
- Kết quả kiểm thử tương thích.
- Threat model hoặc risk assessment.
- Sơ đồ network và data flow.
- Cấu hình compensating control.
- Dashboard hoặc alert chứng minh giám sát.
- Ticket remediation và milestone.
- Approval record có timestamp và identity.
- Kết quả review định kỳ.
- Bằng chứng đóng ngoại lệ.

Mỗi evidence reference nên có nguồn, ngày tạo, môi trường và người chịu trách nhiệm. Nếu bằng chứng được lưu ở hệ thống khác, liên kết cần yêu cầu xác thực và vẫn truy cập được trong thời gian retention.

Không đính kèm secret, private key, access token hoặc dữ liệu khách hàng vào hồ sơ ngoại lệ. Nếu cần bằng chứng nhạy cảm, lưu trong kho bảo mật phù hợp và chỉ ghi reference cùng phân loại truy cập.

### Bảo vệ lịch sử quyết định

- Giữ lại quyết định cũ khi gia hạn hoặc sửa phạm vi.
- Ghi ai thay đổi và lý do.
- Không ghi đè approval record đã hoàn tất.
- Đồng bộ timestamp theo chuẩn thời gian rõ ràng.
- Dùng version hoặc revision cho mỗi lần đánh giá.
- Giới hạn quyền xóa hồ sơ.
- Có retention theo policy và yêu cầu kiểm toán.

## 18. Kế hoạch khắc phục phải cụ thể

Ngoại lệ không có remediation plan dễ trở thành chấp nhận rủi ro vô thời hạn.

Kế hoạch nên có:

- Hành động kỹ thuật hoặc thay đổi quy trình.
- Owner có quyền thực hiện.
- Ticket hoặc project reference.
- Milestone và ngày mục tiêu.
- Dependency và ngân sách nếu có.
- Điều kiện thành công đo được.
- Phương án nếu milestone trễ.
- Người xác nhận hoàn tất.

Ví dụ:

| Milestone | Owner | Bằng chứng hoàn tất |
|---|---|---|
| Xác nhận appliance thay thế đáp ứng workload | Service owner | Compatibility test report |
| Hoàn tất procurement | Procurement/asset owner | Purchase/order record |
| Cài đặt và migrate dữ liệu | Platform team | Change record và migration validation |
| Bật EDR trên nền tảng mới | Security operations | EDR healthy status và event test |
| Gỡ appliance cũ khỏi production | Service owner | CMDB/asset status và network removal evidence |
| Đóng ngoại lệ | Risk owner/control owner | Closure approval và control test |

Một ticket "investigate" không phải remediation plan. Cần biết ai sẽ làm gì và điều kiện nào chứng minh đã hoàn tất.

## 19. Review định kỳ trong thời gian ngoại lệ còn hiệu lực

Risk acceptor không nên phê duyệt một lần rồi không bao giờ xem lại. Threat, scope, business context và hiệu lực của biện pháp bù trừ có thể thay đổi.

Trong mỗi lần review, kiểm tra:

- Tài sản còn tồn tại và vẫn thuộc phạm vi không?
- Lý do ngoại lệ còn đúng không?
- Threat hoặc exploit mới có làm tăng likelihood không?
- Data classification hoặc luồng dữ liệu có thay đổi không?
- Compensating controls có còn hoạt động không?
- Có alert, incident hoặc near miss liên quan không?
- Remediation milestone có đúng tiến độ không?
- Có giải pháp thay thế mới không?
- Residual risk có còn trong risk appetite không?
- Có cần thu hẹp phạm vi hoặc rút ngắn expiry không?

Kết quả review phải là một quyết định rõ: tiếp tục đến expiry hiện tại, thu hẹp, chuyển sang remediation khẩn cấp, thu hồi hoặc đề xuất gia hạn theo quy trình.

Không dùng một comment "reviewed" mà không có kết luận và người thực hiện.

## 20. Gia hạn ngoại lệ

Gia hạn là một quyết định mới dựa trên đánh giá cập nhật. Không nên tự động kéo dài thời hạn vì ticket remediation chưa hoàn tất.

Yêu cầu gia hạn cần:

1. Được gửi trước review/expiry theo thời gian báo trước.
2. Giải thích vì sao milestone chưa đạt.
3. Cập nhật threat, impact, likelihood và residual risk.
4. Xác minh compensating controls vẫn hoạt động.
5. Xem xét giải pháp thay thế và kế hoạch remediation mới.
6. Đề xuất thời hạn ngắn nhất có thể.
7. Được risk acceptor có thẩm quyền phê duyệt lại.
8. Ghi decision, timestamp và revision mới.

Nếu risk acceptor cũ đã rời vai trò hoặc không còn thẩm quyền, phải chuyển đến người đang có thẩm quyền. Approval cũ không tự chuyển sang người mới.

Gia hạn nhiều lần là tín hiệu cần escalation. Tổ chức nên theo dõi ngoại lệ lặp lại để quyết định đầu tư nền tảng, thay đổi kiến trúc hoặc ngừng hỗ trợ tài sản.

## 21. Hết hạn, thu hồi và hành động mặc định

Ngày hết hạn cần kích hoạt hành động đã định trước. Ngoại lệ hết hạn không nên tiếp tục được xem là hợp lệ chỉ vì ticket chưa được đóng.

Trước expiry:

- Gửi nhắc nhở cho requester, service owner và risk acceptor.
- Kiểm tra milestone và trạng thái remediation.
- Chuẩn bị thay đổi để đáp ứng kiểm soát hoặc dừng hoạt động.
- Đánh giá tác động nếu biện pháp bù trừ bị gỡ.
- Xác nhận ai có quyền gia hạn.

Khi đến expiry:

- Chuyển trạng thái sang Expired.
- Ngừng coi ngoại lệ là phê duyệt còn hiệu lực.
- Kích hoạt hành động đã thống nhất: áp dụng kiểm soát gốc, thu hẹp/khoanh vùng, disable chức năng hoặc dừng dịch vụ.
- Tạo alert/ticket escalation nếu chưa khắc phục.
- Lưu thời điểm và kết quả xử lý.

Hành động mặc định phải được thiết kế trước. Tự động chặn một kết nối có thể làm gián đoạn dịch vụ; tự động cho phép tiếp tục có thể kéo dài rủi ro. Owner cần chọn hành động dựa trên risk scenario, khả năng kiểm soát và business continuity.

Nếu tổ chức cho phép grace period ngắn, khoảng này phải được định nghĩa trong policy, có giới hạn, có người chịu trách nhiệm và không được xem như gia hạn ngầm.

### Thu hồi trước hạn

Có thể revoke ngoại lệ khi:

- Xuất hiện exploit đang hoạt động hoặc threat mới nghiêm trọng.
- Phát hiện phạm vi thực tế lớn hơn phạm vi phê duyệt.
- Compensating control mất hiệu lực.
- Có incident liên quan.
- Điều kiện phê duyệt bị vi phạm.
- Risk acceptor hoặc cơ quan có thẩm quyền yêu cầu.

Thu hồi cần kích hoạt containment, remediation hoặc shutdown theo runbook. Ghi lý do và thời điểm để kiểm toán.

## 22. Đóng ngoại lệ bằng bằng chứng

Ngoại lệ chỉ được đóng khi điều kiện sai khác đã được loại bỏ hoặc tài sản đã ra khỏi phạm vi theo cách có thể xác minh.

Các trường hợp đóng:

- Kiểm soát gốc đã được triển khai và test đạt.
- Tài sản đã được thay thế bằng nền tảng đáp ứng yêu cầu.
- Dịch vụ đã ngừng hoạt động và quyền truy cập/luồng dữ liệu đã bị loại bỏ.
- Phạm vi được thiết kế lại để không còn yêu cầu kiểm soát đó, sau khi control owner xác nhận.
- Finding được chứng minh là false positive theo quy trình riêng.

Bằng chứng đóng có thể gồm:

- Scanner/compliance result mới.
- Cấu hình và trạng thái agent.
- Test kết nối hoặc xác thực.
- Change record đã hoàn tất.
- Asset inventory cập nhật.
- Network rule và identity đã bị thu hồi.
- Data flow được xác minh không còn.
- Control owner xác nhận.

Không đóng ngoại lệ chỉ vì ticket remediation chuyển sang Done. Phải xác minh trạng thái thực tế của tài sản và kiểm soát.

## 23. Quản lý ngoại lệ khẩn cấp

Có thể phát sinh tình huống cần quyết định nhanh để duy trì an toàn hoặc phục hồi dịch vụ. Quy trình khẩn cấp vẫn phải ghi nhận tối thiểu:

- Lý do khẩn cấp và sự kiện kích hoạt.
- Tài sản và phạm vi tối thiểu.
- Rủi ro trực tiếp và biện pháp containment.
- Người có thẩm quyền phê duyệt theo emergency delegation.
- Thời điểm bắt đầu và thời hạn rất ngắn.
- Người chịu trách nhiệm theo dõi.
- Yêu cầu review hậu kiểm và thời điểm hoàn tất.

Nếu policy cho phép phê duyệt miệng trong tình huống khẩn cấp, cần ghi lại bằng văn bản trong thời gian quy định và lưu identity, timestamp, điều kiện. Không biến quy trình khẩn cấp thành đường tắt thường xuyên.

Ngoại lệ khẩn cấp không thể hợp thức hóa hành vi bị cấm hoặc bỏ qua nghĩa vụ bắt buộc. Nếu đang xử lý incident, điều phối theo incident command và ghi liên kết đến incident record.

## 24. Tự động hóa vòng đời ngoại lệ

Workflow hoặc GRC platform có thể hỗ trợ:

- Sinh exception ID duy nhất.
- Kiểm tra trường bắt buộc.
- Resolve asset/service owner từ inventory.
- Tìm risk acceptor theo authority matrix.
- Kiểm tra expiry và review date.
- Gửi yêu cầu phê duyệt.
- Ghi approval và revision.
- Nhắc trước review/expiry.
- Phát alert khi ngoại lệ hết hạn hoặc kiểm soát bù trừ mất hiệu lực.
- Đồng bộ remediation ticket.
- Sinh báo cáo ngoại lệ theo service, owner, control và risk level.

### Tự động hóa không được tự phê duyệt

Hệ thống có thể kiểm tra điều kiện, tính thời hạn hoặc đề xuất reviewer. Quyết định chấp nhận rủi ro phải được thực hiện bởi người có thẩm quyền hoặc cơ chế được policy chính thức ủy quyền.

Không dùng rule như "mọi ngoại lệ dưới 30 ngày tự động approved" nếu chưa có risk policy và delegation rõ ràng. Thời hạn ngắn không tự làm rủi ro trở nên chấp nhận được.

### Tích hợp với change và incident management

- Change record liên kết đến exception ID nếu triển khai biện pháp tạm.
- Incident liên kết đến ngoại lệ nếu sai khác góp phần gây sự cố.
- Vulnerability management cập nhật finding và remediation.
- Asset inventory phản ánh trạng thái tài sản.
- Service catalog hiển thị ngoại lệ đang active.
- ORR tham chiếu hồ sơ ngoại lệ khi đánh giá readiness.

## 25. Bảo mật dữ liệu trong hồ sơ ngoại lệ

Hồ sơ có thể chứa chi tiết về điểm yếu, kiến trúc, network path và tài sản nhạy cảm. Quyền truy cập cần theo nguyên tắc cần biết.

Kiểm soát:

- Phân loại hồ sơ theo độ nhạy cảm.
- Giới hạn người tạo, xem, phê duyệt và export.
- Không gửi chi tiết lỗ hổng qua kênh chat công khai.
- Không lưu secret, token hoặc private key trong mô tả.
- Dùng reference bảo mật cho evidence nhạy cảm.
- Audit truy cập và thay đổi.
- Giữ retention theo policy.
- Ẩn thông tin nhạy cảm trong dashboard báo cáo tổng hợp.

Báo cáo quản trị có thể hiển thị ID, owner, risk level và expiry; không cần hiển thị exploit detail hoặc đường dẫn nội bộ cho người không có quyền.

## 26. Theo dõi danh mục ngoại lệ

Quản trị cấp dịch vụ và cấp tổ chức cần nhìn thấy xu hướng, không chỉ từng ticket riêng lẻ.

Các chỉ số có thể theo dõi:

- Số ngoại lệ active theo service, team, control và risk level.
- Số ngoại lệ quá hạn.
- Ngoại lệ còn bao nhiêu ngày đến expiry.
- Tỷ lệ review đúng hạn.
- Tỷ lệ remediation milestone hoàn tất đúng hạn.
- Số lần gia hạn trên mỗi ngoại lệ.
- Tuổi trung bình và tuổi lớn nhất của ngoại lệ.
- Số ngoại lệ không có risk acceptor hợp lệ.
- Số ngoại lệ không có compensating control đã xác minh.
- Số ngoại lệ bị revoke do threat hoặc control failure.
- Các control có nhiều ngoại lệ lặp lại.
- Số ngoại lệ liên quan đến incident hoặc near miss.

### Cách đọc chỉ số

- Nhiều ngoại lệ cùng một control có thể cho thấy tiêu chuẩn khó triển khai hoặc nền tảng thiếu năng lực.
- Nhiều ngoại lệ hết hạn có thể cho thấy workflow reminder hoặc ownership yếu.
- Gia hạn lặp lại có thể cho thấy remediation không được tài trợ hoặc thời hạn không thực tế.
- Ngoại lệ không có bằng chứng kiểm soát bù trừ cho thấy risk acceptance chưa đủ cơ sở.
- Ngoại lệ tập trung ở một service có thể làm tăng blast radius nếu service đó bị compromise.

Không dùng mục tiêu "zero exceptions" một cách máy móc để khuyến khích nhóm che giấu rủi ro. Mục tiêu là minh bạch, giảm ngoại lệ không cần thiết và xử lý các rủi ro vượt appetite.

## 27. Runbook khi ngoại lệ sắp hết hạn

1. Xác định exception ID, service/asset, control và risk acceptor.
2. Kiểm tra expiry, review date và trạng thái remediation.
3. Xác minh compensating controls còn hoạt động.
4. Kiểm tra threat, incident và thay đổi scope kể từ lần review trước.
5. Lấy bằng chứng control hiện tại và milestone.
6. Nếu đã khắc phục, chạy control validation và chuẩn bị đóng.
7. Nếu chưa khắc phục, đánh giá lại residual risk và lựa chọn thay thế.
8. Chuyển yêu cầu gia hạn đến đúng risk acceptor trước expiry nếu còn cần.
9. Nếu không được gia hạn, kích hoạt hành động hết hạn đã phê duyệt.
10. Lưu quyết định, notification và kết quả.

Nếu không liên hệ được risk acceptor, escalation đến cấp có thẩm quyền. Không tự động gia hạn chỉ vì người phê duyệt vắng mặt.

## 28. Runbook khi compensating control mất hiệu lực

Ví dụ network isolation rule bị xóa, log forwarding ngừng hoặc allowlist không còn được cập nhật.

1. Phát hiện qua alert, control test hoặc review.
2. Xác định exception ID và control bù trừ bị lỗi.
3. Đánh giá ngay mức phơi bày mới và thời điểm bắt đầu.
4. Thực hiện containment theo runbook: cô lập thêm, disable luồng hoặc dừng chức năng nếu cần.
5. Thông báo service owner, security operations và risk acceptor.
6. Xác định ngoại lệ có cần revoke hay không.
7. Khôi phục biện pháp bù trừ hoặc triển khai kiểm soát thay thế.
8. Xác minh bằng evidence mới.
9. Đánh giá có dấu hiệu compromise hay không; nếu có, mở incident.
10. Ghi lại thời gian mất kiểm soát và ảnh hưởng.

Ngoại lệ chỉ được coi là active khi điều kiện kiểm soát bắt buộc vẫn được đáp ứng. Nếu control bù trừ quan trọng bị mất, cần chuyển sang trạng thái suspended/revoked hoặc trạng thái tương đương theo policy.

## 29. Ví dụ: chấp nhận rủi ro cho thiết bị legacy chưa có EDR

Một appliance phục vụ settlement chưa hỗ trợ EDR agent hiện tại. Nhà cung cấp dự kiến hỗ trợ phiên bản mới sau sáu tuần. Thiết bị vẫn cần xử lý giao dịch production trong thời gian chuyển đổi.

### Thông tin ban đầu

- Control: endpoint production phải có EDR được quản lý.
- Asset: một appliance cụ thể, không phải toàn bộ billing platform.
- Data: dữ liệu settlement có phân loại nhạy cảm.
- Constraint: kernel do vendor quản lý chưa tương thích.
- Business need: tránh dừng settlement trước khi có thiết bị thay thế.

### Đánh giá

Risk scenario là appliance bị compromise, dữ liệu settlement bị truy cập hoặc thiết bị được dùng làm điểm pivot. Inherent risk được đánh giá cao do EDR chưa có và tài sản nằm trong production.

Các lựa chọn được xem xét: thay appliance ngay, chuyển workload sang VM được hỗ trợ, giảm chức năng hoặc tiếp tục trong thời hạn ngắn. Nhóm chọn phương án chuyển đổi có thời hạn vì thay ngay có thể làm gián đoạn settlement và vendor cần thời gian xác nhận tương thích.

### Biện pháp bù trừ

- Chặn ingress từ Internet.
- Chỉ cho phép kết nối đến các endpoint settlement đã xác nhận.
- Cô lập appliance trong network segment riêng.
- Thu thập authentication log và network flow tập trung.
- Tăng tần suất vulnerability review.
- Giới hạn tài khoản quản trị qua bastion và phê duyệt hai người.
- Cảnh báo mọi thay đổi firewall và tài khoản đặc quyền.

Security reviewer đánh giá residual risk vẫn còn và nêu rõ EDR chưa được thay thế đầy đủ. Business risk owner có thẩm quyền chấp nhận rủi ro trong thời hạn đã xác định, với review giữa kỳ và điều kiện revoke nếu log forwarding hoặc network isolation mất hiệu lực.

### Đóng

Khi appliance mới được triển khai, nhóm xác minh EDR healthy, log gửi về SOC, test alert thành công và appliance cũ bị gỡ khỏi network. Control owner xác nhận yêu cầu gốc đã đáp ứng; risk owner đóng hồ sơ bằng evidence. Ticket mua sắm hoàn tất đơn thuần chưa đủ để đóng ngoại lệ.

## 30. Ví dụ: ngoại lệ mở cổng mạng trong cửa sổ migration

Một nhà cung cấp cần kết nối đến endpoint migration trong thời gian chuyển dữ liệu. Yêu cầu ban đầu là mở một port từ một dải IP rộng trong vài ngày.

Hồ sơ tốt cần:

- Xác định nguồn IP hoặc identity của đối tác.
- Xác định destination, protocol và port cụ thể.
- Giới hạn account và quyền thao tác.
- Chỉ cho phép trong maintenance window đã phê duyệt.
- Có người giám sát phiên kết nối.
- Bật logging và lưu session reference.
- Có ngày giờ tự động đóng rule.
- Có owner xác nhận sau migration rằng rule đã bị gỡ.

Nếu đối tác thay đổi IP, cần cập nhật và đánh giá lại. Không mở rộng phạm vi tự động để "cho kết nối chạy được". Sau migration, kiểm tra network policy thực tế và log để chứng minh quyền truy cập đã được thu hồi.

## 31. Ngoại lệ từ nhà cung cấp và dependency bên thứ ba

Một dịch vụ có thể phụ thuộc vào nhà cung cấp chưa đáp ứng yêu cầu bảo mật. Service owner vẫn cần đánh giá rủi ro của dữ liệu và kết nối mà tổ chức chia sẻ.

Hồ sơ cần:

- Dịch vụ, chức năng và dữ liệu được chia sẻ.
- Loại dữ liệu và mục đích xử lý.
- Vị trí xử lý/lưu trữ nếu liên quan.
- Control hoặc assurance evidence còn thiếu.
- Hợp đồng, DPA, SLA và nghĩa vụ thông báo.
- API scope, identity, encryption và network boundary.
- Kết quả vendor assessment và security review.
- Biện pháp giảm dữ liệu, token scope, egress và monitoring.
- Kế hoạch thay thế hoặc yêu cầu nhà cung cấp khắc phục.
- Risk acceptor có thẩm quyền với rủi ro chuỗi cung ứng.

Một chứng chỉ hết hạn hoặc tài liệu chưa cập nhật không tự động có nghĩa nhà cung cấp không an toàn; cần xác minh bản chất thiếu sót. Ngược lại, không có tài liệu cũng không chứng minh rủi ro thấp.

Nếu hợp đồng hoặc luật yêu cầu một chứng nhận cụ thể, risk acceptor nội bộ không thể tự miễn nghĩa vụ đó.

## 32. Ngoại lệ liên quan đến vulnerability và patch

Khi chưa thể vá một lỗ hổng, hồ sơ cần tham chiếu finding cụ thể:

- CVE hoặc vulnerability ID nếu có.
- Package/product và phiên bản bị ảnh hưởng.
- Asset và môi trường.
- Mức độ phơi bày và khả năng khai thác.
- Exploit status và threat intelligence.
- Bản vá hoặc workaround đã thử.
- Lý do chưa thể áp dụng.
- Biện pháp giảm thiểu như disable feature, isolate, WAF/IPS hoặc access restriction.
- Cách theo dõi exploit attempt.
- Patch target date và điều kiện revoke.

Không chỉ dựa vào CVSS. Cần xem asset có thể truy cập từ đâu, dữ liệu nào bị ảnh hưởng, exploit có đang được dùng và kiểm soát bù trừ có hiệu lực không.

Nếu có exploit đang hoạt động và tài sản phơi bày rộng, có thể phải cô lập hoặc tắt chức năng thay vì chấp nhận tiếp tục vận hành. Quyết định phụ thuộc risk appetite và khả năng containment, không chỉ điểm số scanner.

## 33. Tích hợp ngoại lệ vào ORR và quyết định go-live

Trong ORR, ngoại lệ phải được xem xét cùng service ownership, data classification, dependency, SLI/SLO, runbook và incident response.

Người đánh giá cần hỏi:

- Có ngoại lệ nào áp dụng cho service hoặc dependency không?
- Control nào chưa đáp ứng và bằng chứng là gì?
- Scope có chính xác và giới hạn không?
- Risk acceptor có đúng thẩm quyền không?
- Residual risk có nằm trong risk appetite không?
- Compensating controls đã hoạt động và được test chưa?
- Expiry và review date có trước khi rủi ro trở nên không thể kiểm soát không?
- Remediation có owner, ticket và milestone không?
- Hành động khi expiry hoặc control failure đã được định nghĩa không?
- Ngoại lệ có liên quan đến pháp lý, compliance hoặc hợp đồng không?

### Tác động đến quyết định readiness

Một ngoại lệ có thể được chấp nhận có điều kiện nếu rủi ro còn lại nằm trong appetite, đúng thẩm quyền phê duyệt, biện pháp bù trừ có hiệu lực và thời hạn được kiểm soát. Một ngoại lệ không có risk acceptor, không có thời hạn, vượt thẩm quyền hoặc liên quan nghĩa vụ bắt buộc chưa được giải quyết là khoảng trống readiness nghiêm trọng.

ORR không tự phê duyệt ngoại lệ chỉ vì hội đồng triển khai đồng ý go-live. Hồ sơ ngoại lệ phải có quyết định riêng theo quy trình risk governance. Nếu ORR phát hiện một sai khác mới, cần mở assessment trước khi đưa dịch vụ vào production hoặc giới hạn phạm vi go-live theo quyết định có thẩm quyền.

## 34. Checklist cho người yêu cầu và người phê duyệt

### Requester

- [ ] Đã xác định control ID và yêu cầu chính xác.
- [ ] Đã xác định asset/service và scope cụ thể.
- [ ] Đã mô tả lý do kỹ thuật/nghiệp vụ và thời gian cần.
- [ ] Đã xem xét khắc phục, thay thế, cô lập hoặc giảm phạm vi.
- [ ] Đã mô tả threat scenario và tác động.
- [ ] Đã đề xuất compensating controls có owner và evidence.
- [ ] Đã có remediation ticket, milestone và target date.
- [ ] Đã đề xuất expiry và review date.
- [ ] Đã xác định risk acceptor theo authority matrix.

### Security reviewer/control owner

- [ ] Sai khác được xác minh và control interpretation chính xác.
- [ ] Inherent và residual risk có cơ sở.
- [ ] Biện pháp bù trừ thực sự giảm risk scenario.
- [ ] Evidence có thể kiểm tra và không quá hạn.
- [ ] Scope không rộng hơn nhu cầu.
- [ ] Điều kiện revoke và expiry rõ.
- [ ] Nghĩa vụ pháp lý/compliance đã được kiểm tra khi cần.

### Risk acceptor

- [ ] Có thẩm quyền với mức rủi ro và tài sản liên quan.
- [ ] Hiểu residual risk và tác động nếu sự cố xảy ra.
- [ ] Đã xem các lựa chọn thay thế.
- [ ] Chấp nhận rõ phạm vi, điều kiện và thời hạn.
- [ ] Có owner theo dõi và remediation plan.
- [ ] Có cơ chế review, revoke và escalation.

## 35. Checklist vận hành danh mục ngoại lệ

| Câu hỏi | Điều kiện có thể chấp nhận |
|---|---|
| Mỗi ngoại lệ có ID và control reference không? | Có định danh và yêu cầu gốc |
| Phạm vi tài sản có chính xác không? | Có service/asset, môi trường, phiên bản và data class |
| Có risk scenario và residual risk không? | Có đánh giá và cơ sở bằng chứng |
| Risk acceptor có thẩm quyền không? | Được xác định theo authority matrix |
| Có compensating controls không? | Có owner, trạng thái và evidence |
| Có ngày hết hạn và review date không? | Có thời hạn cụ thể, không vô thời hạn |
| Có remediation plan không? | Có ticket, owner, milestone và target |
| Có quy trình gia hạn không? | Reassessment và approval mới |
| Có hành động khi expiry không? | Có revoke, enforce, isolate hoặc stop theo policy |
| Có kiểm tra control failure không? | Có alert, owner và runbook |
| Hồ sơ có audit trail không? | Có actor, timestamp, revision và decision |
| Ngoại lệ có được đưa vào ORR không? | Có danh mục, trạng thái và rủi ro còn lại |
| Có báo cáo xu hướng không? | Có tuổi, expiry, renewal và control concentration |

## 36. Những sai lầm thường gặp

**Requester tự chấp nhận rủi ro của chính mình.** Điều này có thể tạo xung đột lợi ích và vượt thẩm quyền. Xác định risk acceptor độc lập theo authority matrix.

**Chỉ có chữ ký nhưng không có risk assessment.** Người phê duyệt không biết mình đang chấp nhận điều gì. Ghi threat scenario, impact, likelihood và residual risk.

**Ngoại lệ không có expiry.** Rủi ro tồn tại vô thời hạn và không được xem lại. Bắt buộc ngày hết hạn và review date.

**Dùng ngày hết hạn rất xa để tránh gia hạn.** Quyết định mất ý nghĩa tạm thời. Chọn thời hạn ngắn nhất cần thiết và yêu cầu phê duyệt lại.

**Compensating control chỉ là lời hứa.** Không có cách chứng minh hiệu lực. Ghi owner, cấu hình, test và cảnh báo khi mất hiệu lực.

**Phạm vi ghi quá rộng.** Một ngoại lệ cho một appliance bị áp dụng cho cả service. Liệt kê asset và environment cụ thể.

**Gia hạn tự động khi remediation trễ.** Rủi ro không được đánh giá lại. Yêu cầu cập nhật threat, residual risk và phê duyệt mới.

**Đóng ticket mà không xác minh kiểm soát.** Trạng thái công cụ không chứng minh tài sản đã đáp ứng policy. Chạy control validation và lưu evidence.

**Dùng ngoại lệ để xử lý false positive.** Làm sai bản chất finding và tạo risk record không cần thiết. Xác minh false positive theo quy trình triage.

**Cho rằng risk acceptance miễn nghĩa vụ pháp lý.** Thẩm quyền nội bộ không thay thế luật, hợp đồng hoặc yêu cầu regulator. Chuyển compliance/legal khi cần.

**Không theo dõi khi compensating control mất hiệu lực.** Residual risk có thể tăng đột ngột. Có alert, runbook và điều kiện revoke.

**Không đưa ngoại lệ vào ORR.** Hội đồng readiness không nhìn thấy khoảng trống bảo mật. Liên kết exception register với service và readiness evidence.

## 37. Tiêu chí hoàn tất ghi nhận ngoại lệ bảo mật

Bước đánh giá có thể được xem là hoàn tất khi:

- Control và sai khác được xác định bằng ID, yêu cầu và bằng chứng.
- Asset, service, environment, data class và luồng bị ảnh hưởng được giới hạn.
- Threat scenario, inherent risk và residual risk được đánh giá có cơ sở.
- Các lựa chọn khắc phục, thay thế, cô lập hoặc giảm phạm vi đã được xem xét.
- Compensating controls có owner, bằng chứng, monitoring và điều kiện mất hiệu lực.
- Requester, service owner, control owner, security reviewer và risk acceptor được phân biệt.
- Risk acceptor có thẩm quyền phù hợp với mức rủi ro và delegation of authority.
- Approval ghi rõ quyết định, điều kiện, ngày hiệu lực, review date và expiry.
- Remediation có ticket, owner, milestone và target date.
- Workflow xử lý được review, renewal, expiry, revoke và closure.
- Không dùng ngoại lệ để miễn nghĩa vụ pháp lý hoặc thay thế incident response.
- Hồ sơ có audit trail, evidence reference và quyền truy cập phù hợp.
- Danh mục ngoại lệ được đưa vào dashboard, runbook và hồ sơ ORR.
- Khi hết hạn hoặc kiểm soát bù trừ mất hiệu lực, có hành động được định nghĩa và người chịu trách nhiệm.

Khi tổ chức có thể chỉ ra chính xác điều gì đang được miễn trừ, tài sản nào chịu ảnh hưởng, ai có thẩm quyền chấp nhận residual risk, biện pháp nào đang bảo vệ dịch vụ và thời điểm nào quyết định hết hiệu lực, ngoại lệ mới có thể được quản trị như một quyết định vận hành có kiểm soát.
