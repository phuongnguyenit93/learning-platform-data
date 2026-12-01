# Phân biệt cảnh báo khẩn cấp, công việc theo lịch và thông tin tham khảo

Trong vận hành dịch vụ, cùng một tín hiệu có thể tạo ra nhiều loại thông báo khác nhau. Một lần triển khai thành công, một chứng chỉ sắp hết hạn và tỷ lệ lỗi tăng mạnh đều là sự kiện đáng ghi nhận, nhưng không nên được gửi đến người trực theo cùng một cách. Nếu mọi thông báo đều phát chuông, người trực sẽ khó nhận ra tình huống cần xử lý ngay. Nếu mọi việc đều nằm trong bảng theo dõi, sự cố có thể không được chú ý kịp thời.

Thiết kế cảnh báo vận hành có thể hành động bắt đầu bằng việc phân loại đúng mục đích của thông tin. Ba nhóm cần phân biệt là **cảnh báo khẩn cấp**, **công việc theo lịch** và **thông tin tham khảo**. Tiêu chí chính là hành động cần thực hiện, thời hạn thực hiện và hậu quả nếu không hành động đúng hạn. Tên metric, mức log hay việc một hệ thống vừa phát ra event không tự quyết định nhóm thông tin.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích sự khác nhau giữa một sự kiện, một cảnh báo cần phản ứng ngay, một công việc có hạn hoàn thành và một thông báo chỉ nhằm cung cấp ngữ cảnh.
- Chọn kênh gửi phù hợp với thời hạn hành động và mức độ ảnh hưởng tới người dùng.
- Nhận biết khi nào một công việc theo lịch cần được nâng thành cảnh báo khẩn cấp.
- Kiểm tra một cảnh báo có đủ thông tin để người nhận hiểu vấn đề, xác định trách nhiệm và bắt đầu xử lý hay không.

## 1. Phân loại theo hành động cần thực hiện

Một hệ thống giám sát có thể thu thập metric, log, trace và event. Những dữ liệu đó là **tín hiệu quan sát**. Khi một điều kiện được thỏa mãn, hệ thống có thể tạo ra một thông báo. Tuy nhiên, không phải thông báo nào cũng là cảnh báo đánh thức người trực.

Có thể dùng ba khái niệm sau để tránh nhầm lẫn:

- **Sự kiện (event):** ghi nhận điều đã xảy ra, chẳng hạn một lần triển khai hoàn tất, một pod được khởi tạo hoặc một bản sao lưu chạy xong.
- **Cảnh báo (alert):** cho biết một điều kiện vận hành cần người có trách nhiệm phản ứng trong một khoảng thời gian xác định. Cảnh báo tốt chỉ ra triệu chứng, ảnh hưởng và hành động tiếp theo.
- **Thông báo (notification):** chuyển thông tin tới người hoặc hệ thống nhận. Thông báo có thể là cảnh báo khẩn cấp, lời nhắc công việc hoặc tin tham khảo.

Vì vậy, câu hỏi quan trọng không phải là “Hệ thống có phát hiện điều gì không?” mà là “Người nhận cần làm gì, muộn nhất khi nào, và điều gì sẽ xảy ra nếu họ không làm?”.

## 2. Cảnh báo khẩn cấp: cần người phản ứng trong thời hạn ngắn

Cảnh báo khẩn cấp được dùng khi dịch vụ đang bị ảnh hưởng hoặc có nguy cơ rõ ràng sẽ bị ảnh hưởng trước lần kiểm tra vận hành thông thường tiếp theo. Người trực cần can thiệp trong một thời hạn ngắn để giảm thiểu tác động tới người dùng, bảo vệ SLO hoặc ngăn sự cố lan rộng.

Một tín hiệu phù hợp để tạo cảnh báo khẩn cấp thường đáp ứng cả ba điều kiện:

1. **Có tác động hoặc rủi ro gần:** chức năng quan trọng đang lỗi, người dùng không thể hoàn thành tác vụ, hoặc tốc độ tiêu hao ngân sách lỗi cho thấy SLO có thể bị vi phạm trước khi đội ngũ kịp xử lý theo lịch.
2. **Thời gian phản ứng có ý nghĩa:** nếu chờ đến ca làm việc tiếp theo hoặc cuộc họp vận hành kế tiếp, tác động sẽ tăng lên đáng kể.
3. **Có người có thể hành động:** đã xác định đội chịu trách nhiệm và có bước kiểm tra, giảm thiểu hoặc khôi phục được mô tả trong runbook.

Ví dụ: tỷ lệ lỗi của API thanh toán tăng liên tục trong vài phút, số giao dịch thất bại tăng và burn rate của SLO cao. Đây là tình huống cần định tuyến tới đội trực dịch vụ thanh toán. Nội dung cảnh báo nên cho biết endpoint bị ảnh hưởng, khoảng thời gian quan sát, mức lỗi, mức độ ảnh hưởng tới giao dịch, liên kết dashboard và runbook xử lý.

Kênh thường dùng là paging hoặc kênh trực có cơ chế xác nhận và escalation. Chat có thể được dùng để phối hợp sau khi người trực nhận cảnh báo, nhưng một tin nhắn chat không có xác nhận hoặc cơ chế chuyển cấp không nên là đường truyền duy nhất cho sự cố cần phản ứng ngay.

Không nên đánh thức người trực chỉ vì một metric vừa vượt ngưỡng trong một mẫu đo. Cần chọn ngưỡng, khoảng thời gian duy trì và điều kiện kết hợp phù hợp với hành vi dịch vụ. Ưu tiên tín hiệu triệu chứng gắn với trải nghiệm người dùng và SLO, thay vì tạo một cảnh báo riêng cho mọi nguyên nhân kỹ thuật có thể xảy ra.

## 3. Công việc theo lịch: có người phụ trách và hạn hoàn thành

Công việc theo lịch là hoạt động đã biết trước, có thể lập kế hoạch và thường không đòi hỏi phản ứng ngay khi lời nhắc được tạo. Công việc có thể lặp lại theo ngày, tuần, tháng hoặc theo mốc vòng đời của hệ thống.

Ví dụ:

- Gia hạn chứng chỉ TLS trước ngày hết hạn.
- Kiểm tra dung lượng và dự báo tăng trưởng mỗi tuần.
- Thử khôi phục bản sao lưu theo lịch hàng tháng.
- Rà soát quyền truy cập của tài khoản dịch vụ theo quý.
- Thực hiện bảo trì trong cửa sổ thay đổi đã được phê duyệt.

Nhóm này nên được quản lý bằng ticket, lịch vận hành hoặc hệ thống quản lý công việc. Mỗi mục cần có người phụ trách, hạn hoàn thành, tần suất (nếu lặp lại), tiêu chí hoàn tất và hướng dẫn thực hiện. Có thể gửi lời nhắc trước hạn và chuyển cấp khi công việc quá hạn theo chính sách của đội.

Một lời nhắc “chứng chỉ sẽ hết hạn sau 30 ngày” thường là công việc theo lịch: người phụ trách có đủ thời gian để lên kế hoạch gia hạn. Việc gửi thông báo này qua pager lúc nửa đêm sẽ làm gián đoạn người trực mà không tạo thêm giá trị.

Tuy nhiên, công việc theo lịch có thể chuyển thành cảnh báo khẩn cấp khi rủi ro thay đổi. Nếu chứng chỉ sắp hết hạn trong vài giờ, đang được dùng bởi một endpoint quan trọng và không còn đủ thời gian xử lý theo quy trình bình thường, hệ thống cần định tuyến sự việc tới người trực. Tương tự, một lần kiểm thử khôi phục bị bỏ lỡ có thể bắt đầu bằng ticket; nếu sự chậm trễ khiến mục tiêu RPO/RTO không còn được bảo đảm trong một sự cố đang diễn ra, mức phản ứng phải được nâng lên.

Điểm phân biệt là **hạn hoàn thành của công việc** so với **thời hạn cần phản ứng để ngăn tác động**. Một công việc có thể quá hạn mà chưa tạo ra sự cố khẩn cấp; ngược lại, một rủi ro ban đầu được theo dõi theo lịch có thể trở nên khẩn cấp khi thời gian còn lại quá ngắn.

## 4. Thông tin tham khảo: cung cấp ngữ cảnh, không yêu cầu hành động ngay

Thông tin tham khảo giúp đội ngũ hiểu điều gì đang diễn ra, lưu lại dấu vết hoặc theo dõi xu hướng. Khi nhận thông tin, người đọc không cần dừng công việc hiện tại để phản ứng và không có hạn xử lý tức thời.

Ví dụ:

- Triển khai phiên bản mới hoàn tất và các kiểm tra sau triển khai đều đạt.
- Một pod được thay thế trong quá trình tự phục hồi bình thường, không có suy giảm dịch vụ.
- Dung lượng đĩa tăng nhẹ nhưng vẫn nằm trong vùng vận hành an toàn.
- Báo cáo tuần cho thấy p95 latency ổn định và ngân sách lỗi còn đủ.
- Một thay đổi cấu hình đã được ghi nhận để phục vụ điều tra sau này.

Thông tin này phù hợp với dashboard, trang trạng thái, log sự kiện, kênh cập nhật ít gián đoạn hoặc bản tổng hợp định kỳ. Nội dung cần có dấu thời gian, dịch vụ liên quan và liên kết tới dữ liệu chi tiết khi hữu ích. Không nên yêu cầu người nhận xác nhận hoặc phản hồi nếu thực tế không có hành động nào được mong đợi.

Thông tin tham khảo vẫn có giá trị vận hành. Nó hỗ trợ phân tích xu hướng, kiểm toán thay đổi và điều tra sự cố. Giá trị đó không có nghĩa là cần gửi mọi event tới kênh chat của đội trực. Có thể giữ event trong hệ thống quan sát và chỉ đưa những thay đổi đáng chú ý vào bản tổng hợp.

## 5. So sánh ba nhóm

| Tiêu chí | Cảnh báo khẩn cấp | Công việc theo lịch | Thông tin tham khảo |
|---|---|---|---|
| Mục đích | Ngăn hoặc giảm tác động đang xảy ra/sắp xảy ra | Hoàn thành một hoạt động đã lên kế hoạch | Cung cấp ngữ cảnh và dấu vết |
| Hành động mong đợi | Can thiệp, chẩn đoán, giảm thiểu hoặc khôi phục | Thực hiện công việc theo quy trình | Không cần hành động ngay |
| Thời hạn | Ngắn; được xác định theo thời gian chịu đựng của dịch vụ | Có ngày/giờ đến hạn | Không có hạn phản ứng |
| Người nhận | Đội trực hoặc người chịu trách nhiệm xử lý sự cố | Chủ sở hữu công việc/đội vận hành | Người theo dõi, dashboard hoặc kênh tổng hợp |
| Kênh phù hợp | Pager hoặc kênh trực có xác nhận và escalation | Ticket, lịch, lời nhắc và cơ chế theo dõi quá hạn | Dashboard, event log, trang trạng thái, digest |
| Ví dụ | Tỷ lệ lỗi thanh toán tăng mạnh, SLO đang bị đe dọa | Lên lịch gia hạn chứng chỉ còn 30 ngày | Triển khai thành công, không có suy giảm |

Không nên dùng tên mức độ nghiêm trọng để thay thế toàn bộ quyết định phân loại. **Mức độ ảnh hưởng (severity)** mô tả phạm vi và hậu quả của vấn đề; **độ khẩn cấp (urgency)** mô tả còn bao nhiêu thời gian để phản ứng; **mức ưu tiên (priority)** là cách tổ chức kết hợp các yếu tố đó để quyết định thứ tự xử lý. Quy ước P1/P2/P3 hoặc SEV1/SEV2 khác nhau giữa các tổ chức, vì vậy cần định nghĩa rõ trong chính sách nội bộ thay vì mặc định rằng một nhãn luôn có cùng ý nghĩa ở mọi nơi.

## 6. Quy trình quyết định khi thiết kế một thông báo

Khi một rule hoặc event mới được đề xuất, hãy đi lần lượt qua các câu hỏi sau:

1. **Có ảnh hưởng tới người dùng hoặc rủi ro SLO đáng kể không?** Kiểm tra chức năng bị ảnh hưởng, số người dùng/giao dịch liên quan, mức độ suy giảm và tốc độ tiêu hao ngân sách lỗi. Một metric bất thường nhưng không có tác động và không báo trước rủi ro gần có thể chỉ cần theo dõi.
2. **Nếu không có ai can thiệp ngay, tình hình có xấu đi trước lần xử lý theo lịch tiếp theo không?** Nếu có, xem xét cảnh báo khẩn cấp. Nếu không, xác định có cần một công việc được giao hạn hay chỉ cần lưu thông tin.
3. **Có hành động cụ thể và người chịu trách nhiệm không?** Nếu không thể nói người nhận cần kiểm tra hoặc làm gì, rule chưa đủ điều kiện trở thành cảnh báo có thể hành động. Hãy bổ sung runbook, xác định owner hoặc hạ xuống thông tin tham khảo.
4. **Kênh nào phù hợp với thời hạn?** Dùng pager cho phản ứng khẩn cấp; ticket/lịch cho công việc có hạn; dashboard hoặc digest cho thông tin không cần phản ứng ngay.
5. **Điều kiện nào làm thay đổi phân loại?** Xác định trước ngưỡng quá hạn, thời gian còn lại, mức ảnh hưởng hoặc burn rate khiến công việc được nâng cấp. Cũng xác định điều kiện hồi phục để ngừng paging và đóng/cập nhật công việc.

Có thể tóm tắt quyết định như sau:

```text
                 Một tín hiệu hoặc sự kiện
                           |
             Có hành động cần thực hiện không?
                    /                 \
                  Không                Có
                   |                   |
          Lưu làm thông tin       Cần hành động ngay
          tham khảo?              để tránh tác động gần?
                                  /             \
                                Có              Không
                                |                 |
                         Cảnh báo khẩn cấp   Công việc theo lịch
```

Sơ đồ là hướng dẫn phân loại ban đầu. Nếu một sự kiện không cần hành động ngay nhưng vẫn có rủi ro cần xử lý trước một hạn cụ thể, hãy tạo công việc có owner và due date. Nếu không có hành động nào được yêu cầu, lưu sự kiện ở nơi có thể tra cứu thay vì tạo ticket chỉ để có người nhận.

## 7. Ví dụ ở ranh giới giữa các nhóm

| Tình huống | Phân loại ban đầu | Khi nào cần đổi nhóm? |
|---|---|---|
| Chứng chỉ còn hạn 30 ngày | Công việc theo lịch | Nâng thành cảnh báo khẩn cấp khi thời gian còn lại đe dọa tính liên tục của endpoint và không còn đủ thời gian theo quy trình gia hạn bình thường |
| Một lần backup hoàn tất thành công | Thông tin tham khảo hoặc trạng thái trong báo cáo backup | Nếu backup thất bại, tạo công việc khắc phục; nâng cấp khi chuỗi backup bị gián đoạn tới mức đe dọa RPO hoặc đang ảnh hưởng khả năng phục hồi |
| CPU tăng trong một khoảng ngắn nhưng request vẫn bình thường | Thông tin tham khảo/dashboard | Nâng cấp nếu tình trạng kéo dài, làm suy giảm dịch vụ hoặc dự báo tài nguyên cạn trước khi có thể xử lý theo lịch |
| Triển khai phiên bản mới thành công | Thông tin tham khảo | Nếu sau triển khai tỷ lệ lỗi tăng và người dùng không thể hoàn thành tác vụ, phát cảnh báo khẩn cấp |
| Báo cáo rà soát quyền truy cập đến hạn cuối tháng | Công việc theo lịch | Nếu phát hiện thông tin xác thực bị lộ hoặc đang bị lạm dụng, xử lý như sự cố khẩn cấp theo quy trình an ninh |

Các ví dụ cho thấy phân loại phụ thuộc vào trạng thái hiện tại và thời gian còn lại. Không nên gắn cứng một loại thông báo với một metric. Cùng metric dung lượng đĩa có thể là thông tin tham khảo ở mức thấp, công việc theo lịch khi còn đủ thời gian mở rộng dung lượng, hoặc cảnh báo khẩn cấp khi phân vùng chứa dữ liệu quan trọng sắp đầy và dịch vụ có nguy cơ dừng.

## 8. Nội dung tối thiểu của từng loại

Với **cảnh báo khẩn cấp**, người trực cần đọc được ngay:

- Dịch vụ, môi trường và thành phần bị ảnh hưởng.
- Triệu chứng, ngưỡng, khoảng thời gian và thời điểm bắt đầu.
- Ảnh hưởng tới người dùng hoặc SLO; số liệu chứng minh nhận định.
- Đội/ca trực nhận trách nhiệm và mức ưu tiên theo quy ước của tổ chức.
- Hành động đầu tiên, liên kết dashboard và runbook.
- Điều kiện xác nhận đã phục hồi hoặc điều kiện chuyển cấp.

Với **công việc theo lịch**, ticket hoặc mục lịch cần có:

- Mô tả kết quả cần đạt và tiêu chí hoàn tất.
- Owner chịu trách nhiệm, người phối hợp nếu có và ngày đến hạn.
- Chu kỳ lặp lại hoặc thời điểm cần bắt đầu chuẩn bị.
- Hướng dẫn, quyền truy cập và bằng chứng cần lưu sau khi hoàn tất.
- Quy tắc nhắc trước hạn, xử lý quá hạn và nâng cấp khi rủi ro tăng.

Với **thông tin tham khảo**, nên cung cấp:

- Sự kiện hoặc thay đổi đã xảy ra và dấu thời gian.
- Dịch vụ/thành phần liên quan.
- Kết quả hoặc trạng thái quan sát được.
- Liên kết tới dashboard, log hay bản ghi chi tiết nếu cần tra cứu.
- Ghi rõ không yêu cầu phản ứng nếu người nhận không cần làm gì.

## 9. Những lỗi phân loại thường gặp

- **Gửi mọi lần vượt ngưỡng tới pager:** một dao động ngắn hoặc metric ít liên quan tới trải nghiệm người dùng có thể tạo nhiều lần đánh thức. Hãy đánh giá thời gian duy trì, tương quan với triệu chứng dịch vụ và tác động SLO.
- **Đưa mọi việc vào ticket:** sự cố đang làm gián đoạn người dùng cần cơ chế phản ứng ngay; ticket thông thường có thể không được đọc kịp.
- **Dùng chat làm nơi chứa mọi event:** luồng chat quá nhiều sẽ che khuất thông tin quan trọng và khiến người nhận bỏ qua thông báo.
- **Tạo cảnh báo nhưng không có hành động:** người trực không biết phải kiểm tra gì, không có runbook hoặc không có owner. Đây là dấu hiệu rule cần được thiết kế lại.
- **Không nâng cấp khi rủi ro thay đổi:** lời nhắc ban đầu có thể trở nên khẩn cấp khi thời hạn tới gần hoặc tác động tăng. Cần định nghĩa ngưỡng chuyển nhóm và người chịu trách nhiệm theo dõi.
- **Không đóng hoặc cập nhật khi điều kiện đã hết:** cảnh báo vẫn tiếp tục gửi sau khi dịch vụ hồi phục sẽ làm giảm niềm tin vào hệ thống. Cần có điều kiện resolve rõ ràng và cập nhật ticket liên quan.

## 10. Tự kiểm tra trước khi đưa vào vận hành

Trước khi bật một rule hoặc quy trình thông báo, hãy kiểm tra:

- [ ] Đã xác định rõ đây là cảnh báo khẩn cấp, công việc theo lịch hay thông tin tham khảo.
- [ ] Đã nêu được hành động mong đợi và thời hạn hành động.
- [ ] Việc chọn nhóm có xét tới ảnh hưởng người dùng, sức khỏe dịch vụ và SLO.
- [ ] Đã có owner và kênh định tuyến phù hợp.
- [ ] Cảnh báo khẩn cấp có runbook, tín hiệu phục hồi và cơ chế xác nhận/chuyển cấp.
- [ ] Công việc theo lịch có due date, tiêu chí hoàn tất và quy tắc xử lý quá hạn.
- [ ] Thông tin tham khảo không tạo gián đoạn hoặc yêu cầu xác nhận không cần thiết.
- [ ] Đã xác định trường hợp khiến một thông tin được nâng cấp hoặc hạ cấp.

### Bài tập phân loại

Hãy chọn nhóm phù hợp và giải thích lý do cho từng trường hợp:

1. p95 latency tăng trong một phút, nhưng tỷ lệ lỗi và trải nghiệm người dùng chưa thay đổi.
2. Tỷ lệ lỗi của chức năng đăng nhập tăng liên tục, người dùng không thể đăng nhập và burn rate SLO vượt ngưỡng phản ứng.
3. Đội vận hành cần kiểm thử khôi phục backup vào thứ Sáu tuần tới.
4. Một bản triển khai hoàn tất, smoke test đạt và các chỉ số dịch vụ ổn định.
5. Công việc gia hạn chứng chỉ đã quá hạn; chứng chỉ sẽ hết hiệu lực trong thời gian ngắn và endpoint quan trọng có nguy cơ ngừng phục vụ.

**Gợi ý đáp án:** (1) Thông tin tham khảo hoặc theo dõi dashboard; cần thêm bằng chứng trước khi paging. (2) Cảnh báo khẩn cấp vì có tác động người dùng và cần phản ứng nhanh. (3) Công việc theo lịch với owner và hạn hoàn thành. (4) Thông tin tham khảo. (5) Nâng từ công việc theo lịch thành cảnh báo khẩn cấp nếu thời gian còn lại và mức ảnh hưởng khiến quy trình bình thường không còn đủ để ngăn gián đoạn.

## Kết luận

Một chiến lược cảnh báo tốt bảo vệ sự chú ý của người trực. Chỉ gửi cảnh báo khẩn cấp khi cần phản ứng trong thời hạn ngắn; quản lý hoạt động có thể lên kế hoạch bằng ticket và lịch; giữ thông tin không cần hành động ở dashboard, event log hoặc bản tổng hợp. Khi phân loại, luôn xét ảnh hưởng tới người dùng, sức khỏe dịch vụ, SLO, thời gian còn lại và hành động cụ thể. Cách làm này giúp cảnh báo trở thành tín hiệu vận hành có thể hành động thay vì một luồng thông báo gây nhiễu.
