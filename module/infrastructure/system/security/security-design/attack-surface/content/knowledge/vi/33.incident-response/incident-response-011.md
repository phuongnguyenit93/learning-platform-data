# Notify owner

## Bối cảnh

Khi giám sát phát hiện một tài sản bị phơi lộ, cấu hình sai, có dấu hiệu xâm nhập hoặc tạo đường tấn công mới, đội bảo mật cần thông báo cho người có khả năng đánh giá và khắc phục tài sản đó. Nếu cảnh báo chỉ nằm trong hàng đợi của SOC hoặc nhóm bảo mật, rủi ro có thể tiếp tục tồn tại vì nhóm nhận thông tin không có quyền thay đổi hệ thống.

Notify owner là hoạt động xác định đúng chủ sở hữu và gửi thông tin sự cố hoặc phát hiện tới họ qua kênh phù hợp, với mức khẩn cấp, bằng chứng và hành động cần thiết. Chủ sở hữu tài sản thường hiểu mục đích vận hành và có quyền điều phối nhóm kỹ thuật. Trong một số tình huống, cần thông báo thêm cho chủ dịch vụ, chủ dữ liệu, quản trị danh tính, đội cloud, nhà cung cấp hoặc người chỉ huy sự cố.

Thông báo đúng người và đúng thời điểm giúp rút ngắn thời gian xác nhận, giảm phơi lộ và tạo trách nhiệm xử lý rõ ràng. Nội dung phải đủ cụ thể để người nhận hành động, đồng thời bảo vệ dữ liệu nhạy cảm và tránh đưa ra kết luận chưa có bằng chứng. Việc thông báo là một phần của quy trình ứng phó; gửi thông báo không đồng nghĩa sự cố đã được xử lý.

## Kết quả cần đạt

Sau bài học, người học có thể:

- Xác định chủ sở hữu tài sản và các bên liên quan theo loại sự cố.
- Chuẩn bị thông báo có ngữ cảnh, mức độ khẩn cấp, bằng chứng và yêu cầu hành động.
- Chọn kênh liên lạc an toàn, ghi nhận xác nhận và duy trì cập nhật.
- Nâng cấp khi chủ sở hữu không phản hồi hoặc không có quyền xử lý.
- Quản lý trường hợp thiếu chủ sở hữu, nhiều nhóm cùng chịu trách nhiệm hoặc có nhà cung cấp tham gia.

## 1. Ai là owner cần được thông báo?

Từ “owner” có thể chỉ nhiều vai trò khác nhau. Trước khi gửi thông báo, xác định ai chịu trách nhiệm cho quyết định và ai có thể thực hiện thay đổi.

| Vai trò | Trách nhiệm thường gặp | Khi nào cần liên hệ |
|---|---|---|
| Chủ sở hữu tài sản | Chịu trách nhiệm về vòng đời và mức chấp nhận rủi ro của tài sản | Tài sản không có inventory chính xác, bị phơi lộ hoặc cần ngừng dịch vụ |
| Chủ sở hữu dịch vụ | Điều phối vận hành, tính sẵn sàng và thay đổi của dịch vụ | Sự cố ảnh hưởng người dùng, API hoặc quy trình kinh doanh |
| Chủ sở hữu ứng dụng / kỹ thuật | Điều tra mã, cấu hình và triển khai bản sửa | Lỗ hổng ứng dụng, secret lộ, cấu hình sai hoặc hành vi bất thường |
| Chủ sở hữu dữ liệu | Đánh giá loại dữ liệu, phạm vi và nghĩa vụ bảo vệ | Có khả năng truy cập, sửa đổi hoặc rò rỉ dữ liệu |
| Quản trị danh tính / cloud / mạng | Thu hồi quyền, cô lập workload hoặc thay đổi chính sách nền tảng | Tài khoản bị xâm phạm, quyền quá rộng, rule mạng hoặc cấu hình cloud bất thường |
| Incident commander | Điều phối mục tiêu, thứ tự ưu tiên và quyết định ứng phó | Sự cố nghiêm trọng hoặc nhiều nhóm cùng tham gia |
| Nhà cung cấp / đối tác | Điều tra thành phần do họ vận hành theo hợp đồng | Điểm yếu hoặc sự cố nằm trong dịch vụ bên ngoài |

Một cá nhân có thể giữ nhiều vai trò, nhưng không nên giả định điều đó. CMDB, asset inventory, service catalog, hệ thống quản lý cloud và hồ sơ thay đổi là nguồn để tìm owner. Kiểm tra ngày cập nhật và độ tin cậy của thông tin liên hệ trước khi dùng.

## 2. Xác định thời điểm và mức khẩn cấp

Không phải mọi phát hiện đều cần gửi thông báo khẩn cấp. Hãy dựa trên mức độ ảnh hưởng, độ tin cậy, khả năng khai thác, mức phơi lộ và thời gian rủi ro có thể tiếp tục tồn tại.

Thông báo ngay qua kênh trực khi có dấu hiệu xâm nhập đang diễn ra, tài khoản đặc quyền bị chiếm dụng, dữ liệu trọng yếu có nguy cơ bị truy cập, dịch vụ quản trị công khai bất thường hoặc một điểm yếu có thể gây tác động lớn trong thời gian ngắn. Với phát hiện đã xác minh nhưng chưa có dấu hiệu khai thác, dùng quy trình cảnh báo và SLA tương ứng. Với dữ liệu chưa chắc chắn, nêu rõ mức tin cậy và yêu cầu owner hỗ trợ xác minh.

Quy tắc ưu tiên phải được định nghĩa trong playbook. Ví dụ, P1 có thể yêu cầu gọi người trực và gửi thông báo bằng kênh sự cố; P2 yêu cầu xác nhận trong ca làm việc; P3 được giao qua hệ thống ticket với hạn xử lý; P4 có thể nằm trong báo cáo định kỳ. Mốc cụ thể cần khớp với năng lực trực và cam kết nội bộ.

Nếu bằng chứng cho thấy có sự cố đang diễn ra, thông báo cho owner song song với việc kích hoạt quy trình ứng phó. Không chờ hoàn tất toàn bộ phân tích nguyên nhân mới cảnh báo người có thể giúp giảm thiểu. Hãy tách rõ điều đã xác nhận, điều đang nghi ngờ và thông tin còn thiếu.

## 3. Chuẩn bị nội dung thông báo

Một thông báo có thể hành động cần trả lời các câu hỏi: điều gì đã xảy ra, tài sản nào liên quan, vì sao cần quan tâm, owner cần làm gì, khi nào cần phản hồi và nơi xem bằng chứng.

Thông tin nên có:

1. Mã cảnh báo hoặc sự cố và mức ưu tiên hiện tại.
2. Tên tài sản, hostname, resource ID, ứng dụng hoặc dịch vụ bị ảnh hưởng.
3. Thời điểm phát hiện, khoảng thời gian quan sát và nguồn dữ liệu.
4. Mô tả ngắn về điều đã xác nhận, cùng mức độ tin cậy.
5. Tác động tiềm tàng hoặc dấu hiệu ảnh hưởng đã quan sát.
6. Hành động đầu tiên cần owner thực hiện hoặc điều phối.
7. Thời hạn xác nhận và thời điểm cập nhật tiếp theo.
8. Đầu mối của đội bảo mật hoặc incident commander.
9. Liên kết tới ticket hoặc kho bằng chứng có phân quyền.

Đề xuất hành động phải cụ thể. Ví dụ: “xác nhận tiến trình thuộc dịch vụ nào và giới hạn truy cập từ Internet trong khi điều tra” hữu ích hơn “kiểm tra máy chủ”. Nếu cần cô lập hoặc thay đổi có thể ảnh hưởng tính sẵn sàng, hãy nêu rõ rủi ro và người có quyền quyết định. Trong sự cố khẩn cấp, playbook có thể cho phép hành động bảo vệ trước rồi thông báo ngay sau đó.

Không đưa mật khẩu, token, khóa riêng, mã khôi phục, dữ liệu cá nhân không cần thiết hoặc toàn bộ log nhạy cảm vào email hay kênh chat rộng. Dùng kho bằng chứng có kiểm soát truy cập và chia sẻ đúng phạm vi. Không gắn nhãn “đã bị xâm nhập” khi mới chỉ có cảnh báo chưa xác minh.

## 4. Chọn kênh liên lạc

Chọn kênh theo mức khẩn cấp, độ nhạy cảm và khả năng xác nhận người nhận:

- Kênh trực hoặc số điện thoại đã đăng ký cho sự cố P1/P2 cần phản hồi nhanh.
- Hệ thống ticket hoặc incident management để lưu trạng thái, owner, thời hạn và lịch sử.
- Email hoặc chat nội bộ cho thông báo có mức khẩn cấp thấp hơn, theo chính sách phân loại thông tin.
- Kênh nhà cung cấp đã được phê duyệt khi sự cố liên quan dịch vụ bên ngoài.

Với sự cố nhạy cảm, không dùng địa chỉ liên hệ lấy từ một nguồn không xác minh hoặc số điện thoại được cung cấp trong chính thông báo đáng ngờ. Đối chiếu danh bạ nội bộ hoặc quy trình gọi lại đã biết. Nếu nghi ngờ tài khoản email hoặc chat của owner bị chiếm, dùng kênh độc lập theo playbook.

Kênh gửi phải hỗ trợ ghi nhận thời điểm gửi, người nhận, trạng thái giao nhận và phản hồi. Nếu hệ thống ticket không gửi thông báo trực tiếp, cần có bước xác nhận riêng để bảo đảm người nhận thực sự biết về việc được giao.

## 5. Luồng thông báo và xác nhận

Một quy trình chuẩn có thể gồm:

1. **Xác định tài sản:** đối chiếu hostname, resource ID, ứng dụng và môi trường.
2. **Tra cứu owner:** kiểm tra inventory, service catalog và lịch sử thay đổi.
3. **Xác định người nhận:** chọn owner chính, nhóm thực thi và bên liên quan cần thiết.
4. **Đánh giá khẩn cấp:** áp dụng mức ưu tiên và điều kiện kích hoạt thông báo trực tiếp.
5. **Soạn thông báo:** nêu sự kiện, bằng chứng, tác động, yêu cầu và hạn phản hồi.
6. **Gửi và xác nhận:** dùng kênh phù hợp, ghi nhận thời điểm và phản hồi.
7. **Điều phối hành động:** gắn ticket, cập nhật trạng thái và hỗ trợ owner giảm thiểu.
8. **Cập nhật và đóng:** thông báo kết quả, xác minh khắc phục và lưu lịch sử.

```mermaid
flowchart TD
    A[Phát hiện cảnh báo hoặc sự cố] --> B[Xác minh tài sản và mức ưu tiên]
    B --> C[Tra cứu owner và bên liên quan]
    C --> D{Owner và kênh liên hệ hợp lệ?}
    D -- Có --> E[Soạn thông báo có bằng chứng và yêu cầu]
    D -- Không --> F[Tìm owner thay thế và kích hoạt escalation]
    F --> E
    E --> G[Gửi qua kênh phù hợp]
    G --> H{Đã xác nhận tiếp nhận?}
    H -- Không --> I[Nhắc và nâng cấp theo playbook]
    I --> F
    H -- Có --> J[Phối hợp giảm thiểu và điều tra]
    J --> K[Cập nhật owner, xác minh và đóng]
```

## 6. Mẫu thông báo

Mẫu dưới đây dùng cho một phát hiện bảo mật đã được xác minh. Điều chỉnh trường thông tin theo mức phân loại và playbook của tổ chức.

**Tiêu đề:** `[P2] Cần xác nhận và xử lý: dịch vụ quản trị công khai trên <tài sản>`

**Mã:** `<alert/incident ID>`  
**Tài sản:** `<hostname / resource ID / môi trường>`  
**Phát hiện:** `<mô tả ngắn, điều đã xác nhận>`  
**Thời điểm:** `<thời điểm phát hiện và lần xác minh gần nhất>`  
**Bằng chứng:** `<liên kết tới ticket hoặc kho bằng chứng có kiểm soát truy cập>`

**Tác động:** Dịch vụ quản trị hiện có thể truy cập từ `<phạm vi đã xác minh>`. Nếu không được giới hạn, điểm truy cập này có thể làm tăng nguy cơ truy cập trái phép vào `<tài sản hoặc chức năng liên quan>`.

**Đề nghị owner:**

1. Xác nhận dịch vụ và chủ sở hữu kỹ thuật.
2. Kiểm tra thay đổi gần đây và xác minh có hoạt động hợp lệ hay không.
3. Phối hợp giới hạn truy cập hoặc áp dụng biện pháp giảm thiểu đã được phê duyệt.
4. Cập nhật trạng thái và thời gian dự kiến khắc phục trong ticket.

**Hạn xác nhận:** `<thời hạn theo mức ưu tiên>`  
**Đầu mối bảo mật:** `<nhóm / người trực theo danh bạ nội bộ>`  
**Cập nhật tiếp theo:** `<thời điểm dự kiến>`

Nếu thông tin mới cho thấy phát hiện sai hoặc có tác động khác dự kiến, hãy phản hồi trong ticket kèm bằng chứng để nhóm bảo mật cập nhật đánh giá.

## 7. Xử lý khi owner không phản hồi

Không coi việc gửi email hoặc tạo ticket là đã hoàn thành trách nhiệm thông báo. Cần có trạng thái xác nhận. Nếu không nhận phản hồi trong thời hạn:

- Gửi nhắc qua kênh đã đăng ký và kiểm tra trạng thái giao nhận.
- Liên hệ người trực hoặc owner thay thế trong service catalog.
- Nâng cấp tới quản lý dịch vụ hoặc incident commander theo mức ưu tiên.
- Nếu rủi ro đang diễn ra, tiếp tục biện pháp bảo vệ được playbook cho phép trong khi tìm người có quyền quyết định.
- Ghi lại thời điểm, kênh, người liên hệ và kết quả từng lần thử.

Không gửi thông tin nhạy cảm tới danh sách rộng chỉ để tăng khả năng có người trả lời. Mở rộng người nhận theo vai trò và nguyên tắc cần biết. Nếu không tìm được owner, ghi nhận đây là khoảng trống quản trị tài sản và giao một nhóm có trách nhiệm xác định người chịu trách nhiệm cuối cùng.

## 8. Nhiều owner và dịch vụ của nhà cung cấp

Một phát hiện có thể liên quan tới nhiều bên. Ví dụ, ứng dụng do một nhóm phát triển sở hữu nhưng chạy trên cloud do nhóm nền tảng vận hành, còn dữ liệu thuộc một đơn vị kinh doanh. Hãy phân tách trách nhiệm:

- Owner dịch vụ quyết định tác động tới người dùng và lịch thay đổi.
- Nhóm nền tảng thực hiện thay đổi hạ tầng hoặc mạng.
- Nhóm ứng dụng sửa mã và cấu hình.
- Owner dữ liệu đánh giá phạm vi dữ liệu và nghĩa vụ thông báo theo quy trình nội bộ.
- Đội bảo mật duy trì đánh giá rủi ro, bằng chứng và điều phối ứng phó.

Với nhà cung cấp, dùng đầu mối và quy trình hỗ trợ đã được phê duyệt trong hợp đồng. Chỉ chia sẻ thông tin tối thiểu cần thiết, tránh gửi dữ liệu khách hàng hoặc bí mật nội bộ khi chưa có kênh phù hợp. Ghi lại mã ticket nhà cung cấp, thời điểm phản hồi, cam kết xử lý và phụ thuộc của tổ chức.

Nếu có khả năng ảnh hưởng tới dữ liệu cá nhân, nghĩa vụ pháp lý hoặc khách hàng, chuyển thông tin tới các vai trò pháp chế, quyền riêng tư và truyền thông theo playbook. Nhân viên kỹ thuật không tự suy đoán nghĩa vụ hoặc tự gửi thông báo ra bên ngoài khi chưa có người được ủy quyền.

## 9. Cập nhật trong suốt quá trình xử lý

Thông báo ban đầu chỉ là điểm bắt đầu. Owner cần biết khi mức ưu tiên thay đổi, phạm vi ảnh hưởng mở rộng, có bằng chứng mới, biện pháp giảm thiểu thất bại hoặc thời hạn khắc phục thay đổi.

Mỗi bản cập nhật nên nêu:

- Thay đổi kể từ lần cập nhật trước.
- Bằng chứng mới và mức độ tin cậy.
- Trạng thái hiện tại: đang điều tra, đã giảm thiểu, đang khắc phục hay đã xác minh.
- Quyết định hoặc hỗ trợ cần từ owner.
- Thời điểm cập nhật tiếp theo.

Tránh gửi nhiều thông báo không có thông tin mới. Với sự cố kéo dài, thống nhất nhịp cập nhật theo mức độ nghiêm trọng và chỉ định một đầu mối phát ngôn trong nhóm ứng phó. Lưu toàn bộ cập nhật trong hệ thống quản lý sự cố để các ca trực tiếp theo có thể tiếp tục công việc.

## 10. Xác minh kết quả và đóng thông báo

Owner phản hồi “đã xử lý” chưa đủ để đóng phát hiện. Nhóm bảo mật cần kiểm tra bằng chứng phù hợp: quét lại, kiểm tra cấu hình, xác nhận cổng đã đóng, xác nhận token đã thu hồi, xác minh bản vá hoặc xem log sau thay đổi. Nếu phát hiện là sự cố, cần thêm tiêu chí đóng theo quy trình ứng phó như phạm vi đã được xác định, quyền truy cập bị kiểm soát và hoạt động giám sát tăng cường đã được thiết lập.

Khi đóng, gửi cập nhật cho owner và các bên liên quan đã tham gia. Ghi lý do đóng, bằng chứng xác minh, hành động còn lại, ngoại lệ nếu có và người chấp nhận rủi ro. Nếu phát hiện chưa được xử lý hoàn toàn nhưng được chấp nhận có thời hạn, trạng thái phải thể hiện rõ trách nhiệm, biện pháp bù đắp và ngày xem xét lại.

## 11. Chỉ số vận hành

Theo dõi các chỉ số sau để đánh giá chất lượng thông báo:

- Thời gian từ phát hiện đến khi xác định được owner.
- Thời gian từ gửi thông báo đến khi owner xác nhận.
- Tỷ lệ thông báo gửi đúng owner ngay lần đầu.
- Tỷ lệ ticket quá hạn hoặc phải nâng cấp do không phản hồi.
- Tỷ lệ tài sản thiếu owner hoặc có thông tin liên hệ lỗi thời.
- Thời gian từ xác nhận đến khi có biện pháp giảm thiểu.
- Tỷ lệ đóng có bằng chứng xác minh và tỷ lệ tái mở.
- Số trường hợp thông báo sai người hoặc chia sẻ vượt phạm vi cần biết.

Nếu thời gian tìm owner cao, cải thiện inventory và service catalog. Nếu owner thường xuyên không xác nhận, rà soát danh bạ trực, quy trình bàn giao và trách nhiệm quản lý. Nếu thông báo bị trả lại vì thiếu ngữ cảnh, chuẩn hóa mẫu và bổ sung dữ liệu tự động trước khi gửi.

## 12. Sai lầm thường gặp

**Chỉ gửi tới địa chỉ email trong inventory.** Địa chỉ có thể cũ hoặc không phải kênh trực. Cần xác nhận vai trò, kênh dự phòng và trạng thái giao nhận.

**Gửi cảnh báo mà không có yêu cầu cụ thể.** Owner không biết cần làm gì hoặc khi nào phản hồi. Nêu hành động đầu tiên, thời hạn và người điều phối.

**Chia sẻ quá nhiều dữ liệu.** Log hoặc thông tin xác thực có thể bị lộ qua kênh chat rộng. Chia sẻ liên kết tới kho bằng chứng được phân quyền.

**Chờ đủ kết luận mới thông báo.** Khi rủi ro đang diễn ra, chậm thông báo có thể kéo dài thời gian phơi lộ. Gửi thông tin đã xác nhận và ghi rõ điều chưa chắc chắn.

**Đóng ticket khi owner đã trả lời.** Phản hồi không chứng minh biện pháp đã có hiệu lực. Cần xác minh kỹ thuật và ghi bằng chứng.

## 13. Checklist thông báo owner

- [ ] Tài sản và mức ưu tiên đã được xác minh đủ để thông báo.
- [ ] Owner chính và nhóm thực thi đã được tra cứu từ nguồn đáng tin cậy.
- [ ] Đã xác định người nhận dự phòng và đường nâng cấp.
- [ ] Thông báo nêu điều đã xác nhận, mức độ không chắc chắn và tác động.
- [ ] Có hành động cụ thể, thời hạn phản hồi và đầu mối điều phối.
- [ ] Kênh gửi phù hợp với độ khẩn cấp và mức phân loại thông tin.
- [ ] Bằng chứng nhạy cảm nằm trong kho có kiểm soát truy cập.
- [ ] Đã ghi nhận gửi, giao nhận, xác nhận và các lần nâng cấp.
- [ ] Owner được cập nhật khi phạm vi, mức ưu tiên hoặc trạng thái thay đổi.
- [ ] Đóng thông báo dựa trên bằng chứng xác minh và cập nhật hồ sơ tài sản.

## 14. Bài tập áp dụng

SOC phát hiện một máy chủ cloud có cổng quản trị công khai bất thường. Inventory cho biết owner là một nhóm sản phẩm đã đổi tên; địa chỉ email trong hồ sơ bị trả lại. Máy chủ chạy dịch vụ xử lý dữ liệu khách hàng và thuộc tài khoản cloud do nhóm nền tảng quản lý. Chưa có bằng chứng đăng nhập trái phép, nhưng cấu hình mới xuất hiện sau một lần triển khai.

Hãy xây dựng kế hoạch thông báo:

1. Xác định các nguồn cần kiểm tra để tìm owner hiện tại và người có quyền thay đổi mạng.
2. Phân biệt thông tin đã xác nhận với giả thuyết về thay đổi triển khai.
3. Soạn thông báo P1/P2 phù hợp với bằng chứng và tác động, có hành động đầu tiên rõ ràng.
4. Chọn kênh liên hệ, thời hạn xác nhận và người nhận dự phòng.
5. Nêu cách nâng cấp nếu không có phản hồi và cách phối hợp giảm thiểu.
6. Xác định bằng chứng cần có trước khi đóng và cách sửa inventory để tránh lặp lại.

Không khẳng định máy chủ đã bị xâm nhập khi chưa có bằng chứng. Tuy vậy, owner và nhóm nền tảng cần được thông báo kịp thời về điểm truy cập bất thường để xác minh và giảm phơi lộ.

## Kết luận

Thông báo owner biến một phát hiện bảo mật thành công việc có người chịu trách nhiệm. Xác định đúng vai trò, gửi bằng chứng vừa đủ qua kênh an toàn, nêu rõ hành động và thời hạn, theo dõi xác nhận, rồi nâng cấp khi cần. Cập nhật owner và kết quả xác minh vào hệ thống quản lý tài sản để các cảnh báo tiếp theo được chuyển tới đúng người ngay từ đầu.
