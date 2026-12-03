# Post-change review

## 1. Post-change review là gì?

**Post-change review (rà soát sau thay đổi)** là hoạt động đánh giá có cấu trúc sau khi một thay đổi đã được triển khai nhằm xác định thay đổi có đạt mục tiêu, đáp ứng điều kiện phê duyệt, duy trì kiểm soát và tạo ra kết quả như dự kiến hay không. Hoạt động này xem xét cả kết quả kỹ thuật, tác động nghiệp vụ, an toàn thông tin, vận hành, rủi ro còn lại và chất lượng của quy trình quản trị thay đổi.

Trong quản trị thay đổi, phê duyệt và triển khai thành công chưa đủ để kết luận thay đổi đã đạt yêu cầu. Một bản phát hành có thể hoàn tất nhưng chức năng chưa được người dùng chấp nhận; một cấu hình có thể đúng ở thời điểm triển khai nhưng log không được gửi sau đó; một tích hợp có thể hoạt động nhưng làm lộ dữ liệu nhiều hơn dự kiến; một thay đổi khẩn cấp có thể khôi phục dịch vụ nhưng để lại quyền truy cập tạm thời chưa thu hồi. Post-change review giúp phát hiện những khác biệt này và xác định hành động cần thiết.

Ví dụ, tổ chức mở cổng dịch vụ khách hàng ra Internet sau khi bổ sung đăng nhập bên ngoài và API cho đối tác. Rà soát sau thay đổi cần kiểm tra chức năng có hoạt động theo yêu cầu, xác thực và phân quyền có được áp dụng đúng, log có ghi nhận đầy đủ, cảnh báo có đến đúng nhóm trực, dữ liệu có được bảo vệ và các điều kiện phê duyệt đã đạt hay chưa. Nếu có tài khoản đối tác chưa được thu hồi hoặc một API chưa gửi log, tổ chức phải ghi nhận gap, đánh giá rủi ro và giao người xử lý.

Trong module **SECURITY_GOVERNANCE_RISK**, post-change review nối quyết định thay đổi với kết quả thực tế và hồ sơ quản trị rủi ro. Hoạt động này hỗ trợ xác nhận hiệu lực kiểm soát, cập nhật risk register, đóng hoặc mở lại treatment action, quản lý ngoại lệ và tạo bằng chứng phục vụ lãnh đạo, khách hàng hoặc kiểm toán.

## 2. Mục tiêu của rà soát sau thay đổi

Post-change review cần trả lời các câu hỏi chính:

- Thay đổi có được triển khai đúng phạm vi và phiên bản đã phê duyệt không?
- Mục tiêu nghiệp vụ và tiêu chí nghiệm thu có đạt không?
- Điều kiện bảo mật, quyền riêng tư, tuân thủ và vận hành có được đáp ứng không?
- Kiểm soát mới hoặc thay đổi có được triển khai và vận hành đúng không?
- Có tác động ngoài dự kiến, lỗi, sự cố hoặc suy giảm dịch vụ không?
- Rủi ro mới nào xuất hiện và mức rủi ro còn lại có nằm trong khẩu vị không?
- Kế hoạch rollback, hỗ trợ và khôi phục có hoạt động khi cần không?
- Hồ sơ, cấu hình, sơ đồ, runbook và danh mục tài sản đã được cập nhật chưa?
- Có hành động tiếp theo, người chịu trách nhiệm và thời hạn rõ ràng không?
- Quy trình quản trị thay đổi có điểm nào cần cải thiện?

Kết quả rà soát không chỉ là kết luận “thành công” hoặc “thất bại”. Thay đổi có thể đạt mục tiêu chính nhưng còn một số gap có thể quản lý; có thể cần theo dõi thêm do chưa đủ thời gian quan sát; hoặc phải mở lại xử lý khi phát hiện rủi ro nghiêm trọng.

## 3. Phân biệt post-change review với các hoạt động khác

Các hoạt động sau thường có liên quan nhưng có mục đích khác nhau:

| Hoạt động | Thời điểm | Mục đích chính |
|---|---|---|
| Change approval | Trước triển khai | Xem xét đề xuất, tác động, rủi ro, nguồn lực và thẩm quyền |
| Pre-implementation check | Ngay trước triển khai | Xác nhận điều kiện phát hành, backup, rollback, phê duyệt và readiness |
| Deployment verification | Trong hoặc ngay sau triển khai | Xác nhận thay đổi đã được áp dụng đúng và hệ thống hoạt động cơ bản |
| Post-change review | Sau triển khai | Đánh giá kết quả, tác động, kiểm soát, rủi ro và bài học |
| Post-implementation review (PIR) | Sau khi dự án hoặc đợt triển khai ổn định | Đánh giá tổng thể mục tiêu, lợi ích, chi phí, tiến độ, vận hành và bài học |
| Incident review | Sau sự cố | Phân tích sự kiện, nguyên nhân, tác động, phản ứng và biện pháp ngăn tái diễn |
| Control effectiveness assessment | Theo chu kỳ hoặc theo sự kiện | Đánh giá thiết kế, triển khai và hiệu lực vận hành của kiểm soát |

Trong một số tổ chức, post-change review là một phần của PIR. Với thay đổi kỹ thuật nhỏ, một cuộc rà soát ngắn có thể đủ. Với thay đổi lớn, thay đổi khẩn cấp, hệ thống trọng yếu hoặc thay đổi ảnh hưởng đến dữ liệu nhạy cảm, cần rà soát chuyên sâu và có thể thực hiện nhiều đợt.

## 4. Khi nào cần thực hiện post-change review?

Không phải mọi thay đổi đều cần cùng mức độ rà soát. Tổ chức cần xác định tiêu chí theo mức rủi ro và loại thay đổi. Các trường hợp thường cần rà soát gồm:

- Thay đổi lớn về kiến trúc, nền tảng, mạng, danh tính hoặc lưu trữ dữ liệu.
- Mở dịch vụ ra Internet hoặc bổ sung nhóm người dùng bên ngoài.
- Thêm API, tích hợp, nhà cung cấp hoặc subprocessor.
- Thay đổi cơ chế xác thực, phân quyền, mã hóa, ghi log hoặc giám sát.
- Thay đổi ảnh hưởng đến dữ liệu cá nhân, dữ liệu nhạy cảm hoặc dữ liệu trọng yếu.
- Thay đổi hệ thống production, dịch vụ trọng yếu hoặc khả năng khôi phục.
- Thay đổi có điều kiện phê duyệt, ngoại lệ hoặc rủi ro còn lại cần theo dõi.
- Thay đổi khẩn cấp được thực hiện trong sự cố hoặc để xử lý lỗ hổng nghiêm trọng.
- Thay đổi có rollback, lỗi, gián đoạn hoặc tác động ngoài dự kiến.
- Thay đổi theo yêu cầu kiểm toán, khách hàng hoặc cơ quan quản lý.

Với thay đổi nhỏ, tổ chức có thể dùng xác minh sau triển khai và ghi nhận kết quả trong change record. Với thay đổi trọng yếu, cần có người rà soát độc lập phù hợp, tiêu chí nghiệm thu rõ và thời điểm kiểm tra được xác định trước.

## 5. Xác định phạm vi và thời điểm rà soát

Phạm vi review phải khớp với thay đổi đã được phê duyệt. Cần xác định:

1. Mã change request và phiên bản được triển khai.
2. Hệ thống, dịch vụ, môi trường, dữ liệu và nhóm người dùng bị ảnh hưởng.
3. Phần thay đổi đã triển khai, phần bị hoãn và phần bị loại bỏ.
4. Các điều kiện phê duyệt và rủi ro được chấp nhận.
5. Các kiểm soát mới, kiểm soát bị sửa hoặc bị ngừng.
6. Nhà cung cấp, tích hợp và phụ thuộc liên quan.
7. Thời kỳ quan sát và nguồn bằng chứng.
8. Các nhóm chịu trách nhiệm xác nhận kết quả.

Thời điểm review cần đủ gần để phát hiện sai lệch và đủ lâu để quan sát hoạt động thực tế. Có thể chia thành:

- **Immediate verification:** ngay sau triển khai để xác nhận cấu hình, dịch vụ, quyền và log cơ bản.
- **Early-life review:** sau giai đoạn ổn định ban đầu để kiểm tra lỗi, cảnh báo, tải và phản hồi người dùng.
- **Follow-up review:** sau một khoảng vận hành đủ dài để đánh giá kiểm soát theo chu kỳ, xu hướng và hiệu lực.

Thời hạn cụ thể phụ thuộc mức độ thay đổi và tốc độ phát sinh rủi ro. Không nên chờ hết một quý mới kiểm tra nếu thay đổi có thể gây hậu quả nghiêm trọng ngay sau phát hành.

## 6. Đầu vào cần chuẩn bị

Trước khi review, cần thu thập:

- Change request, mô tả thay đổi và scope baseline trước/sau.
- Quyết định phê duyệt, điều kiện, ngoại lệ và người phê duyệt.
- Kế hoạch triển khai, kế hoạch kiểm thử, rollback và kết quả triển khai.
- Yêu cầu nghiệp vụ, tiêu chí nghiệm thu và kết quả người dùng xác nhận.
- Risk assessment trước thay đổi và risk register hiện tại.
- Control design, control mapping và danh sách kiểm soát bị ảnh hưởng.
- Cấu hình, log, ticket, báo cáo giám sát và kết quả kiểm thử.
- Sự cố, lỗi, cảnh báo, yêu cầu hỗ trợ và phản hồi người dùng.
- Tài liệu kiến trúc, data flow, danh mục tài sản và runbook cập nhật.
- Hồ sơ vendor, hợp đồng, subprocessor và evidence nếu có thay đổi bên thứ ba.
- Kế hoạch hành động còn mở, phụ thuộc và quyết định chấp nhận rủi ro.

Nên xác định trước nguồn bằng chứng và người cung cấp. Nếu một bằng chứng chưa có, ghi rõ thiếu ở đâu, ai bổ sung và khi nào. Không nên thay thế bằng chứng bằng nhận định miệng nếu kết luận liên quan đến kiểm soát trọng yếu.

## 7. Các chiều cần đánh giá

### 7.1. Mức độ hoàn thành phạm vi

So sánh phạm vi đã duyệt với nội dung thực tế được triển khai. Kiểm tra:

- Các chức năng và sản phẩm bàn giao có đầy đủ không?
- Có thành phần nào bị bỏ, thay thế hoặc triển khai khác thiết kế không?
- Có thay đổi nào chưa được phê duyệt không?
- Cấu hình production có khớp phiên bản đã kiểm thử không?
- Các điều kiện trước phát hành đã được xác nhận chưa?

Nếu phạm vi thực tế khác baseline, cần xác định thay đổi đó đã được phê duyệt qua quy trình phù hợp hay chưa. Một sai lệch không được phê duyệt cần được ghi nhận và đánh giá tác động.

### 7.2. Kết quả nghiệp vụ và sản phẩm

Đánh giá chức năng có giải quyết nhu cầu đã xác định, đáp ứng tiêu chí nghiệm thu và không tạo ra trở ngại đáng kể cho quy trình nghiệp vụ hay không. Có thể xem:

- Tỷ lệ giao dịch thành công và lỗi.
- Thời gian xử lý, khả năng đáp ứng và mức độ sử dụng.
- Phản hồi người dùng, khiếu nại và yêu cầu hỗ trợ.
- Mức độ đạt lợi ích hoặc kết quả kỳ vọng.
- Những chức năng được đưa vào sử dụng hoặc chưa được chấp nhận.

Kết quả nghiệp vụ cần được xem cùng kết quả bảo mật. Một tính năng được sử dụng nhiều nhưng cho phép truy cập vượt quyền không thể được xem là thành công toàn diện.

### 7.3. An toàn thông tin và quyền riêng tư

Kiểm tra các kiểm soát bị ảnh hưởng:

- Xác thực, MFA, SSO, quản lý phiên và khôi phục tài khoản.
- Phân quyền, quyền tối thiểu, tài khoản dịch vụ và tài khoản đặc quyền.
- Mã hóa, quản lý khóa, bảo vệ dữ liệu khi truyền và lưu trữ.
- Quản lý bí mật, token, khóa API và chứng thư.
- Ghi log, đồng bộ thời gian, cảnh báo và giám sát.
- Quét lỗ hổng, cấu hình an toàn và kiểm thử bảo mật.
- Phân loại, lưu giữ, xuất, chia sẻ và xóa dữ liệu.
- Quy trình ứng phó sự cố, cô lập, thu hồi quyền và thông báo.

Đánh giá xem kiểm soát có bao phủ đúng môi trường, tài khoản, dữ liệu và nhóm người dùng mới không. Cần xem cả cấu hình và hoạt động thực tế trong thời kỳ quan sát.

### 7.4. Tính sẵn sàng và vận hành

Kiểm tra thời gian phản hồi, lỗi, tải, năng lực, giám sát, hỗ trợ, sao lưu và khôi phục. Nếu thay đổi ảnh hưởng đến dịch vụ trọng yếu, cần xác minh RTO/RPO, phương án chuyển đổi dự phòng và khả năng rollback.

### 7.5. Nghĩa vụ và hợp đồng

Đánh giá xem thay đổi có làm phát sinh yêu cầu pháp lý, hợp đồng, SLA, quyền riêng tư hoặc nghĩa vụ thông báo mới không. Nếu có vendor hoặc subprocessor, kiểm tra điều khoản, phạm vi dịch vụ, quyền truy cập, evidence và trách nhiệm chia sẻ.

### 7.6. Nguồn lực và chi phí

So sánh chi phí và nguồn lực thực tế với ước lượng. Xác định phát sinh do thay đổi, chi phí vận hành thường xuyên, kỹ năng cần bổ sung và phụ thuộc chưa giải quyết. Nếu lợi ích hoặc chi phí khác đáng kể so với business case, ghi nhận nguyên nhân và tác động đến quyết định tiếp theo.

## 8. Xác minh kiểm soát sau thay đổi

Một phần quan trọng của post-change review là kiểm tra xem kiểm soát được thiết kế hoặc thay đổi đã hoạt động trong môi trường thực tế hay chưa.

### 8.1. Kiểm tra thiết kế và phạm vi

Đối chiếu control objective với thay đổi thực tế. Xác định:

- Control có xử lý đúng risk scenario không?
- Phạm vi có bao gồm tài sản, người dùng và dữ liệu mới không?
- Vai trò, tần suất và điều kiện kích hoạt có rõ không?
- Ngoại lệ và tình huống lỗi có được thiết kế không?
- Bằng chứng nào được tạo và ai rà soát?

### 8.2. Kiểm tra triển khai

Xác minh cấu hình hoặc quy trình đã được áp dụng trên đúng hệ thống và môi trường. Có thể dùng cấu hình, báo cáo độ bao phủ, ticket triển khai, kiểm tra truy cập và xác nhận của control owner.

Không nên chỉ dựa vào tài liệu thiết kế hoặc ảnh chụp ở môi trường thử nghiệm để kết luận production đã được cấu hình đúng.

### 8.3. Kiểm tra vận hành

Chọn mẫu hoặc xem dữ liệu trong thời kỳ phù hợp để xác nhận kiểm soát được thực hiện đúng. Ví dụ:

- Kiểm tra các lần cấp quyền có phê duyệt và có thu hồi đúng hạn.
- Kiểm tra log đăng nhập và hoạt động đặc quyền.
- Kiểm tra cảnh báo có được chuyển đến người trực và xử lý theo thời gian mục tiêu.
- Kiểm tra các lần sao lưu và kết quả khôi phục.
- Kiểm tra rà soát quyền hoặc xác nhận của chủ sở hữu dữ liệu.

Phương pháp và số mẫu cần tương xứng với tần suất, mức độ trọng yếu và rủi ro. Nếu chưa có đủ thời gian vận hành để kiểm tra chu kỳ, ghi rõ review chỉ xác nhận triển khai ban đầu và đặt lịch follow-up.

### 8.4. Kiểm tra ngoại lệ và phụ thuộc

Rà soát tài khoản, hệ thống, dữ liệu hoặc quy trình được miễn trừ. Xác nhận ngoại lệ có người phê duyệt, thời hạn, biện pháp bù trừ và điều kiện thu hồi. Kiểm tra phụ thuộc vào nhà cung cấp, dịch vụ dùng chung hoặc hệ thống định danh có hoạt động như giả định không.

## 9. Đánh giá sự cố và tác động ngoài dự kiến

Sau thay đổi, cần rà soát các sự kiện xảy ra trong giai đoạn triển khai và ổn định:

- Gián đoạn dịch vụ, suy giảm hiệu năng hoặc mất dữ liệu.
- Lỗi xác thực, cấp quyền sai hoặc truy cập vượt phạm vi.
- Cảnh báo bảo mật bất thường hoặc log bị thiếu.
- Lỗi tích hợp, xử lý dữ liệu sai hoặc giao dịch trùng lặp.
- Tài khoản tạm thời chưa thu hồi hoặc cấu hình khẩn cấp còn tồn tại.
- Sự cố từ vendor, subprocessor hoặc dịch vụ phụ thuộc.
- Phản hồi người dùng cho thấy chức năng có hành vi ngoài dự kiến.

Nếu có sự cố, post-change review cần liên kết với incident review. Không thay thế quy trình ứng phó sự cố đang có hiệu lực. Khi sự cố nghiêm trọng vẫn đang diễn ra, ưu tiên bảo vệ con người, dữ liệu và dịch vụ theo quy trình ứng phó; review sau thay đổi sẽ tiếp tục khi có đủ điều kiện.

### 9.1. Phân biệt sự cố do thay đổi và sự kiện trùng thời điểm

Không nên kết luận một sự cố do thay đổi chỉ vì nó xảy ra sau phát hành. Cần xem mốc thời gian, log, thay đổi cấu hình, luồng xử lý, thành phần liên quan và các giả thuyết khác. Ghi rõ mức độ chắc chắn của kết luận. Nếu chưa đủ bằng chứng, dùng trạng thái cần điều tra thay vì khẳng định nguyên nhân.

### 9.2. Tác động ngoài dự kiến

Một thay đổi có thể tạo hậu quả không nằm trong change request, ví dụ tăng tải cho hệ thống định danh, tạo thêm dữ liệu log nhạy cảm, làm thay đổi cách người dùng chia sẻ tài liệu hoặc khiến đội hỗ trợ nhận thêm yêu cầu. Các tác động này cần được ghi nhận, đánh giá và đưa vào kế hoạch xử lý nếu có ảnh hưởng đáng kể.

## 10. Đánh giá rủi ro còn lại

Rủi ro còn lại sau thay đổi có thể khác với dự kiến vì:

- Một số control chưa triển khai hoặc chỉ bao phủ một phần.
- Hiệu lực thực tế thấp hơn giả định trong risk assessment.
- Phát sinh đường truy cập, dữ liệu hoặc phụ thuộc mới.
- Tác động nghiệp vụ lớn hơn dự kiến.
- Ngoại lệ kéo dài hoặc biện pháp tạm thời không đủ.
- Có sự cố hoặc thay đổi môi trường sau triển khai.

Risk owner cần đánh giá lại likelihood và impact theo phương pháp đã được tổ chức phê duyệt, dựa trên kiểm soát thực tế và bằng chứng. Không hạ mức rủi ro chỉ vì change request đã đóng hoặc hành động đã chuyển sang trạng thái Implemented.

Nếu residual risk vượt khẩu vị, cần bổ sung treatment, thu hẹp chức năng, giới hạn truy cập, áp dụng biện pháp bù trừ hoặc chuyển cấp quyết định. Việc chấp nhận rủi ro phải do đúng người có thẩm quyền thực hiện và có thời hạn, điều kiện rà soát khi cần.

## 11. Xác định tiêu chí thành công

Tiêu chí review cần được xác định trước hoặc ngay khi phê duyệt thay đổi. Có thể chia thành:

| Nhóm | Ví dụ tiêu chí |
|---|---|
| Phạm vi | Các chức năng, hệ thống và môi trường trong baseline được triển khai; sai lệch có phê duyệt |
| Nghiệp vụ | Quy trình đạt kết quả, giao dịch thành công và người dùng chấp nhận theo ngưỡng |
| Bảo mật | Xác thực, phân quyền, mã hóa và cấu hình đạt yêu cầu đã duyệt |
| Giám sát | Log được thu thập, cảnh báo được thử nghiệm và có người xử lý |
| Vận hành | SLA, năng lực, hỗ trợ, backup và khôi phục đáp ứng mục tiêu |
| Tuân thủ | Yêu cầu và điều kiện hợp đồng được xác minh trong phạm vi áp dụng |
| Rủi ro | Residual risk được đánh giá và nằm trong khẩu vị hoặc có quyết định hợp lệ |
| Hồ sơ | Sơ đồ, runbook, danh mục tài sản và hồ sơ kiểm soát được cập nhật |

Tiêu chí nên có giá trị mục tiêu, cách đo, nguồn dữ liệu, thời kỳ, owner và người xác nhận. Ví dụ “log hoạt động đầy đủ” cần được cụ thể hóa thành nguồn log nào, tỷ lệ thu thập, khoảng thời gian, cách phát hiện mất log và ai chịu trách nhiệm.

## 12. Quy trình thực hiện post-change review

### Bước 1. Xác định trigger và owner

Change manager hoặc người quản lý thay đổi xác định thay đổi nào cần review, thời điểm, phạm vi và người chủ trì. Với thay đổi trọng yếu, cần có người đánh giá phù hợp không trực tiếp thực hiện toàn bộ thay đổi.

### Bước 2. Xác nhận baseline và phiên bản triển khai

Thu thập change request đã duyệt, phạm vi, điều kiện, phiên bản và hồ sơ triển khai. Xác định phần thay đổi thực tế và sai lệch so với phê duyệt.

### Bước 3. Xác định tiêu chí và bằng chứng

Chọn tiêu chí theo mục tiêu, rủi ro và điều kiện phê duyệt. Lập danh sách bằng chứng, nguồn, kỳ quan sát và người cung cấp.

### Bước 4. Kiểm tra kết quả và phạm vi

Đối chiếu sản phẩm bàn giao, chức năng, cấu hình và phạm vi thực tế. Ghi nhận phần đạt, chưa đạt, bị hoãn hoặc triển khai ngoài phạm vi.

### Bước 5. Kiểm tra kiểm soát và vận hành

Đánh giá thiết kế, triển khai, hoạt động, bằng chứng, ngoại lệ và phụ thuộc của các control bị ảnh hưởng.

### Bước 6. Xem xét sự cố và tác động ngoài dự kiến

Rà soát incident, lỗi, cảnh báo, gián đoạn, phản hồi người dùng và tác động đến hệ thống liên quan. Liên kết incident review khi cần.

### Bước 7. Đánh giá risk và residual risk

Cập nhật risk scenario, likelihood, impact, control gap và mức rủi ro còn lại. Xác định cần treatment bổ sung hoặc quyết định chấp nhận.

### Bước 8. Xác định hành động và kết luận

Ghi action, owner, due date, nguồn lực, tiêu chí đóng và ưu tiên. Kết luận trạng thái review: đạt, đạt có điều kiện, cần hành động bổ sung hoặc không đạt.

### Bước 9. Phê duyệt và cập nhật hồ sơ

Risk owner, control owner, product/project owner và cấp có thẩm quyền xem xét theo phạm vi. Cập nhật change record, risk register, control library, vendor register và tài liệu vận hành.

### Bước 10. Theo dõi và đóng review

Theo dõi action đến khi đạt tiêu chí và được xác minh. Nếu có điều kiện chưa hoàn thành, ghi rõ trạng thái và ngày rà soát lại. Chỉ đóng review theo cơ chế được phê duyệt.

~~~mermaid
flowchart TD
    A[Chọn thay đổi cần review] --> B[Xác nhận baseline và phiên bản]
    B --> C[Đặt tiêu chí và thu thập evidence]
    C --> D[Kiểm tra phạm vi và kết quả]
    D --> E[Đánh giá control và vận hành]
    E --> F[Rà soát incident và tác động ngoài dự kiến]
    F --> G[Đánh giá residual risk]
    G --> H[Lập action và kết luận]
    H --> I[Phê duyệt, cập nhật hồ sơ]
    I --> J[Theo dõi và đóng review]
~~~

## 13. Kết luận review và cách xử lý

Có thể sử dụng các kết luận sau:

| Kết luận | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| Successful | Mục tiêu, điều kiện và tiêu chí trọng yếu đạt; không còn gap cần xử lý trong phạm vi review | Hoàn tất hồ sơ và theo dõi theo chu kỳ thông thường |
| Successful with actions | Mục tiêu chính đạt nhưng còn hành động nhỏ hoặc điều kiện theo dõi | Giao owner, thời hạn và theo dõi đến khi xác minh |
| Partially successful | Một phần phạm vi hoặc tiêu chí chưa đạt; rủi ro còn lại cần xử lý | Bổ sung treatment, thu hẹp phạm vi hoặc chuyển cấp |
| Unsuccessful | Thay đổi không đạt mục tiêu hoặc tạo rủi ro không thể chấp nhận | Rollback, tạm dừng, sửa đổi hoặc quyết định phương án khác |
| Inconclusive | Chưa đủ thời gian hoặc bằng chứng để kết luận | Thu thập thêm evidence và đặt lịch review tiếp |

Các nhãn cần được định nghĩa trong quy trình nội bộ. Một review “Successful with actions” không có nghĩa các action có thể bỏ qua; mỗi action vẫn cần owner và tiêu chí đóng. Một review “Inconclusive” cần chỉ rõ bằng chứng còn thiếu và ngày kết luận dự kiến.

## 14. Rollback, remediation và quyết định tiếp tục

Khi review phát hiện vấn đề, tổ chức cần xác định cách xử lý:

- **Rollback:** đưa hệ thống về trạng thái trước thay đổi khi có thể và phù hợp.
- **Remediation:** sửa lỗi hoặc bổ sung kiểm soát mà không đảo ngược toàn bộ thay đổi.
- **Containment:** giới hạn chức năng, quyền, dữ liệu hoặc kết nối để giảm tác động trong thời gian xử lý.
- **Phased release:** giữ một phần phạm vi, hoãn phần chưa đạt và triển khai theo giai đoạn.
- **Accept with conditions:** tiếp tục sử dụng trong điều kiện có biện pháp, giới hạn, owner và phê duyệt rủi ro hợp lệ.
- **Suspend or reject:** tạm dừng hoặc ngừng thay đổi khi rủi ro không thể quản lý.

Rollback không phải lúc nào cũng an toàn hoặc khả thi. Dữ liệu đã chuyển đổi, giao dịch đã phát sinh hoặc thay đổi schema có thể khiến việc quay lại tạo thêm rủi ro. Kế hoạch rollback cần được thiết kế và kiểm tra trước; khi không thể rollback, cần phương án containment và phục hồi được phê duyệt.

Quyết định tiếp tục phải dựa trên mức rủi ro, nghĩa vụ, khả năng kiểm soát và thẩm quyền. Không nên tiếp tục chỉ vì chi phí đã đầu tư hoặc ngày phát hành đã công bố.

## 15. Ví dụ thực tế: rà soát sau khi mở API cho đối tác

### 15.1. Bối cảnh thay đổi

Một doanh nghiệp bổ sung API để đối tác cập nhật trạng thái đơn hàng. Trước thay đổi, chỉ nhân viên nội bộ có thể truy cập hệ thống qua mạng riêng. Phạm vi mới bổ sung danh tính máy-máy, token API, endpoint Internet-facing và quyền cập nhật dữ liệu từ đối tác.

Trước khi phát hành, change authority yêu cầu:

- Mỗi đối tác có thông tin xác thực riêng.
- API chỉ cho phép thao tác trên đơn hàng thuộc đối tác đó.
- Có giới hạn tốc độ và kiểm tra đầu vào.
- Log API được gửi về hệ thống giám sát.
- Có quy trình thu hồi token và xử lý sự cố.
- Kiểm thử phân quyền và bảo mật API phải đạt tiêu chí.

### 15.2. Kết quả kiểm tra sau triển khai

Sau giai đoạn ổn định, nhóm review thu thập:

- Change request và quyết định phê duyệt.
- Cấu hình API gateway và danh sách token.
- Kết quả kiểm thử xác thực và phân quyền.
- Log API, cảnh báo và hồ sơ xử lý.
- Ticket hỗ trợ và lỗi tích hợp.
- Danh sách đối tác và người phụ trách.

Kết quả minh họa:

| Tiêu chí | Kết quả | Nhận định |
|---|---|---|
| Token riêng cho từng đối tác | Đạt | Có danh sách token và owner |
| Phân quyền theo đối tác | Đạt một phần | Một endpoint tra cứu chưa kiểm tra quyền sở hữu đơn hàng ở một nhánh xử lý |
| Rate limiting | Đạt | Đã cấu hình và thử nghiệm ngưỡng |
| Log API | Đạt một phần | Log thành công có đầy đủ; một số lỗi xác thực chưa được gửi |
| Cảnh báo | Chưa đạt | Cảnh báo token bị từ chối liên tục chưa được chuyển đúng nhóm trực |
| Thu hồi token | Đạt | Quy trình đã được thử nghiệm với một đối tác |
| Kiểm thử bảo mật | Đạt có điều kiện | Cần kiểm thử lại endpoint sau khi sửa phân quyền |

### 15.3. Đánh giá rủi ro

Endpoint chưa kiểm tra quyền sở hữu đơn hàng có thể cho phép đối tác truy cập hoặc thay đổi dữ liệu ngoài phạm vi được phép. Đây là gap trọng yếu liên quan đến tính bảo mật và toàn vẹn dữ liệu. Việc thiếu log lỗi xác thực và cảnh báo làm giảm khả năng phát hiện hành vi thử token.

Risk owner cần đánh giá lại likelihood và impact, xem xét số lượng endpoint và dữ liệu bị ảnh hưởng, đồng thời xác định có dấu hiệu truy cập trái phép hay không. Nếu chưa đủ bằng chứng, cần điều tra theo quy trình phù hợp.

### 15.4. Hành động và quyết định

1. Tạm vô hiệu hóa endpoint có lỗi phân quyền hoặc giới hạn chức năng liên quan cho đến khi sửa xong.
2. Sửa kiểm tra quyền sở hữu đơn hàng và kiểm thử cả trường hợp truy cập hợp lệ, không hợp lệ.
3. Bổ sung log lỗi xác thực và kiểm tra tính đầy đủ của dữ liệu gửi về hệ thống giám sát.
4. Điều chỉnh cảnh báo, xác định nhóm trực và kiểm thử quy trình chuyển cấp.
5. Kiểm tra token, thu hồi token không còn cần thiết và xác nhận owner từng đối tác.
6. Chỉ mở lại endpoint sau khi có bằng chứng kiểm thử và phê duyệt của người có thẩm quyền.

Review có thể kết luận “Partially successful” cho đến khi các gap trọng yếu được xác minh. Change record giữ trạng thái theo dõi; risk register được cập nhật; các hành động có owner và ngày đến hạn. Ví dụ này cho thấy kiểm tra sau triển khai có thể phát hiện một sai lệch không xuất hiện trong kiểm thử ban đầu.

## 16. Đo lường kết quả và chỉ số theo dõi

Chỉ số cần phản ánh cả mục tiêu thay đổi và chất lượng kiểm soát. Tùy thay đổi, có thể theo dõi:

### 16.1. Chỉ số tiến độ và phạm vi

- Tỷ lệ sản phẩm bàn giao đạt tiêu chí.
- Số sai lệch so với baseline chưa được phê duyệt.
- Số điều kiện phát hành còn mở.
- Số lỗi trọng yếu sau triển khai.
- Số action review quá hạn.

### 16.2. Chỉ số bảo mật và kiểm soát

- Tỷ lệ tài khoản hoặc tài sản mới nằm trong phạm vi kiểm soát.
- Tỷ lệ log được thu thập từ các nguồn đã xác định.
- Số ngoại lệ quyền truy cập và thời gian tồn tại.
- Số cảnh báo không được xử lý trong thời gian mục tiêu.
- Số lỗ hổng trọng yếu chưa khắc phục.
- Tỷ lệ kiểm soát được xác minh bằng evidence.

### 16.3. Chỉ số vận hành và nghiệp vụ

- Tính sẵn sàng, thời gian phản hồi và tỷ lệ lỗi.
- Số giao dịch thất bại hoặc xử lý sai.
- Số yêu cầu hỗ trợ và khiếu nại.
- Thời gian khôi phục và kết quả kiểm thử backup/DR.
- Mức sử dụng chức năng và lợi ích đạt được.

Không nên đặt quá nhiều chỉ số nếu không có người sử dụng kết quả. Mỗi chỉ số cần có định nghĩa, nguồn dữ liệu, tần suất, ngưỡng, owner và hành động khi vượt ngưỡng. Tránh chỉ số dễ bị tối ưu sai, chẳng hạn giảm số cảnh báo bằng cách tăng ngưỡng đến mức bỏ sót sự kiện.

## 17. Bài học kinh nghiệm và cải tiến quy trình

Post-change review cần tạo ra bài học có thể áp dụng cho các thay đổi tiếp theo. Có thể xem xét:

- Yêu cầu và phạm vi ban đầu có rõ và đầy đủ không?
- Đánh giá tác động có nhận diện đúng phụ thuộc và rủi ro không?
- Người có chuyên môn phù hợp đã tham gia đúng thời điểm chưa?
- Điều kiện phê duyệt có cụ thể và kiểm chứng được không?
- Kế hoạch kiểm thử có bao phủ tình huống lỗi và quyền truy cập ngoài dự kiến không?
- Rollback và hỗ trợ vận hành có sẵn sàng không?
- Có thiếu nguồn lực, kỹ năng hoặc trách nhiệm không?
- Những cảnh báo hoặc phát hiện nào đã xuất hiện nhưng chưa được xử lý?
- Thay đổi nào có thể chuẩn hóa thành mẫu hoặc kiểm soát dùng chung?

Bài học cần chuyển thành hành động cải tiến, không chỉ ghi vào biên bản. Ví dụ, nếu nhiều thay đổi bỏ sót tài khoản dịch vụ, cần cập nhật mẫu change assessment và checklist kiến trúc; nếu cảnh báo không có người nhận, cần sửa ma trận trực và kiểm thử chuyển cấp.

Không nên biến review thành hoạt động tìm lỗi cá nhân. Tập trung vào thiết kế quy trình, điều kiện, thông tin, phụ thuộc và quyết định giúp giảm khả năng tái diễn.

## 18. Quản lý hành động sau review

Mỗi hành động cần ghi:

| Trường | Nội dung |
|---|---|
| Action ID | Mã duy nhất |
| Finding | Vấn đề hoặc cơ hội cải tiến |
| Related risk/control | Risk và control liên quan |
| Action description | Việc cần làm và kết quả mong đợi |
| Owner | Người chịu trách nhiệm |
| Priority | Mức ưu tiên theo rủi ro |
| Due date | Thời hạn |
| Dependencies | Phụ thuộc và điều kiện |
| Acceptance criteria | Tiêu chí đóng có thể kiểm chứng |
| Evidence | Bằng chứng cần lưu |
| Status | Planned, In progress, Blocked, Implemented, Verified hoặc Closed |
| Escalation | Điều kiện và cấp chuyển báo cáo |

Chỉ đánh dấu Verified khi bằng chứng đã được người phù hợp kiểm tra. Implemented có nghĩa công việc đã triển khai nhưng chưa nhất thiết chứng minh hiệu lực. Nếu action quá hạn, cần đánh giá rủi ro trong thời gian chờ, biện pháp tạm thời và quyết định gia hạn đúng thẩm quyền.

## 19. Bằng chứng và hồ sơ cần lưu

Hồ sơ post-change review thường gồm:

- Change request và baseline được duyệt.
- Biên bản phê duyệt, điều kiện và ngoại lệ.
- Kế hoạch triển khai, kết quả triển khai và phiên bản thực tế.
- Kết quả kiểm thử chức năng, bảo mật, tích hợp và vận hành.
- Cấu hình, log, cảnh báo và báo cáo giám sát.
- Incident record, lỗi và phản hồi người dùng.
- Đánh giá control, risk assessment và residual risk.
- Danh sách gap, action, owner, thời hạn và bằng chứng đóng.
- Tài liệu kiến trúc, data flow, runbook và danh mục tài sản cập nhật.
- Kết luận review, người phê duyệt và bài học kinh nghiệm.

Mỗi bằng chứng cần có nguồn, thời điểm, phạm vi, phiên bản và người xác nhận. Tài liệu có thông tin nhạy cảm phải được lưu và chia sẻ theo quy tắc phân loại dữ liệu. Không nên đưa mật khẩu, khóa bí mật hoặc dữ liệu cá nhân không cần thiết vào biên bản.

## 20. Vai trò và trách nhiệm

- **Change manager:** điều phối review, bảo đảm hồ sơ và trạng thái thay đổi được cập nhật.
- **Project manager:** cung cấp baseline, tiến độ, chi phí, phụ thuộc và kết quả bàn giao.
- **Product owner/business owner:** xác nhận mục tiêu, chức năng, mức chấp nhận và kết quả nghiệp vụ.
- **Risk owner:** đánh giá risk scenario, residual risk và quyết định xử lý trong thẩm quyền.
- **Control owner:** xác nhận thiết kế, triển khai, vận hành và bằng chứng kiểm soát.
- **Security reviewer:** đánh giá cấu hình, mối đe dọa, kiểm thử và kiểm soát an toàn thông tin.
- **Operations owner:** xác nhận giám sát, hỗ trợ, năng lực, sao lưu và khôi phục.
- **Data owner:** xác nhận phân loại, quyền truy cập, luồng dữ liệu và lưu giữ.
- **Vendor manager:** xác minh trách nhiệm và evidence của nhà cung cấp.
- **Legal/Compliance:** xem xét nghĩa vụ và điều kiện hợp đồng liên quan.
- **Change authority:** quyết định tiếp tục, rollback, remediation hoặc chấp nhận rủi ro theo thẩm quyền.
- **Internal audit hoặc chức năng assurance độc lập:** có thể đánh giá độc lập quy trình và bằng chứng theo phạm vi được giao.

Người thực hiện thay đổi có thể cung cấp bằng chứng nhưng với thay đổi trọng yếu nên có người rà soát độc lập phù hợp. Cần tránh để một người vừa triển khai, tự xác nhận mọi tiêu chí và tự chấp nhận rủi ro vượt thẩm quyền.

## 21. Mẫu post-change review

YAML dưới đây minh họa hồ sơ review cho thay đổi API đối tác. Các mã, ngày và giá trị chỉ phục vụ học tập.

~~~yaml
post_change_review_id: PCR-EXAMPLE-01
change_id: CHG-PARTNER-API-01
title: Rà soát sau triển khai API đối tác
review_date: 2026-12-03
review_owner: Change manager
change_owner: Chủ sở hữu sản phẩm
scope:
  systems:
    - API gateway
    - Dịch vụ đơn hàng
  environments:
    - Production
  users:
    - Đối tác được phê duyệt
baseline_reference: Change request đã được phê duyệt
deployed_version: release-2026.12
review_period:
  start: 2026-11-20
  end: 2026-12-03

approval_conditions:
  - Mỗi đối tác có token riêng
  - Phân quyền theo phạm vi đơn hàng
  - Log API được gửi về hệ thống giám sát
  - Có quy trình thu hồi token

assessment:
  scope_delivery: Achieved
  business_outcome: Achieved
  security_controls: Partially achieved
  operations: Achieved with actions
  compliance: Reviewed
  evidence_quality: Sufficient with limitations

findings:
  - finding_id: PCR-F-01
    description: Một endpoint chưa kiểm tra quyền sở hữu đơn hàng
    severity: High
    related_risk: RSK-PARTNER-API-01
    related_control: CTL-API-AUTHZ-02
    status: Open
  - finding_id: PCR-F-02
    description: Một số lỗi xác thực chưa được gửi vào hệ thống giám sát
    severity: Medium
    related_risk: RSK-API-MONITORING-01
    related_control: CTL-LOG-API-01
    status: Open

actions:
  - action_id: PCR-A-01
    description: Sửa kiểm tra quyền sở hữu đơn hàng và kiểm thử lại
    owner: Nhóm phát triển API
    due_date: 2026-12-08
    status: In progress
    acceptance_criteria:
      - Truy cập ngoài phạm vi bị từ chối
      - Kiểm thử dương và âm đạt yêu cầu
    evidence:
      - Kết quả kiểm thử API
      - Phê duyệt phát hành bản sửa
  - action_id: PCR-A-02
    description: Bổ sung log lỗi xác thực và kiểm thử cảnh báo
    owner: Nhóm nền tảng và SOC
    due_date: 2026-12-10
    status: Planned
    acceptance_criteria:
      - Sự kiện lỗi được gửi đầy đủ
      - Cảnh báo đến đúng nhóm trực
    evidence:
      - Log mẫu
      - Kết quả kiểm thử cảnh báo

risk_assessment:
  current_rating: Pending reassessment
  residual_risk: Pending risk owner review
  acceptance_status: Not approved
  risk_owner: Chủ sở hữu dịch vụ đơn hàng

review_conclusion: Partially successful
decision:
  status: Continue with restrictions
  conditions:
    - Endpoint bị ảnh hưởng được giới hạn cho đến khi xác minh bản sửa
    - Risk owner xem xét residual risk trước khi mở lại đầy đủ
  approver: Change authority theo ma trận phân quyền

lessons_learned:
  - Bổ sung kiểm thử quyền sở hữu đối tượng cho mọi endpoint
  - Kiểm thử tính đầy đủ của log lỗi trước phát hành

next_review_date: 2026-12-12
closure_criteria:
  - Các finding trọng yếu đã được xác minh
  - Residual risk được đánh giá và xử lý theo thẩm quyền
  - Hồ sơ vận hành và bằng chứng được cập nhật
~~~

Trong hồ sơ thực tế, phải dùng mã change, phiên bản, bằng chứng và kết luận đã xác minh. Các giá trị minh họa không được xem là phê duyệt hoặc kết quả thực tế.

## 22. Sai lầm thường gặp khi thực hiện post-change review

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ kiểm tra dịch vụ có khởi động hay không | Bỏ sót lỗi nghiệp vụ, bảo mật và vận hành | Dùng tiêu chí đa chiều đã xác định |
| Review quá sớm rồi kết luận hiệu lực | Chưa có đủ dữ liệu vận hành | Tách immediate verification và follow-up review |
| Chỉ dựa vào lời xác nhận của người triển khai | Thiếu bằng chứng độc lập | Kiểm tra cấu hình, log, ticket và mẫu hoạt động |
| Không so sánh với baseline | Sai lệch ngoài phạm vi không được phát hiện | Đối chiếu phiên bản và phạm vi được duyệt |
| Bỏ qua điều kiện phê duyệt | Điều kiện trọng yếu có thể chưa hoàn thành | Lập danh sách điều kiện và người xác minh |
| Coi Implemented là Verified | Đóng action khi chưa có bằng chứng đạt | Tách trạng thái triển khai và xác minh |
| Không đánh giá residual risk | Rủi ro mới hoặc gap còn lại không được quản lý | Risk owner đánh giá lại dựa trên evidence |
| Không xem sự cố và cảnh báo | Bỏ qua tác động ngoài dự kiến | Rà soát incident, log và phản hồi người dùng |
| Đóng review dù action trọng yếu còn mở | Mất khả năng theo dõi và chuyển cấp | Giữ trạng thái mở hoặc đạt có điều kiện |
| Không cập nhật tài liệu và risk register | Hồ sơ quản trị không phản ánh thực tế | Cập nhật các nguồn dữ liệu liên quan |
| Không ghi bài học | Vấn đề lặp lại ở thay đổi tiếp theo | Chuyển bài học thành hành động cải tiến quy trình |
| Để người triển khai tự phê duyệt mọi kết quả | Thiếu kiểm tra độc lập và xung đột trách nhiệm | Xác định reviewer và approver theo mức rủi ro |

## 23. Bài tập thực hành

Một tổ chức chuyển hệ thống quản lý tài liệu nội bộ sang nền tảng cloud mới. Thay đổi đã được phê duyệt với các điều kiện: MFA cho tài khoản quản trị, mã hóa dữ liệu, log truy cập được gửi về SIEM, sao lưu hằng ngày và kiểm thử khôi phục trước khi đóng dự án.

Sau ba tuần vận hành, nhóm review ghi nhận:

- Người dùng truy cập được hệ thống và phần lớn chức năng hoạt động bình thường.
- MFA đã bật cho quản trị viên nội bộ nhưng tài khoản hỗ trợ của vendor chưa nằm trong chính sách.
- Báo cáo cấu hình cho thấy mã hóa được bật ở kho dữ liệu chính; chưa có bằng chứng cho bản xuất tạm thời.
- Log đăng nhập được gửi về SIEM nhưng log tải tài liệu chưa đầy đủ.
- Sao lưu hằng ngày đã chạy; chưa có biên bản kiểm thử khôi phục.
- Một số người dùng phản ánh quyền chia sẻ liên kết rộng hơn dự kiến.

Hãy thực hiện:

1. Xác định phạm vi và tiêu chí review dựa trên các điều kiện phê duyệt.
2. Phân biệt kết quả triển khai ban đầu với hiệu lực vận hành đã được chứng minh.
3. Đánh giá từng phát hiện về bảo mật, dữ liệu và vận hành.
4. Xác định risk scenario, control gap và residual risk.
5. Đề xuất biện pháp tạm thời cho tài khoản vendor, log tải tài liệu và quyền chia sẻ.
6. Lập action với owner, thời hạn, tiêu chí đóng và bằng chứng.
7. Đưa ra kết luận review và quyết định tiếp tục, hạn chế hay rollback.
8. Xác định lịch follow-up và điều kiện đóng review.

**Gợi ý phân tích:** Hệ thống hoạt động không đồng nghĩa mọi điều kiện đã đạt. MFA chưa bao phủ tài khoản vendor; mã hóa kho chính chưa chứng minh bản xuất tạm thời được bảo vệ; log tải tài liệu chưa đầy đủ làm giảm khả năng phát hiện; sao lưu chưa được kiểm thử khôi phục; quyền chia sẻ rộng hơn dự kiến có thể tạo rủi ro lộ dữ liệu. Có thể tạm giới hạn hoặc thu hồi tài khoản vendor không cần thiết, hạn chế chia sẻ liên kết, bật log tải tài liệu và thực hiện kiểm thử khôi phục. Control owner cần cung cấp cấu hình, log và biên bản; risk owner đánh giá residual risk và trình quyết định theo thẩm quyền. Review có thể kết luận đạt một phần hoặc chưa đủ cơ sở, với follow-up sau khi các điều kiện trọng yếu được xác minh.

## 24. Checklist trước khi đóng post-change review

- [ ] Change request, baseline và phiên bản triển khai được xác nhận.
- [ ] Phạm vi thực tế được so sánh với phạm vi đã phê duyệt.
- [ ] Mục tiêu nghiệp vụ và tiêu chí nghiệm thu được đánh giá.
- [ ] Các điều kiện phê duyệt và ngoại lệ được kiểm tra.
- [ ] Thiết kế, triển khai và vận hành của control được phân biệt.
- [ ] Bằng chứng có nguồn, thời điểm, phạm vi và người xác nhận.
- [ ] Sự cố, lỗi, cảnh báo và tác động ngoài dự kiến được xem xét.
- [ ] Tài sản, dữ liệu, quyền truy cập và phụ thuộc được cập nhật.
- [ ] Residual risk được đánh giá và chấp nhận đúng thẩm quyền nếu cần.
- [ ] Rollback, remediation hoặc containment được quyết định khi cần.
- [ ] Mỗi action có owner, thời hạn, ưu tiên và tiêu chí đóng.
- [ ] Action trọng yếu chỉ được đóng sau khi có bằng chứng xác minh.
- [ ] Risk register, control library, vendor record và runbook được cập nhật.
- [ ] Bài học được chuyển thành hành động cải tiến.
- [ ] Kết luận, người phê duyệt và lịch follow-up được lưu.

## 25. Kết luận

Post-change review xác định thay đổi đã tạo ra kết quả gì trong thực tế, các điều kiện phê duyệt có được đáp ứng, kiểm soát có hoạt động và rủi ro còn lại có được quản lý hay không. Rà soát cần so sánh với baseline, kiểm tra kết quả nghiệp vụ, bảo mật, vận hành và nghĩa vụ; xem xét sự cố, bằng chứng và tác động ngoài dự kiến; sau đó giao hành động có owner, thời hạn và tiêu chí xác minh. Khi kết quả được liên kết với change record, risk register và control evidence, tổ chức có thể quyết định tiếp tục, khắc phục, giới hạn hoặc rollback trên cơ sở rõ ràng, đồng thời cải thiện chất lượng quản trị thay đổi ở các lần triển khai tiếp theo.
