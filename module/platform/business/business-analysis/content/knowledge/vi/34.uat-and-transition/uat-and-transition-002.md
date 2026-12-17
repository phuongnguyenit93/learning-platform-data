# Thống nhất điều kiện bắt đầu, kết thúc UAT và thẩm quyền ký nghiệm thu

Đến ngày dự kiến UAT không đồng nghĩa hệ thống đã đủ điều kiện để người dùng kiểm chứng. Chạy hết danh sách ca cũng chưa chứng minh giải pháp đáp ứng nhu cầu. Một chữ ký càng không thể bù cho việc chưa biết người ký xác nhận phạm vi nào hoặc có quyền quyết định điều gì.

BA cần giúp các bên thống nhất trước ba nội dung: **khi nào đủ căn cứ bắt đầu UAT, cần kết quả và bằng chứng gì để kết luận, ai có thẩm quyền đưa ra kết luận đó**. Thỏa thuận rõ giúp tránh đổi tiêu chí sau khi thấy kết quả hoặc biến một lỗi nghiệp vụ thành “ngoại lệ” chỉ để kịp lịch.

Bài sử dụng mẫu và tình huống giả lập. Các bảng là phương tiện để xây thỏa thuận, không đặt quy trình ký, tỷ lệ đạt, SLA, thời hạn sửa hoặc thẩm quyền chung cho mọi tổ chức.

## 1. Kết quả học tập

Sau bài học, người học có thể:

- Phân biệt điều kiện bắt đầu, điều kiện kết thúc và tiêu chí chấp nhận của từng yêu cầu.
- Viết điều kiện có phạm vi, bằng chứng và trách nhiệm xác nhận.
- Phân biệt dừng thực thi, hoàn tất báo cáo, nghiệm thu nghiệp vụ và cho phép vận hành.
- Xác định người thực hiện, người xác nhận kết quả, người quyết định nghiệm thu và người chấp nhận rủi ro.
- Xử lý ca bị chặn, chưa chạy, lỗi mở và thay đổi trong UAT mà không báo sai tình trạng.
- Chuẩn bị hồ sơ nghiệm thu có thể kiểm tra lại theo đúng phiên bản.
- Ghi rõ phần chưa đủ căn cứ hoặc chưa được chấp thuận.

ISTQB phân biệt điều kiện bắt đầu là tiền đề để tiến hành hoạt động, còn điều kiện kết thúc xác định điều cần đạt để tuyên bố hoạt động hoàn tất; các điều kiện phải phù hợp mục tiêu kiểm thử. Bài áp dụng sự phân biệt đó vào UAT và dùng các mẫu thực hành để làm rõ trách nhiệm. [ISTQB CTFL 4.0.1 — Entry Criteria and Exit Criteria](https://istqb.org/wp-content/uploads/2024/11/ISTQB_CTFL_Syllabus_v4.0.1.pdf#page=49)

## 2. Định nghĩa đúng đối tượng quyết định

### 2.1. UAT kiểm chứng điều gì?

UAT — User Acceptance Testing — tập trung vào việc giải pháp có hỗ trợ nhu cầu và công việc nghiệp vụ trong phạm vi đã xác định hay không. Người dùng hoặc đại diện nghiệp vụ có vai trò quan trọng vì họ biết công việc, dữ kiện và hệ quả.

UAT không thay mọi bằng chứng khác. Một phiên người dùng kiểm tra quy trình không tự chứng minh khả năng tải, khôi phục, an toàn truy cập hoặc mọi tích hợp nếu những nội dung đó chưa được kiểm chứng phù hợp.

Điều này không đòi hỏi mọi kiểm tra phải được làm lại trong UAT. Cần xác định bằng chứng nào được sử dụng từ hoạt động trước, bằng chứng nào cần có trong UAT và giới hạn của từng phần.

### 2.2. Năm khái niệm phải tách

| Khái niệm | Câu hỏi | Ví dụ giả lập |
|---|---|---|
| Tiêu chí chấp nhận của yêu cầu | Hành vi/kết quả nào làm yêu cầu được đáp ứng? | Đủ điều kiện, đúng 20 triệu tới giám đốc |
| Điều kiện bắt đầu UAT | Có đủ căn cứ thực hiện UAT có ý nghĩa chưa? | Có bản dựng, dữ liệu và quyền đúng phạm vi |
| Điều kiện kết thúc UAT | Đã có đủ hoạt động, kết quả và bằng chứng để kết luận theo thỏa thuận chưa? | Phạm vi, lỗi mở, ca chưa kiểm chứng và báo cáo đã được đối chiếu |
| Quyết định nghiệm thu | Người có quyền chấp nhận nội dung nào trong phạm vi nào? | Chấp nhận một bộ chức năng/phiên bản, có điều kiện rõ nếu phù hợp |
| Quyết định đưa vào vận hành | Các điều kiện để sử dụng thực tế đã được đáp ứng và ai cho phép? | Theo cơ chế phát hành/chuyển đổi của tổ chức |

Một tổ chức có thể ghi nhiều quyết định trong một hồ sơ nếu trách nhiệm và phạm vi phù hợp. Không cần tự tạo năm cổng thủ tục độc lập. Nhưng tên gọi trong hồ sơ phải giúp người đọc biết điều gì thực sự đã được xác nhận.

### 2.3. Dừng chạy khác với đã đạt

UAT có thể phải dừng vì môi trường không còn phù hợp, dữ liệu thiếu, thời gian hết hoặc phạm vi thay đổi. Khi đó cần ghi đúng lý do và kết quả đã có.

Không chuyển ca chưa chạy thành đạt. Không đổi điều kiện kết thúc để khớp với kết quả đã biết mà không đánh giá tác động và quyền quyết định.

Nếu có quyết định dừng và chấp nhận rủi ro trong một phạm vi được phép, hồ sơ vẫn phải thể hiện ca chưa thực hiện, điều kiện chưa đạt và nội dung rủi ro. Quyết định đó không biến bằng chứng thiếu thành bằng chứng hệ thống đáp ứng.

## 3. Thống nhất trước khi thực thi

### 3.1. Chốt phạm vi và bộ căn cứ

Cần nhận diện:

- Mục tiêu UAT và nhu cầu nghiệp vụ liên quan.
- Chức năng, quy trình, nhóm người dùng và tích hợp được xét.
- Phần ngoài phạm vi và lý do.
- Phiên bản yêu cầu, quy tắc, To-Be và thiết kế dùng làm căn cứ.
- Bản dựng/cấu hình và môi trường kiểm chứng.
- Bộ dữ liệu, quyền và điều kiện giả lập.
- Danh sách ca, các rủi ro quan trọng và bằng chứng cần thu.
- Người tham gia và loại quyết định sẽ được yêu cầu.

Ngày sửa tài liệu hoặc tên “final” không đủ nhận diện phiên bản. Một ca chạy trên bản dựng cũ chưa tự là bằng chứng cho bản dựng đã sửa.

### 3.2. Mọi điều kiện cần có khả năng kiểm tra

Thay vì ghi “môi trường sẵn sàng”, có thể mô tả:

> Các hành trình trong phạm vi UAT truy cập được trên bản dựng được chỉ định; tài khoản theo vai trò và kết nối cần thiết đã được kiểm tra; những thành phần mô phỏng được ghi rõ cùng giới hạn của kết quả.

Cần bổ sung người phụ trách và bằng chứng thực tế. Không tự điền “sẵn sàng” vì kỹ thuật đã thông báo triển khai.

Một bản ghi điều kiện có thể gồm:

| Trường | Nội dung cần có |
|---|---|
| Mã | Nhận diện điều kiện |
| Phạm vi | Điều kiện áp dụng cho toàn UAT hay một nhóm ca |
| Phát biểu | Điều cần có/đạt, dùng thuật ngữ rõ |
| Bằng chứng | Tài liệu, kết quả kiểm tra hoặc dữ kiện chứng minh |
| Bên cung cấp | Ai chuẩn bị hoặc thực hiện phần việc |
| Bên xác nhận | Ai chịu trách nhiệm kết luận theo phạm vi thực tế |
| Tình trạng | Đạt, chưa đạt, chưa xác minh hoặc không áp dụng có lý do |
| Ảnh hưởng | Ca/quyết định nào bị cản khi chưa đáp ứng |
| Xử lý tiếp | Việc cần làm, người tiếp nhận và bằng chứng đóng |
| Phiên bản/mốc | Bằng chứng còn phù hợp với bộ đang xét không? |

“Không áp dụng” phải có căn cứ phạm vi, không dùng để loại một ca khó sau khi nó thất bại.

### 3.3. Không phải thiếu một điều kiện là khóa mọi công việc

Có thể một nhóm ca độc lập vẫn thực hiện được khi một tích hợp ngoài nhóm đó bị chặn. Cần phân tích phụ thuộc và giới hạn kết luận.

Ví dụ, bản mẫu có thể hỗ trợ làm rõ cách hiểu nhưng chưa đủ bằng chứng UAT tích hợp thật. Một phiên khám phá vẫn có ích, miễn không báo nó là đã thực hiện toàn bộ ca yêu cầu nguồn thật.

Không lấy việc bắt đầu một phần làm bằng chứng toàn bộ phạm vi đã đủ điều kiện.

## 4. Điều kiện bắt đầu UAT

### 4.1. Nhóm điều kiện thực hành

| Nhóm | Nội dung cần xác nhận | Bằng chứng phù hợp |
|---|---|---|
| Căn cứ nghiệp vụ | Nhu cầu, quy tắc, phạm vi và phần còn mở được nhận diện | Bộ phiên bản và nguồn xác nhận |
| Đối tượng kiểm thử | Bản dựng/cấu hình đúng, phần đã thay đổi rõ | Thông tin phiên bản và kết quả kiểm tra phù hợp |
| Chất lượng ban đầu | Các kiểm tra tiền đề cần thiết đã có kết quả; lỗi còn tồn tại được biết | Báo cáo, danh sách lỗi và tác động |
| Môi trường/tích hợp | Có thể thực hiện luồng trong phạm vi hoặc biết rõ phần mô phỏng | Kiểm tra truy cập, kết nối và giới hạn |
| Dữ liệu | Có ca hợp lệ, thiếu, sai và ranh giới phù hợp; quan hệ dữ liệu dùng được | Bộ mẫu và kết quả đối chiếu |
| Quyền | Người tham gia có tài khoản/đối tượng đúng vai trò | Kiểm tra theo hành động và phạm vi |
| Người tham gia | Đại diện nghiệp vụ hiểu nhiệm vụ và biết cách ghi phát hiện | Phân vai và hướng dẫn |
| Kịch bản/tiêu chí | Có kết quả mong đợi có nguồn và cách thu bằng chứng | Ma trận yêu cầu–ca–bằng chứng |
| Quản lý phát hiện | Có nơi ghi lỗi/câu hỏi, người tiếp nhận và cách phân loại | Luồng xử lý và đầu mối thực tế |
| Quyết định | Biết ai kết luận điều kiện và ai quyết định nghiệm thu | Căn cứ phân quyền/quản trị của bối cảnh |

Không phải mọi dự án dùng nguyên bảng. Chọn điều kiện theo mục tiêu và tác động, không tự đặt tỷ lệ kiểm thử trước hoặc ngưỡng lỗi khi chưa được thống nhất.

### 4.2. Kiểm tra tiền đề không phải nghiệm thu thay người dùng

Một lần smoke test có thể cho biết bản dựng mở được và luồng cơ bản không bị hỏng. Nó chưa chứng minh những điều người dùng cần đều đúng.

Ngược lại, nếu biết màn hình không mở hoặc người dùng không có dữ liệu, việc bắt đầu đủ cả lịch UAT có thể chỉ tạo nhiều ca bị chặn. Cần phản ánh tình trạng và xử lý phần cản, không dùng UAT làm nơi phát hiện lại một tiền đề đã biết không có.

### 4.3. Khi điều kiện chưa đạt

Có thể:

- Hoàn tất phần còn thiếu trước khi bắt đầu nhóm ca liên quan.
- Thực hiện phạm vi độc lập có đủ điều kiện, ghi rõ giới hạn.
- Tổ chức phiên làm rõ/mô phỏng với mục đích khác, không coi là ca tích hợp đã đạt.
- Trình một quyết định ngoại lệ khi cơ chế thực tế cho phép, nêu đúng rủi ro và phạm vi.
- Hoãn nếu không có cách kiểm chứng có ý nghĩa.

Không tự biến một điều kiện còn thiếu thành “đã chấp thuận rủi ro”. Cần quyết định thực sự từ đúng phạm vi thẩm quyền; elapsed time hoặc im lặng không tạo quyết định.

## 5. Điều kiện kết thúc UAT

### 5.1. Kết thúc cần dựa vào phạm vi và rủi ro

Một thỏa thuận có thể yêu cầu:

- Các nhu cầu và yêu cầu trong phạm vi được nối tới ca và bằng chứng.
- Các hành trình, nhánh và ranh giới quan trọng đã có kết quả theo cách đã thống nhất.
- Ca chưa chạy, bị chặn hoặc không kết luận được được liệt kê, không tính thành đạt.
- Lỗi có kết quả xử lý hoặc quyết định rõ về phần còn lại.
- Lỗi đã sửa có bằng chứng kiểm tra lại, cùng phạm vi hồi quy phù hợp tác động.
- Các khác biệt giữa bản dựng được kiểm chứng và bản sẽ trình nghiệm thu được giải thích.
- Báo cáo kết quả, dữ liệu minh chứng và giới hạn có thể tìm lại.
- Người có quyền có đủ thông tin để đưa ra quyết định trong phạm vi của mình.

Những điểm này là nhóm nội dung để thỏa thuận. Bài không đặt “đạt 95%”, “không còn lỗi mức 1” hoặc một số ca tối thiểu chung cho mọi UAT. Nếu dùng ngưỡng, phải biết định nghĩa, nguồn và vì sao phù hợp rủi ro.

### 5.2. Tỷ lệ tổng không bù lỗi quy tắc bắt buộc

Một hệ thống chạy đúng nhiều ca nhưng duyệt sai cấp tại đúng 20 triệu vẫn vi phạm quy tắc trong tình huống phê duyệt. Tỷ lệ cao không làm ca đó thành đúng.

Cần nhận diện những kết quả nghiệp vụ bắt buộc phải bảo toàn trong phạm vi được xét. Không gọi một lỗi là nhỏ chỉ vì chỉ một dòng hoặc chỉ một người gặp trong mẫu.

Nếu phải cân nhắc phạm vi nghiệm thu khác, phải làm rõ tính độc lập, kiểm soát và quyền quyết định. Không loại ca thất bại khỏi mẫu số rồi gọi toàn bộ phạm vi ban đầu đã đạt.

### 5.3. Trạng thái ca kiểm thử phải có nghĩa

| Trạng thái gợi ý | Nghĩa |
|---|---|
| Chưa chạy | Chưa thực hiện ca theo bộ căn cứ |
| Bị chặn | Có tiền đề/phụ thuộc làm không thể thực hiện hoặc kết luận |
| Đang thực hiện | Chưa có kết quả hoàn chỉnh |
| Đạt | Đã có bằng chứng kết quả phù hợp tiêu chí trong phạm vi |
| Không đạt | Đã quan sát khác biệt so với tiêu chí có căn cứ |
| Chưa kết luận | Có quan sát nhưng thiếu căn cứ hoặc bằng chứng để xác định |
| Không áp dụng | Không thuộc phạm vi được xác nhận, kèm lý do/quyết định |
| Cần chạy lại | Kết quả cũ chưa bao quát bản sửa hoặc dữ kiện mới |

Tên trong công cụ có thể khác. Cần thống nhất cách đếm và không gộp “chưa kết luận” vào đạt.

Một ca bị chặn không chứng minh chức năng hỏng. Nó cũng không chứng minh chức năng đúng. Báo đúng tình trạng để người quyết định hiểu phần chưa được kiểm chứng.

### 5.4. Lỗi đã sửa khác lỗi đã kiểm chứng đóng

“Nhóm phát triển báo đã sửa” là thông tin về công việc thực hiện. Trước khi dùng để kết luận, cần:

1. Nhận diện bản dựng có sửa.
2. Chạy lại ca từng làm lộ lỗi.
3. Đối chiếu kết quả theo tiêu chí.
4. Xem các hành vi liên quan có bị ảnh hưởng không.
5. Ghi bằng chứng và tình trạng lỗi.

Không cần chạy lại toàn bộ mọi ca nếu thay đổi hẹp đã được phân tích. Cũng không chỉ nhìn một ảnh mới nếu lỗi liên quan nhiều bước hoặc tích hợp.

### 5.5. Rủi ro còn lại phải được mô tả thành nội dung quyết định

Một rủi ro còn lại nên nêu:

- Điều chưa được kiểm chứng hoặc chưa đáp ứng.
- Đối tượng, hành vi và phạm vi chịu ảnh hưởng.
- Hệ quả có thể xảy ra và căn cứ.
- Biện pháp kiểm soát tạm thời nếu có và giới hạn của nó.
- Bên chịu trách nhiệm thực hiện/theo dõi.
- Điều kiện xem xét lại.
- Ai có quyền chấp nhận và họ thực sự quyết định điều gì.

Không tự tạo một biện pháp tạm thời bằng miệng rồi xem nó đủ. Nếu biện pháp dựa vào kiểm tra thủ công, phải biết người thực hiện có thông tin, quyền và khả năng làm công việc đó không.

Chấp nhận rủi ro không đồng nghĩa cho phép thay quy tắc ngoài quyền. Cần biết phần nào được quyết định, phần nào vẫn phải sửa hoặc không được dùng.

## 6. Thẩm quyền ký nghiệm thu

### 6.1. Chữ ký xác nhận điều gì?

Một hồ sơ có thể có nhiều người xác nhận những việc khác nhau:

| Vai trò trong hồ sơ | Nội dung có thể xác nhận | Không tự có nghĩa |
|---|---|---|
| Người thực hiện ca | Đã làm gì, dữ liệu và kết quả quan sát | Có quyền nghiệm thu toàn bộ giải pháp |
| Người điều phối/kiểm thử | Tập hợp, chất lượng hồ sơ và tình trạng thực hiện | Có quyền chấp nhận mọi rủi ro nghiệp vụ |
| BA | Nguồn yêu cầu, cách diễn giải và truy vết trong phạm vi trách nhiệm | Mặc định là người ký cuối |
| Đại diện nghiệp vụ | Mức đáp ứng công việc trong phạm vi đại diện | Có quyền thay mọi quy tắc hoặc chấp nhận ngoài phạm vi |
| Người quyết định nghiệm thu | Chấp nhận nội dung/phiên bản trong phạm vi được giao | Đã cho phép phát hành/vận hành mọi phần |
| Người chấp nhận rủi ro | Rủi ro cụ thể thuộc phạm vi quyền | Có thể hợp thức hóa mọi vi phạm |
| Người phụ trách vận hành/phát hành | Điều kiện chuyển đổi và sử dụng thực tế theo cơ chế | Kết quả UAT tự động được thay bằng quyết định của họ |

Một người có thể giữ nhiều vai trò, và một quyết định có thể ghi nhiều nội dung. Cần ghi đúng phạm vi thay vì nhân số chữ ký cho đủ hình thức.

Không thể suy thẩm quyền từ chức danh chung như BA, tester, Product Owner, trưởng dự án hoặc giám đốc nếu chưa biết cơ chế của tổ chức. Đề bài không xác định ai có quyền ký.

### 6.2. Tìm căn cứ thẩm quyền ở đâu?

Theo bối cảnh, có thể cần đối chiếu:

- Phạm vi quản trị dự án/sản phẩm đã được xác định.
- Phân công chủ nhu cầu, chủ quy trình và chủ quyết định.
- Cơ chế ủy quyền được xác nhận nếu có.
- Quy trình nghiệm thu, phát hành và chuyển đổi đang áp dụng.
- Những thỏa thuận liên quan tới phạm vi công việc.
- Quyền xử lý rủi ro hoặc ngoại lệ của từng loại nội dung.

Đây là việc xác nhận trách nhiệm trong dự án, không phải lời khuyên pháp lý về hiệu lực hợp đồng hay chữ ký. Bài không đặt quy định hoặc tự diễn giải một văn bản chưa được cung cấp.

Nếu chưa tìm được căn cứ, ghi rõ thẩm quyền chưa xác nhận và làm rõ trước khi trình ký quyết định đó. Vẫn có thể tiếp tục chuẩn bị ca, dữ liệu và báo cáo độc lập với câu hỏi này.

### 6.3. Ma trận thẩm quyền theo phạm vi

Mẫu thu thập:

| Quyết định | Phạm vi | Bên chuẩn bị/cung cấp bằng chứng | Người/vai trò có quyền | Căn cứ | Phần chưa rõ |
|---|---|---|---|---|---|
| Đủ điều kiện bắt đầu nhóm ca | Nhóm ca và bản dựng | Cần điền thực tế | Cần xác nhận | Nguồn thực tế | Không tự gán |
| Xác nhận kết quả nghiệp vụ | Quy trình/đối tượng | Cần điền | Cần xác nhận | Nguồn thực tế | Phạm vi đại diện |
| Kết luận kết thúc UAT | Phạm vi đợt | Cần điền | Cần xác nhận | Nguồn thực tế | Điều kiện chưa đạt |
| Chấp nhận lỗi/rủi ro cụ thể | Đúng loại rủi ro và phạm vi | Cần điền | Cần xác nhận | Nguồn thực tế | Quyền ngoại lệ |
| Ký nghiệm thu | Nội dung, phiên bản và giới hạn | Cần điền | Cần xác nhận | Nguồn thực tế | Phần không bao quát |
| Cho phép vận hành | Bản phát hành và điều kiện sử dụng | Cần điền | Cần xác nhận | Nguồn thực tế | Phụ thuộc chuyển đổi |

Mẫu chưa được điền không phải một quyết định đã tồn tại. Cần đủ thông tin để người ký biết họ đang xác nhận gì.

### 6.4. Người dùng xác nhận đúng không tự đại diện toàn bộ nhóm

Một người thử một kịch bản có thể cung cấp bằng chứng có ích. Muốn dùng kết quả cho một nhóm hoặc miền nghiệp vụ lớn hơn, cần biết phạm vi đại diện và dữ liệu đã bao phủ.

Không tự coi một người tham gia đủ quyền đại diện mọi đơn vị. Không yêu cầu chữ ký mọi người theo phản xạ nếu cơ chế thực tế đã xác định người có quyền phù hợp. Cần đúng trách nhiệm và căn cứ.

### 6.5. Vắng phản hồi và ủy quyền

Im lặng không tự là ký nghiệm thu. “Đồng ý trong chat” cũng cần biết đồng ý nội dung gì, ai nói, phạm vi quyền và phiên bản được xem.

Nếu người có quyền vắng, phải dùng cơ chế đại diện/ủy quyền đã được xác nhận, hoặc ghi quyết định đang chờ. Không để người thuận tiện có mặt tự thay quyền chỉ để kết thúc lịch UAT.

Hình thức ghi nhận có thể nhẹ gọn nếu cơ chế tổ chức cho phép, nhưng nội dung và bằng chứng không được mơ hồ.

## 7. Kết thúc, nghiệm thu và cho vận hành: một luồng quyết định rõ nghĩa

```mermaid
flowchart TD
    A["Xác định phạm vi, bộ căn cứ và trách nhiệm"] --> B["Đối chiếu điều kiện bắt đầu"]
    B --> C{"Phạm vi nào đủ điều kiện kiểm chứng?"}
    C -->|"Chưa có"| D["Hoàn tất tiền đề hoặc điều chỉnh phạm vi có căn cứ"]
    D --> B
    C -->|"Có"| E["Thực hiện, ghi ca và phát hiện"]
    E --> F["Sửa/làm rõ; kiểm chứng lại phần ảnh hưởng"]
    F --> G["Đối chiếu điều kiện kết thúc và rủi ro còn lại"]
    G --> H{"Đủ căn cứ cho kết luận nào?"}
    H -->|"Cần thêm"| E
    H -->|"Dừng nhưng chưa đáp ứng đủ"| I["Ghi rõ lý do, thiếu sót và quyết định phù hợp"]
    H -->|"Có hồ sơ quyết định"| J["Trình đúng thẩm quyền nghiệm thu theo phạm vi"]
    I --> J
    J --> K["Ghi nội dung được/chưa được chấp nhận"]
    K --> L["Đối chiếu riêng các điều kiện chuyển đổi và vận hành"]
```

Sơ đồ thể hiện những câu hỏi cần được trả lời; không bắt buộc từng nút là một cuộc họp hoặc một chữ ký. Nếu thẩm quyền và phạm vi đã bao quát nhiều bước, sử dụng đúng cơ chế đó mà không xin lặp lại cùng quyết định.

Dừng vì lý do thực tế phải giữ đúng phần chưa đạt. Nó không tự cho phép bước tới vận hành hoặc ký “đáp ứng toàn bộ”.

## 8. Ví dụ chính: UAT giải pháp phê duyệt chi phí

### 8.1. Quy tắc nghiệp vụ được cho

Tình huống giả lập:

1. **Kiểm tra số tiền là số nguyên dương trước tiên.**
2. Nếu tiền hợp lệ nhưng phiếu thiếu chứng từ, **trả lại bổ sung trước khi chọn cấp duyệt**.
3. Với phiếu hợp lệ và đủ chứng từ:
   - **Dưới 20.000.000 đồng:** trưởng bộ phận duyệt.
   - **Từ 20.000.000 đồng**, bao gồm đúng ngưỡng: giám đốc duyệt.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

Không có danh mục chứng từ, nguồn xác nhận đầy đủ, chính sách quyền màn hình, SLA, mục tiêu, lịch hiệu lực hoặc người có thẩm quyền nghiệm thu được cung cấp. Không tự điền các nội dung này để tuyên bố UAT sẵn sàng.

Phê duyệt phiếu là hành vi nghiệp vụ của giải pháp. Ký nghiệm thu là quyết định chấp nhận giải pháp trong một phạm vi; hai nghĩa này không được gộp.

### 8.2. Phạm vi minh họa

**Giả định bổ sung để luyện tập:** nhóm muốn UAT phần kiểm tra đầu vào, chứng từ, phân cấp và cách diễn giải dữ liệu đo. Bài dùng bộ quy tắc R1, bản dựng ứng viên B1 và bộ ca U1 làm nhãn minh họa; không phải phiên bản của một dự án thật.

Mục tiêu là kiểm chứng:

- Thứ tự và ranh giới nghiệp vụ.
- Kết quả chọn cấp và phân biệt các trạng thái.
- Dữ liệu/bằng chứng cần thiết cho đo lường trong phạm vi.
- Cách xử lý hồ sơ chưa đủ hoặc dữ kiện chưa xác minh.

Nếu muốn mở rộng tới phê duyệt cuối, thanh toán hoặc quyết toán, phải bổ sung nguồn và quy tắc. Kết quả chọn giám đốc không chứng minh một phiếu đã được giám đốc phê duyệt.

### 8.3. Mẫu điều kiện bắt đầu có phạm vi

| Mã | Điều kiện đề xuất cho bài | Bằng chứng cần có | Khi chưa đủ |
|---|---|---|---|
| EN-01 | Bộ quy tắc R1 và phạm vi các ca có nguồn rõ | Quy tắc và ma trận dẫn chiếu | Làm rõ trước ca phụ thuộc |
| EN-02 | Bản dựng/cấu hình B1 được nhận diện | Thông tin triển khai và kiểm tra phù hợp | Không dùng kết quả bản khác thay thế |
| EN-03 | Có dữ liệu đủ, thiếu, không hợp lệ và đúng ngưỡng | Bộ mẫu kiểm tra lại được | Hoàn tất phần dữ liệu hoặc thu hẹp phiên có căn cứ |
| EN-04 | Biết nguồn xác nhận đầy đủ chứng từ cho ca dùng nguồn thật | Bằng chứng khả năng truy xuất/điều kiện thử | Chặn ca liên quan; dữ liệu dựng chỉ chứng minh trong mô phỏng |
| EN-05 | Tài khoản/đối tượng đúng vai trò theo chính sách được xác nhận | Kiểm tra quyền theo phạm vi | Làm rõ quyền; không tự dùng tài khoản rộng cho mọi ca |
| EN-06 | Có cách ghi kết quả, lỗi, ca bị chặn và truy vết | Công cụ/biểu mẫu và đầu mối | Chuẩn bị trước để không mất bằng chứng |
| EN-07 | Có thể quan sát dữ liệu phân công và bắt đầu cho ca thực thi đo lường | Nguồn sự kiện và nghĩa được kiểm tra | Chưa kết luận đo trên dữ liệu thật |
| EN-08 | Biết ai quyết định điều kiện, nghiệm thu và rủi ro | Ma trận thẩm quyền thực tế | Chuẩn bị hồ sơ khác tiếp, làm rõ trước quyết định |

Đây là điều kiện đề xuất để người học xây thỏa thuận. Bài chưa ban hành EN-01 đến EN-08 như chính sách và không xác nhận người cụ thể đã đáp ứng.

Có thể kiểm tra logic ngưỡng bằng bộ dữ liệu dựng rõ trạng thái chứng từ trong khi chưa kết nối nguồn thật. Nhưng phải ghi loại bằng chứng; không dùng kết quả đó để đánh dấu EN-04 đã đạt.

### 8.4. Ca chấp nhận theo quy tắc

| Ca giả lập | Dữ kiện | Kết quả theo nguồn |
|---|---|---|
| AC-01 | 19.999.999 đồng, tiền nguyên dương, đủ chứng từ | Trưởng bộ phận |
| AC-02 | 20.000.000 đồng, tiền nguyên dương, đủ chứng từ | Giám đốc |
| AC-03 | 20.000.001 đồng, tiền nguyên dương, đủ chứng từ | Giám đốc |
| AC-04 | 20 triệu hợp lệ nhưng thiếu chứng từ | Trả bổ sung trước chọn cấp |
| AC-05 | Giá trị tiền 0 | Không đạt kiểm tra tiền đầu tiên; chưa chọn cấp |
| AC-06 | Giá trị tiền âm | Không đạt kiểm tra tiền đầu tiên; chưa chọn cấp |
| AC-07 | Giá trị số không nguyên, chẳng hạn 1,5 | Không đạt số nguyên dương; chưa chọn cấp |

Bảng không định nghĩa câu thông báo, định dạng chuỗi nhập hoặc cơ chế lưu nháp. Khi triển khai cần làm rõ phần đó theo nguồn; không tự thêm danh sách chứng từ, giới hạn dữ liệu hay quyền sửa.

Một ca cần quan sát không chỉ nhãn hiển thị mà cả hành động trong phạm vi. Với AC-04, nếu màn hình nói trả bổ sung nhưng vẫn tạo công việc cấp duyệt thì hành vi chưa đáp ứng quy tắc.

### 8.5. Điều kiện kết thúc đề xuất

Trong phạm vi quy tắc trên, hồ sơ cần thể hiện:

- Các điều kiện tiền, chứng từ và ranh giới không còn kết quả trái nguồn trong phần xin nghiệm thu.
- Từng yêu cầu có ca và bằng chứng; ca chưa thể kiểm chứng được báo riêng.
- Dữ kiện dựng/mô phỏng khác nguồn và kết quả thực tế.
- Lỗi đã sửa được chạy lại đúng ca, cùng phần liên quan theo tác động.
- Nguồn đo lường và giới hạn chưa xác minh không bị trình bày là đã đầy đủ.
- Nội dung xin nghiệm thu, phần chưa xin và trách nhiệm quyết định được ghi rõ.

Không đặt tỷ lệ tổng để cho phép sai cấp tại AC-02. Nếu quy tắc hoặc phạm vi thực sự cần đổi, phải có quyết định phù hợp; không sửa mong đợi chỉ để chuyển ca sang đạt.

### 8.6. Báo cáo 12 ca giả lập

**Kết quả sau đây được dựng để học cách báo cáo, không phải kiểm thử đã chạy.**

Giả định một phạm vi gồm 12 ca, trong đó 10 ca có đủ tiền đề ở phạm vi thử đã mô tả; 2 ca phụ thuộc nguồn/tích hợp chưa đủ điều kiện nên bị chặn. Việc có phần đã chạy không nghĩa toàn bộ điều kiện bắt đầu đã đạt.

| Nhóm ca minh họa | Số ca | Kết quả giả lập | Giới hạn |
|---|---:|---|---|
| Kiểm tra tiền, nhánh chứng từ và ranh giới bằng dữ liệu dựng | 7 | 6 đạt, 1 không đạt tại đúng 20 triệu | Không chứng minh nguồn chứng từ thật đã hoạt động |
| Đối chiếu mẫu và cách diễn giải chỉ số | 2 | 2 đạt | Không chứng minh hệ thống thật ghi đủ sự kiện |
| Phân biệt kết quả chọn cấp với phê duyệt cuối | 1 | 1 đạt trong phạm vi kiểm tra | Không bao phủ toàn bộ vòng đời phê duyệt |
| Nguồn xác nhận chứng từ trong tích hợp thực tế của phạm vi | 1 | Bị chặn | Chưa có tiền đề, chưa có kết quả |
| Nguồn sự kiện thực thi phục vụ đo lường | 1 | Bị chặn | Chưa có bằng chứng dữ liệu vận hành |

Tổng:

- 12 ca trong phạm vi.
- 10 ca đã có kết quả thực thi trong phạm vi thử.
- 9 ca đạt.
- 1 ca không đạt.
- 2 ca bị chặn.

Ba cách diễn đạt khác nhau:

| Chỉ số | Tính | Kết quả |
|---|---|---:|
| Ca có kết quả thực thi / ca trong phạm vi | 10/12 | 83,33% |
| Đạt / ca có kết quả thực thi | 9/10 | 90% |
| Đạt / toàn bộ ca trong phạm vi | 9/12 | 75% |

Cả ba là số mô tả, không phải ngưỡng được bài đặt để ký. Chỉ báo “đạt 90%” sẽ che hai ca bị chặn và tính chất lỗi còn lại.

### 8.7. Quyết định phù hợp với báo cáo trên

Chưa có căn cứ nghiệm thu toàn bộ phạm vi như đáp ứng quy tắc, vì:

- Một ca đúng ngưỡng 20 triệu vẫn chọn sai cấp theo nguồn.
- Hai ca liên quan nguồn thật chưa được kiểm chứng.
- Bằng chứng dữ liệu dựng có phạm vi hẹp hơn tích hợp thực tế.

Việc cần làm:

1. Ghi lỗi ranh giới với dữ kiện, bản dựng và kết quả.
2. Sửa hoặc làm rõ theo đúng nguồn, chạy lại AC-02 và các nhánh liên quan.
3. Hoàn tất tiền đề cho hai ca bị chặn, hoặc trình phạm vi khác có căn cứ và tính độc lập thực sự.
4. Cập nhật báo cáo, phần còn mở và hồ sơ trình đúng người có quyền.
5. Đối chiếu điều kiện chuyển đổi/vận hành riêng trong phạm vi áp dụng.

Hết lịch UAT có thể là lý do dừng phiên chạy và báo cáo phần còn thiếu. Nó không cho phép đổi trạng thái không đạt thành đạt hoặc xóa hai ca bị chặn.

## 9. Khi nào có thể nghiệm thu một phần hoặc có điều kiện?

### 9.1. Cần định nghĩa nội dung được chấp nhận

Nghiệm thu một phần có thể phù hợp nếu:

- Phần đó được nhận diện bằng yêu cầu, phiên bản và phạm vi.
- Kết quả đã có bằng chứng phù hợp.
- Phụ thuộc với phần chưa đáp ứng được làm rõ.
- Cách dùng phần được chấp nhận không tạo hành vi sai hoặc bỏ kiểm soát.
- Người quyết định có quyền cho đúng phạm vi.
- Hồ sơ thể hiện phần không được chấp nhận hoặc chưa xét.

Không dùng “một phần” để chỉ nhận hai dòng ngưỡng mà bỏ kiểm tra tiền/chứng từ trong luồng đang đưa vào sử dụng. Các điều kiện cốt lõi vẫn phải giữ.

### 9.2. Điều kiện phải nói việc gì trước hành động nào

Thay vì:

> “Nghiệm thu có điều kiện, nhóm sửa sau.”

cần mô tả:

- Phần nội dung nào được chấp nhận.
- Phần nào chưa đáp ứng và bằng chứng nào còn thiếu.
- Việc gì phải hoàn tất trước hành động tiếp theo.
- Ai thực hiện và ai xác nhận theo trách nhiệm thực tế.
- Giới hạn sử dụng và cách theo dõi.
- Điều kiện xem xét lại hoặc rút phạm vi nếu không đáp ứng.

Không tự điền thời hạn sửa hoặc tên người ký. Nếu thiếu, ghi đang chờ xác nhận; không coi hồ sơ đã đủ để cho phép hành động phụ thuộc.

### 9.3. Nghiệm thu có điều kiện không viết lại sự thật

Một ca không đạt vẫn phải giữ là không đạt tại thời điểm chạy. Có thể có quyết định khác về cách xử lý phạm vi/rủi ro, nhưng không được sửa lịch sử để ca thành đạt khi chưa chạy lại.

Tương tự, việc đồng ý tiếp tục thử nghiệm không là cho phép vận hành. Một chữ ký không làm nguồn dữ liệu chưa xác minh trở thành đáng tin hoặc tích hợp chưa chạy thành đã kiểm chứng.

### 9.4. Cần gắn điều kiện với khả năng thực hiện

Nếu đề xuất kiểm soát thủ công, phải xác minh dữ liệu, người và quyền thực hiện. Một biện pháp yêu cầu vận hành biết “phiếu nào chọn sai” nhưng hệ thống không giữ cấp đầu có thể không khả thi.

Nếu cần chặn phần chưa đủ điều kiện, phải kiểm chứng việc chặn thực tế, không chỉ ẩn một nút hoặc ghi vào hướng dẫn. Quyết định một phần phải phản ánh tổng hành vi của hệ thống.

## 10. Hồ sơ trình nghiệm thu có thể kiểm tra lại

### 10.1. Bản tóm tắt quyết định

Người có thẩm quyền cần thấy:

1. Nội dung đang xin chấp nhận và lý do.
2. Phạm vi, phiên bản/bản dựng, môi trường và dữ liệu đã kiểm chứng.
3. Bộ điều kiện bắt đầu/kết thúc đã được thống nhất.
4. Kết quả theo yêu cầu, ca và rủi ro, không chỉ một tỷ lệ.
5. Lỗi mở, ca bị chặn/chưa chạy/chưa kết luận và hệ quả.
6. Kết quả sửa, chạy lại và hồi quy liên quan.
7. Phần mô phỏng hoặc bằng chứng không đại diện vận hành.
8. Khuyến nghị, lựa chọn và giới hạn.
9. Điều cần họ quyết định trong phạm vi quyền.
10. Điều kiện của công việc tiếp theo và phần cần bàn giao.

Bản tóm tắt có thể ngắn nếu dẫn tới bằng chứng rõ. Không cần đưa mọi log vào nội dung chính, nhưng các nhận định quan trọng phải kiểm tra lại được.

### 10.2. Mẫu đối chiếu điều kiện kết thúc

| Điều kiện | Căn cứ/tiêu chí | Kết quả | Bằng chứng | Câu hỏi/quyết định còn cần |
|---|---|---|---|---|
| Phạm vi và phiên bản | Bộ đã thống nhất | Cần điền | Tài sản cụ thể | Có thay đổi chưa được bao quát không? |
| Quy tắc nghiệp vụ quan trọng | Nguồn và ca liên quan | Cần điền | Kết quả theo từng ca | Còn kết quả trái nguồn? |
| Độ bao phủ và ca chưa kiểm chứng | Kế hoạch/phạm vi thực tế | Cần điền | Ma trận và trạng thái | Phần thiếu ảnh hưởng gì? |
| Lỗi mở và sửa lỗi | Cơ chế phân loại/xử lý đã xác nhận | Cần điền | Hồ sơ lỗi và chạy lại | Ai có quyền xử lý phần còn lại? |
| Tích hợp/dữ liệu | Điều kiện đúng loại bằng chứng | Cần điền | Bằng chứng theo chặng/nguồn | Mô phỏng hay thực thi? |
| Kết luận và rủi ro | Phạm vi quyết định | Cần điền | Báo cáo và quyết định thực tế | Chưa quyết định điều gì? |

Không dùng một ô “PASS” thay toàn bộ câu hỏi. Khi chưa có bằng chứng, ghi chưa xác minh; khi không đạt, ghi đúng không đạt.

### 10.3. Mẫu nội dung quyết định nghiệm thu

**Mẫu để chuẩn bị, chưa phải quyết định đã được ban hành:**

> Đối tượng: [yêu cầu/phạm vi và phiên bản].  
> Bản dựng/cấu hình được xem xét: [nhận diện].  
> Căn cứ: [bộ điều kiện, tiêu chí, kết quả và bằng chứng].  
> Kết luận trong phạm vi quyền: [chấp nhận/chưa chấp nhận/chấp nhận phần xác định hoặc kết quả khác phù hợp].  
> Nội dung chưa được chấp nhận: [phần và lý do].  
> Điều kiện trước công việc tiếp theo: [việc, trách nhiệm, bên xác nhận, bằng chứng].  
> Rủi ro còn lại và quyết định liên quan: [nội dung cụ thể].  
> Người/vai trò quyết định và căn cứ quyền: [thông tin thực tế].  
> Hình thức, thời điểm và bằng chứng quyết định: [thông tin thực tế].  
> Liên hệ tới chuyển đổi/vận hành: [phạm vi bao quát hoặc quyết định còn cần].

Không tự chọn “chấp nhận” cho mẫu để tài liệu trông hoàn tất. Người có quyền phải quyết định từ hồ sơ thực tế.

### 10.4. Chữ ký trên từng phần nên có nhãn

Có thể có nhãn như:

- “Xác nhận đã thực hiện các ca được liệt kê.”
- “Xác nhận nội dung kết quả phản ánh đúng quan sát trong phạm vi.”
- “Xác nhận kết luận nghiệp vụ thuộc phạm vi được giao.”
- “Quyết định nghiệm thu nội dung được nêu.”
- “Quyết định rủi ro/ngoại lệ được mô tả.”

Không yêu cầu mọi bối cảnh phải dùng đủ nhãn. Mục đích là tránh một danh sách chữ ký không nói mỗi người xác nhận điều gì.

### 10.5. Khi người ký đề nghị đổi điều kiện

Cần làm rõ đó là:

- Làm rõ câu chữ không đổi nghĩa.
- Điều chỉnh phạm vi kiểm chứng.
- Thay đổi tiêu chí chấp nhận.
- Chấp nhận rủi ro cụ thể.
- Quyết định đổi quy tắc nghiệp vụ.

Những việc này có hệ quả khác nhau. Ghi nguồn, quyền và tác động trước khi cập nhật. Không sửa mong đợi ca cũ mà giữ trạng thái đạt như thể tiêu chí không đổi.

## 11. Thay đổi và thực thi theo từng phần

### 11.1. Bản dựng đổi giữa UAT

Khi nhận bản sửa, cần biết:

- Nội dung thay đổi và nguồn/căn cứ.
- Ca hoặc dữ liệu nào chịu ảnh hưởng.
- Kết quả cũ nào vẫn có giá trị trong phạm vi.
- Ca lỗi phải chạy lại.
- Phần hồi quy phù hợp.
- Cách cập nhật báo cáo và lỗi mở.

Không bắt đầu lại toàn bộ một cách máy móc, cũng không coi mọi ca cũ còn đủ chỉ vì bản sửa “nhỏ”. Một từ từ/tên trường có thể làm đổi ranh giới hoặc nghĩa mốc.

### 11.2. Quy tắc đổi trong lúc UAT

Nếu quy tắc thực sự thay, UAT cần bộ căn cứ cập nhật và quyết định phù hợp. Phải giữ:

- Phiên bản cũ đã được dùng cho kết quả nào.
- Phần thay đổi và phạm vi.
- Kết quả nào cần đánh giá lại.
- Tài sản, dữ liệu và ca cần sửa.
- Điều kiện áp dụng và chuyển tiếp nếu liên quan.

Một yêu cầu đang thay đổi không tự là lỗi phần mềm. Cần phân biệt yêu cầu mới, câu hỏi mơ hồ và hành vi trái nguồn đã xác nhận.

Bài không cung cấp thời điểm hiệu lực. Không tự lấy ngày trao đổi hoặc ngày triển khai làm căn cứ áp cho mọi hồ sơ.

### 11.3. UAT trong môi trường thích ứng

Có thể thống nhất điều kiện và quyết định theo một lát có phạm vi rõ, rồi học tiếp ở phần sau. Điều đó không yêu cầu ký một gói tài liệu lớn trước mọi công việc.

Lát được đưa tới quyết định phải có kết quả, phụ thuộc và bằng chứng đủ nghĩa. Không gọi một màn hình nhập đã xong là toàn bộ nghiệp vụ đã nghiệm thu nếu kiểm tra/định tuyến/tích hợp còn thiếu.

Một buổi demo, nhận xét tích cực hoặc nhãn Done phải được hiểu theo cơ chế và nội dung thực tế. Không tự biến chúng thành mọi loại nghiệm thu hoặc quyền sử dụng.

### 11.4. Bàn giao kết quả và phần còn mở

Nghiệm thu cần nối tới chuyển đổi bằng thông tin dùng được:

- Phạm vi và phiên bản đã được chấp nhận.
- Lỗi/rủi ro hoặc giới hạn còn lại, cùng trách nhiệm.
- Bằng chứng và dữ liệu mẫu cần để giải thích kết quả.
- Hướng dẫn hoặc hỗ trợ cần thiết trong phạm vi.
- Điều kiện chưa hoàn tất trước vận hành.
- Đầu mối tiếp nhận câu hỏi và thay đổi.
- Cách xác minh khi kết quả thực tế khác với UAT.

Đóng đợt UAT không tự giải phóng trách nhiệm với vấn đề còn mở. Từng phần phải có nơi tiếp nhận phù hợp.

## 12. Phép đo vận hành không thay tiêu chí nghiệm thu

### 12.1. Tỷ lệ sai cấp lần đầu

Trong ca phê duyệt:

- **Mẫu số:** phiếu tiền nguyên dương, chứng từ đã xác nhận đầy đủ và cấp giao đầu thực tế đã xác minh.
- **Tử số:** các phiếu trong mẫu số có cấp giao đầu khác cấp đúng theo quy tắc.
- Giữ lỗi đầu dù sửa sau.
- Phiếu tiền không hợp lệ hoặc thiếu chứng từ nhưng đã chọn cấp báo riêng là vi phạm điều kiện định tuyến.
- Mẫu số bằng 0 không phải 0% sai.

UAT có thể kiểm tra định nghĩa bằng một tập mẫu. Kết quả đó chưa tự chứng minh môi trường thật giữ đủ lịch sử và cấp đầu. Hai loại bằng chứng phải được phân biệt trong điều kiện bắt đầu/kết thúc tương ứng.

### 12.2. Thời gian chờ

**Chờ hoàn tất = lúc người nhận lần đầu bắt đầu xử lý − lúc phân công lần đầu.**

- Hai mốc đã xác minh: tính khoảng chờ hoàn tất.
- Có mốc giao và xác nhận chưa bắt đầu tại mốc chốt: báo tuổi chờ đang mở.
- Chưa xác minh tình trạng: báo chưa xác định, không gán 0 và không tự coi đang mở.

Người nhận sai cấp bắt đầu vẫn là mốc của người nhận đầu. Ví dụ giả lập: giao đầu 09:00, sai cấp bắt đầu 09:04, giao lại 09:10, đúng cấp bắt đầu 09:18. Chờ người nhận đầu là **4 phút**. Từ giao đầu tới đúng cấp bắt đầu là **18 phút**; từ giao lại tới đúng cấp bắt đầu là **8 phút**. Mỗi phép đo phải có tên và định nghĩa riêng.

Không suy đã phê duyệt xong, đạt SLA hoặc giảm chờ khi dữ kiện chưa cung cấp căn cứ. Kiểm chứng công thức đúng chưa phải bằng chứng giá trị vận hành đã tăng.

### 12.3. Các tỷ lệ phục vụ câu hỏi khác nhau

- Tỷ lệ ca UAT đạt mô tả kết quả kiểm chứng theo bộ ca.
- Tỷ lệ sai cấp mô tả hành vi định tuyến của tập phiếu đủ điều kiện.
- Thời gian chờ mô tả khoảng thời gian giữa các sự kiện được định nghĩa.

Không lấy tỷ lệ ca UAT để thay tỷ lệ giao sai cấp của vận hành, hoặc lấy một khoảng chờ thấp để bù lỗi phê duyệt sai thẩm quyền. Mỗi phép đo có đối tượng, nguồn và giới hạn riêng.

## 13. Các tình huống độc lập dùng để kiểm tra thỏa thuận UAT

### 13.1. Hoàn tiền

Dữ kiện giả lập riêng: đơn hàng **900.000 đồng**, hai khoản hoàn **300.000** và **200.000 đồng**; yêu cầu thứ hai gửi trùng.

Kết quả đúng: tổng hoàn duy nhất **500.000 đồng**, còn **400.000 đồng**. Lần truyền lại không tạo khoản thứ ba.

Điều kiện bắt đầu liên quan cần có dữ liệu và bằng chứng để phân biệt yêu cầu nghiệp vụ với lần truyền. Điều kiện kết thúc không nên chỉ đếm bao nhiêu lần API thành công; phải kiểm chứng kết quả không hoàn trùng.

Nếu một lời giải tính 700.000 đồng vì nhận ba lần, không được dùng tỷ lệ cao của các ca khác để ký rằng ca hoàn tiền đáp ứng quy tắc. Cần sửa và chạy lại đúng ca gửi trùng.

Dữ kiện chưa có cơ chế/khóa kỹ thuật của hoàn tiền. Đặc tả UAT phải làm rõ trong bối cảnh thực tế, không tự lấy khóa giao hàng.

### 13.2. API giao hàng

Dữ kiện giả lập riêng: sự kiện có thể đến sai thứ tự, gửi trùng hoặc thất lạc; đối soát theo **mã vận đơn + mã sự kiện**.

Bộ UAT cần có tình huống tương ứng nếu nằm trong phạm vi. Một luồng thuận lợi theo thứ tự không chứng minh xử lý được sai thứ tự hoặc trùng/thiếu.

Đối soát cặp mã giúp nhận diện sự kiện, không tự xác nhận chuỗi đầy đủ hoặc quy tắc trạng thái cuối. Trong bài này không có dãy số thứ tự, danh mục trạng thái, nguồn truy vấn lại hoặc điều kiện thông báo được cung cấp thêm. Các nội dung đó cần nguồn trước khi viết mong đợi cụ thể.

Nếu chỉ có phản hồi tiếp nhận API, chưa đủ bằng chứng kết quả nghiệp vụ đã hoàn tất. Điều kiện kết thúc và hồ sơ ký phải thể hiện phần đã kiểm chứng và phần còn thiếu.

### 13.3. Fit-Gap và lựa chọn nhà cung cấp

Hai bài riêng:

- Fit-Gap so sánh **hai phương án CRM**.
- Lựa chọn nhà cung cấp dùng **ba hồ sơ độc lập**, loại bên **chưa chứng minh đủ điều kiện trước chấm điểm**.

Nếu UAT bao phủ công cụ đánh giá, cần xác định đúng bộ hồ sơ, tiêu chí và phiên bản. Không đưa ba nhà cung cấp vào làm ba CRM hoặc coi một điểm truyền được là nghiệp vụ đánh giá đúng.

Ca đưa bên chưa chứng minh đủ vào chấm phải được nhận diện là trái nguyên tắc được cho. “Đã đồng ý cho thử” hoặc điểm tốt không làm điều kiện bắt buộc tự đạt.

Bài chưa có chức năng CRM thật, nội dung điều kiện hoặc trọng số cụ thể. Không bịa để làm mẫu nghiệm thu trông đầy đủ.

## 14. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Đến ngày là tự bắt đầu | Nhiều ca không có tiền đề | Đối chiếu điều kiện và giới hạn phạm vi |
| “Môi trường sẵn sàng” không bằng chứng | Không biết bản dựng/quyền/tích hợp thật | Ghi phần kiểm tra và nguồn |
| Đếm bị chặn thành đạt | Che phạm vi chưa được kiểm chứng | Giữ trạng thái riêng |
| Báo 90% không nêu mẫu số | Che ca chưa chạy và lỗi trọng yếu | Báo số kế hoạch, thực thi, đạt, không đạt, bị chặn |
| Tỷ lệ tổng bù sai cấp/hoàn trùng | Chấp nhận hành vi trái quy tắc | Kiểm chứng và xử lý ca bắt buộc |
| Dev nói sửa là đóng lỗi | Chưa có bằng chứng bản sửa đúng | Chạy lại ca và phần liên quan |
| Hết thời gian là UAT đạt | Nhầm dừng với đáp ứng | Ghi lý do, thiếu sót và quyết định thực tế |
| Tester/BA mặc định ký cuối | Sai phạm vi quyền | Xác nhận thẩm quyền theo bối cảnh |
| Ký tham gia thành ký nghiệm thu | Nâng nghĩa bằng chứng | Nhãn rõ từng loại xác nhận |
| PO hoặc chức danh quản lý có mọi quyền | Bỏ phạm vi nghiệp vụ/rủi ro | Ghi đúng trách nhiệm và căn cứ |
| “Có điều kiện” không có việc cụ thể | Điều kiện bị bỏ quên | Ghi trước hành động nào, bằng chứng và người chịu trách nhiệm |
| Sửa tiêu chí sau khi thấy lỗi | Làm lịch sử trông như đã đạt | Quản lý thay đổi và giữ phiên bản |
| UAT ký là tự vận hành | Bỏ điều kiện chuyển đổi | Nêu phạm vi quyết định và phần còn cần |
| Mẫu dữ liệu đúng là coi dữ liệu thật đủ | Đánh đồng logic với nguồn thực thi | Phân biệt loại bằng chứng |
| Im lặng là nghiệm thu | Không có quyết định có căn cứ | Ghi đang chờ và xác nhận đúng trách nhiệm |

## 15. Bài tập tự thực hành

Các bài tự chứa dữ kiện giả lập. Hãy tách đề khỏi phần tự đối chiếu khi làm. Không tự tạo ngưỡng đạt, người có quyền ký, SLA hoặc thời hạn sửa.

### Bài 1. Viết điều kiện bắt đầu có bằng chứng

Một kế hoạch ghi:

> UAT bắt đầu thứ Hai. Môi trường phải ổn, dữ liệu đủ và người dùng sẵn sàng.

Chưa có dữ kiện về bản dựng, quyền, tích hợp, dữ liệu và thẩm quyền xác nhận.

Hãy viết lại ít nhất bốn điều kiện có phạm vi và bằng chứng; nêu bên cần cung cấp loại thông tin nào. Không gán người cụ thể hoặc coi thứ Hai là bằng chứng đã đạt.

### Bài 2. Đọc đúng kết quả UAT

Có 12 ca trong phạm vi:

- 10 ca đã thực hiện và kết luận được.
- 9 ca đạt.
- 1 ca không đạt: tiền đúng 20.000.000 đồng, hợp lệ, đủ chứng từ nhưng chọn trưởng bộ phận.
- 2 ca bị chặn vì nguồn dữ liệu/tích hợp chưa đủ.

Nguồn quy tắc yêu cầu giám đốc từ 20.000.000 đồng cho phiếu đủ điều kiện.

Yêu cầu:

1. Tính ba tỷ lệ như trong bài.
2. Nêu vì sao “90% đạt” chưa đủ hồ sơ ký.
3. Nêu kết luận phù hợp cho toàn bộ phạm vi.
4. Nêu việc tiếp theo trước khi kết luận đáp ứng.
5. Nếu hết lịch UAT, có được chuyển ca không đạt và bị chặn thành đạt không?

### Bài 3. Xác định nghĩa chữ ký

Trong một phiên giả lập:

- Một người dùng ký xác nhận đã chạy hai ca.
- BA ký xác nhận bảng kết quả đã được tổng hợp.
- Quản lý kỹ thuật nói bản sửa đã triển khai.
- Chưa có căn cứ ai được nghiệm thu nghiệp vụ hoặc chấp nhận rủi ro.

Hãy nêu điều từng ghi nhận chứng minh, điều chưa thể suy ra và cách tiếp tục chuẩn bị công việc khi thẩm quyền còn cần làm rõ. Không tự chọn người có chức danh cao nhất làm người ký cuối.

### Bài 4. Nghiệm thu có điều kiện

Một biên bản viết:

> Nghiệm thu có điều kiện toàn bộ. Các lỗi còn lại sửa sau, vận hành tự kiểm tra.

Một lỗi đang mở làm chọn cấp trước khi kiểm tra chứng từ. Chưa có nguồn xác nhận quyền ngoại lệ hoặc khả năng kiểm soát thủ công.

Hãy nêu những phần mơ hồ/trái căn cứ và thông tin cần có trong một quyết định có điều kiện thực sự. Giải thích vì sao không được dùng câu “vận hành tự kiểm tra” để kết luận rủi ro đã được kiểm soát.

### Bài 5. Chỉ số nghiệp vụ khác tỷ lệ ca UAT

Dùng quy tắc tiền/chứng từ/ngưỡng đã cho. Một tập phiếu giả lập gồm:

- 5 phiếu tiền nguyên dương, đủ chứng từ đã xác nhận và cấp giao đầu thực tế đã xác minh.
- Một phiếu trong nhóm sai lần đầu rồi chuyển đúng.
- Một phiếu khác thiếu chứng từ nhưng đã chọn cấp.
- Trong nhóm 5 phiếu, ba phiếu có chờ hoàn tất 4, 6 và 8 phút; một phiếu xác nhận chưa bắt đầu có tuổi chờ 20 phút tại mốc chốt; một phiếu chưa xác minh tình trạng bắt đầu.

Tính tỷ lệ sai cấp lần đầu, trung bình chờ hoàn tất và các nhóm báo riêng. Nêu những điều chưa đủ căn cứ kết luận; giải thích vì sao đây không phải tỷ lệ ca UAT đạt.

### Bài 6. Ba ca độc lập

**Hoàn tiền:** đơn 900.000 đồng, hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng. Kết quả ứng viên cộng 700.000 vì nhận ba lần.

**Giao hàng:** sự kiện sai thứ tự/trùng/thiếu; đối soát bằng mã vận đơn + mã sự kiện. Mọi ca mới chỉ nhận ACK tiếp nhận, chưa có bằng chứng xử lý phía sau.

**Lựa chọn:** Fit-Gap có hai CRM; nhà cung cấp có ba hồ sơ độc lập. Một hồ sơ chưa chứng minh đủ điều kiện được chấm điểm.

Với từng ca, nêu điều kiện/kết quả chưa đáp ứng, bằng chứng cần có và phạm vi kết luận UAT. Không trộn dữ kiện hoặc tự đặt chính sách của ca khác.

### Bài 7. Bản sửa giữa UAT

B1 có lỗi đúng ngưỡng. B2 được báo đã sửa; đồng thời một trường dữ liệu chứng từ bị đổi nghĩa từ xác nhận nghiệp vụ thành có tệp. Người điều phối muốn dùng toàn bộ kết quả B1 và chỉ chụp màn hình 20 triệu trên B2 để kết thúc.

Hãy nêu:

- Các phần cần xem lại theo tác động.
- Ca nào cần chạy lại.
- Vì sao chỉ một ảnh màn hình chưa đủ.
- Cách giữ kết quả cũ và giới hạn.
- Câu hỏi nguồn nào còn cần xác nhận.

## 16. Gợi ý tự đối chiếu

### Bài 1

Các điều kiện có thể gồm:

| Điều kiện | Bằng chứng cần kiểm tra |
|---|---|
| Bộ căn cứ và phạm vi có thể nhận diện | Yêu cầu/quy tắc, phiên bản, phần ngoài phạm vi và câu hỏi mở |
| Bản dựng và môi trường đúng | Nhận diện cấu hình, luồng truy cập và kết quả kiểm tra tiền đề |
| Dữ liệu phù hợp ca | Mẫu hợp lệ/thiếu/sai/ranh giới, nguồn và quan hệ |
| Quyền theo vai trò | Tài khoản và đối tượng thực hiện đúng hành động/phạm vi |
| Tích hợp đủ cho nhóm ca | Kết nối/nguồn, phần thật/mô phỏng và giới hạn |
| Cách ghi phát hiện và trách nhiệm | Công cụ/biểu mẫu, người tiếp nhận và cơ chế quyết định |

Bên nghiệp vụ, kỹ thuật, dữ liệu, kiểm thử và người có trách nhiệm quản trị cần cung cấp/xác nhận đúng nội dung của họ trong bối cảnh thực tế. Bài không có người cụ thể để gán.

Thời điểm dự kiến là kế hoạch. Điều kiện đạt phải có bằng chứng, không suy từ lịch.

### Bài 2

- Có kết quả thực thi / toàn bộ: **10/12 = 83,33%**.
- Đạt / có kết quả thực thi: **9/10 = 90%**.
- Đạt / toàn bộ: **9/12 = 75%**.

Một ca sai đúng ngưỡng vi phạm nguồn; hai ca bị chặn chưa có bằng chứng. Chưa có căn cứ kết luận toàn bộ phạm vi đáp ứng để nghiệm thu theo quy tắc.

Cần sửa/làm rõ, chạy lại ca đúng ngưỡng và phần liên quan, hoàn tất tiền đề hoặc quyết định phạm vi độc lập có căn cứ, rồi cập nhật hồ sơ đúng thẩm quyền.

Hết lịch có thể dẫn tới dừng thực thi và báo cáo phần còn thiếu. Không được thay các trạng thái thành đạt. Không có ngưỡng cho phép bài tự tuyên bố 90% đủ ký.

### Bài 3

| Ghi nhận | Có thể chứng minh | Chưa tự chứng minh |
|---|---|---|
| Người dùng ký hai ca | Họ xác nhận nội dung thực hiện trong hai ca được nêu | Toàn bộ nghiệp vụ hoặc quyền nghiệm thu |
| BA xác nhận tổng hợp | Trách nhiệm với bảng kết quả trong phạm vi | Chấp nhận mọi lỗi/rủi ro hoặc quyền cho vận hành |
| Kỹ thuật báo bản sửa | Có thông tin triển khai, cần nhận diện bằng chứng | Ca đã qua kiểm chứng lại hoặc nhu cầu đã đáp ứng |

Cần xác định căn cứ thẩm quyền và phạm vi quyết định trước khi trình ký nghiệm thu. Vẫn có thể hoàn thiện báo cáo, kiểm tra bản sửa, thu bằng chứng và truy vết những phần độc lập. Không tự chọn chức danh cao nhất thay việc xác nhận quyền.

### Bài 4

Biên bản không nêu phần được chấp nhận, bản dựng, lỗi nào, điều kiện trước hành động nào, ai có quyền hoặc cơ chế kiểm chứng.

Lỗi chọn cấp trước chứng từ trái nguồn đã cho. Không có căn cứ quyền ngoại lệ hoặc kiểm soát thủ công, nên chưa thể dùng câu trên để coi toàn bộ phạm vi đáp ứng hay cho vận hành.

Nếu có một quyết định có điều kiện phù hợp thực tế, phải ghi nội dung, phạm vi, điều kiện, trách nhiệm, bằng chứng, phần chưa chấp nhận và giới hạn. Quyết định đó vẫn không sửa trạng thái lỗi thành đạt hoặc tạo quyền thay quy tắc ngoài phạm vi.

### Bài 5

- Sai cấp lần đầu: **1/5 × 100% = 20%**.
- Sửa đúng sau đó không xóa lỗi đầu.
- Phiếu thiếu chứng từ đã chọn cấp báo riêng là vi phạm điều kiện định tuyến.
- Trung bình chờ hoàn tất: **(4 + 6 + 8)/3 = 6 phút**.
- Báo riêng một phiếu đang mở tuổi chờ 20 phút và một phiếu chưa xác định.
- Không gán 0 hoặc tự xếp phiếu chưa xác minh vào đang mở.

Trung bình chỉ mô tả ba khoảng chờ hoàn tất. Không có SLA, mục tiêu hoặc kết quả duyệt cuối để kết luận đạt SLA, mọi phiếu đã xong hay giá trị đã cải thiện.

Các đơn vị đếm là phiếu và mốc xử lý, không phải ca UAT. Ca UAT có thể dùng tập mẫu đó để kiểm chứng công thức, nhưng hai tỷ lệ phục vụ hai câu hỏi khác nhau.

### Bài 6

**Hoàn tiền:** phải hoàn duy nhất **500.000 đồng**, còn **400.000 đồng**. Kết quả 700.000 đếm lặp khoản thứ hai. Cần sửa và chạy lại ca gửi trùng với bằng chứng khoản nghiệp vụ, không dùng tỷ lệ cao của ca khác để bù. Khóa kỹ thuật chưa được đề cho.

**Giao hàng:** ACK chỉ chứng minh bước tiếp nhận theo hợp đồng, chưa phải xử lý nghiệp vụ cuối. Cần bằng chứng theo chặng và quy tắc trạng thái/đối soát được xác nhận, bao phủ sai thứ tự/trùng/thiếu. Dùng cặp mã vận đơn + mã sự kiện; không tự thêm thứ tự hoặc điều kiện thông báo chưa có trong bài này.

**Lựa chọn:** phải loại bên chưa chứng minh đủ điều kiện trước chấm. Cần nguồn điều kiện/bằng chứng và kết quả xử lý đúng. Giữ hai CRM và ba hồ sơ nhà cung cấp riêng, không để điểm tốt bù điều kiện.

### Bài 7

Cần xem không chỉ ranh giới tiền mà cả điều kiện chứng từ, ánh xạ dữ liệu, điểm gọi, nhánh thiếu/đủ và kết quả liên quan. B2 đổi nghĩa dữ kiện nên kết quả B1 về phần đó chưa tự bao quát.

Chạy lại ca đúng 20 triệu và các ca chịu ảnh hưởng như thiếu chứng từ, tiền không hợp lệ trước chứng từ, cùng ca đủ/không đủ theo nguồn. Phạm vi hồi quy cần dựa vào quan hệ thực tế, không mặc định mọi ca đều phải làm lại.

Một ảnh đúng cấp chưa chứng minh thứ tự, nguồn, hành động phân công hoặc các nhánh khác. Giữ B1 và kết quả lịch sử; B2 có bộ kết quả/căn cứ tương ứng, nêu phần nào còn kế thừa được và lý do.

Có tệp chưa được nguồn xác nhận là tiêu chí đầy đủ. Cần làm rõ nguồn và người chịu trách nhiệm kết luận chứng từ, không tự tạo danh mục.

## 17. Bảng kiểm thỏa thuận UAT và trình nghiệm thu

- Mục tiêu, phạm vi và phần ngoài phạm vi rõ.
- Bộ yêu cầu/quy tắc/bản dựng được nhận diện đúng phiên bản.
- Điều kiện bắt đầu có bằng chứng, người cung cấp và người xác nhận.
- Phần mô phỏng khác kiểm chứng thực thi/tích hợp thật.
- Điều kiện chưa đạt gắn với ca và phạm vi bị cản.
- Tiêu chí chấp nhận giữ đúng nguồn, không sửa để làm đẹp kết quả.
- Ca chưa chạy, bị chặn, chưa kết luận và không đạt được báo riêng.
- Mỗi tỷ lệ có mẫu số và giới hạn.
- Lỗi sửa có chạy lại và bằng chứng đúng bản dựng.
- Rủi ro còn lại là nội dung cụ thể, không phải một câu “sửa sau”.
- Quyền ký/xác nhận/chấp nhận rủi ro có căn cứ theo phạm vi.
- Chữ ký tham gia không bị nâng thành nghiệm thu toàn bộ.
- Nghiệm thu một phần/có điều kiện giữ các phụ thuộc và quy tắc cốt lõi.
- Quyết định cho hoạt động trước không bị hiểu thành cho vận hành mọi phần.
- Điều kiện chuyển đổi, bàn giao và vấn đề mở có đầu mối.
- Không tự đặt người ký, SLA, tỷ lệ đạt hoặc thời hạn chưa được xác nhận.

Thỏa thuận UAT tốt giúp các bên biết đã đủ căn cứ kiểm chứng gì và quyết định gì. Khi kết quả chưa đạt hoặc chưa biết, hồ sơ cần thể hiện đúng điều đó để người có thẩm quyền lựa chọn hành động phù hợp.

## Tài liệu tham khảo

- [ISTQB Certified Tester Foundation Level Syllabus 4.0.1, mục 5.1.3 — Entry Criteria and Exit Criteria](https://istqb.org/wp-content/uploads/2024/11/ISTQB_CTFL_Syllabus_v4.0.1.pdf#page=49): tham chiếu khái niệm điều kiện bắt đầu và kết thúc hoạt động kiểm thử.

Các bảng, phiên bản, kết quả 12 ca và mẫu quyết định trong bài là giả lập. Khi áp dụng, cần thay bằng nguồn nghiệp vụ, trách nhiệm, thẩm quyền và bằng chứng của bối cảnh thực tế.
