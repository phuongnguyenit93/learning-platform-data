# Không xem mã ngoài kỳ đánh giá là đã hết rủi ro

Trong kiểm tra chất lượng liên tục, nhóm thường đặt trọng tâm vào mã mới: phần được thêm hoặc thay đổi trong commit, pull request (PR), hoặc khoảng thời gian kể từ một mốc tham chiếu. Cách làm này giúp ngăn vấn đề mới đi vào sản phẩm mà không buộc mọi thay đổi phải xử lý ngay toàn bộ nợ chất lượng tích lũy. Tuy nhiên, một quality gate đạt trên mã mới không chứng minh phần mã cũ đã an toàn, dễ bảo trì hoặc không còn lỗi.

Mã nằm ngoài kỳ đánh giá vẫn có thể chứa bug, vulnerability, code smell, logic chưa được kiểm thử và các giả định đã lỗi thời. Nó có thể chưa được chạm tới trong PR hiện tại, nhưng vẫn đang chạy trong production, xử lý dữ liệu thật hoặc được gọi bởi chức năng mới. Tuổi của đoạn mã và việc nó có nằm trong phạm vi new code hay không không phải là bằng chứng về mức độ an toàn.

Nhóm cần dùng hai cách nhìn song song: kiểm soát chặt mã mới để không làm nợ chất lượng tăng thêm, và quản lý rủi ro của mã cũ bằng dữ liệu, mức độ phơi nhiễm, lịch sử thay đổi, kiểm thử và kế hoạch khắc phục. Mã cũ không nhất thiết phải được viết lại toàn bộ, nhưng cần được đánh giá theo tác động thực tế và không bị xem như vùng miễn kiểm tra.

## “Ngoài kỳ đánh giá” thực sự có nghĩa gì?

Trong nhiều công cụ phân tích, new code là phần mã được xác định mới so với một baseline hoặc khoảng thời gian đã cấu hình. Phần còn lại thường được gọi là overall code, existing code hoặc legacy code. Đây là cách chia phạm vi để báo cáo và quality gate có thể tập trung vào thay đổi hiện tại.

Một đoạn mã nằm ngoài kỳ đánh giá có thể là:

- Mã đã tồn tại trước baseline của dự án.
- Mã nằm trong module không thay đổi ở PR hiện tại.
- Mã được tạo từ nhiều năm trước nhưng vẫn được thực thi trong production.
- Mã vừa được phát hiện vấn đề sau khi nhóm bật thêm rule hoặc mở rộng phạm vi phân tích.
- Mã ít được chỉnh sửa nhưng xử lý dữ liệu, quyền truy cập hoặc giao dịch quan trọng.

“Ngoài kỳ đánh giá” chỉ mô tả mối quan hệ giữa đoạn mã và mốc so sánh. Nó không mô tả chất lượng, mức độ nghiêm trọng, khả năng khai thác hay tình trạng vận hành của đoạn mã.

### New code và overall code phục vụ hai mục tiêu khác nhau

New code giúp trả lời: thay đổi hiện tại có thêm vấn đề hoặc làm suy giảm tiêu chí chất lượng không? Overall code giúp trả lời: toàn bộ hệ thống đang có những vấn đề gì và rủi ro nào vẫn còn tồn tại?

| Góc nhìn | Mã mới | Mã ngoài kỳ đánh giá / mã cũ |
|---|---|---|
| Mục tiêu | Ngăn phát sinh nợ chất lượng mới | Hiểu và giảm rủi ro đã tích lũy |
| Phạm vi | Diff, nhánh, commit hoặc thời gian new code theo cấu hình | Phần mã còn lại trong phạm vi phân tích tổng thể |
| Kiểm soát thường dùng | Quality gate trong PR và CI | Dashboard tổng thể, backlog, scan định kỳ và kế hoạch khắc phục |
| Quyết định | Có cho phép thay đổi tiếp tục theo chính sách không? | Vấn đề nào cần xử lý, khi nào và bằng biện pháp nào? |
| Rủi ro diễn giải | Có thể bỏ qua vấn đề cũ nếu chỉ nhìn gate mã mới | Có thể đánh giá thấp rủi ro nếu coi mã lâu năm là ổn định |

Hai góc nhìn bổ sung cho nhau. Nếu chỉ kiểm soát mã mới, nợ chất lượng cũ có thể tiếp tục ảnh hưởng sản phẩm. Nếu chỉ cố xử lý tất cả vấn đề cũ trước khi phát triển tiếp, nhóm có thể trì hoãn thay đổi có giá trị và không kiểm soát được vấn đề mới phát sinh. Cần một chính sách cân bằng và minh bạch.

## Vì sao mã cũ vẫn có thể chứa rủi ro cao?

Một đoạn mã có thể không thay đổi trong thời gian dài nhưng vẫn được gọi hàng triệu lần, xử lý dữ liệu nhạy cảm hoặc nằm trên đường truy cập từ bên ngoài. Một số nguyên nhân khiến rủi ro của mã cũ tiếp tục tồn tại:

### Mã vẫn được thực thi và phục vụ nghiệp vụ quan trọng

Tuổi của mã không làm thay đổi hành vi khi chương trình chạy. Nếu một hàm tính giá sai trong một trường hợp biên, lỗi vẫn có thể ảnh hưởng giao dịch hôm nay dù hàm được viết từ nhiều năm trước. Nếu một endpoint thiếu kiểm tra quyền, người dùng vẫn có thể truy cập dữ liệu ngoài phạm vi cho phép.

Mã cũ có thể là nền tảng cho nhiều luồng nghiệp vụ. Một lỗi ở thành phần dùng chung có khả năng ảnh hưởng rộng hơn lỗi trong một tính năng mới, dù thành phần đó ít được thay đổi.

### Bối cảnh bảo mật thay đổi theo thời gian

Một thiết kế từng được xem là chấp nhận được có thể trở nên rủi ro khi sản phẩm mở thêm API, thay đổi mô hình phân quyền, kết nối với hệ thống mới hoặc xử lý loại dữ liệu mới. Một đường dẫn nội bộ trước đây chỉ dùng trong mạng tin cậy có thể được gọi qua gateway công khai sau khi kiến trúc thay đổi.

Các mối đe dọa, cách khai thác và yêu cầu bảo vệ dữ liệu cũng thay đổi. Vì vậy, mã không đổi vẫn cần được đánh giá lại khi ranh giới tin cậy, môi trường triển khai hoặc mức phơi nhiễm thay đổi.

### Dependency và môi trường xung quanh tiếp tục thay đổi

Mã nguồn ứng dụng có thể không đổi nhưng thư viện phụ thuộc, runtime, hệ điều hành, cấu hình máy chủ hoặc dịch vụ bên ngoài đã được nâng cấp. Một phiên bản dependency cũ có thể xuất hiện lỗ hổng mới được công bố. Một API từng hoạt động theo hợp đồng cũ có thể thay đổi hành vi sau khi dịch vụ phía sau nâng phiên bản.

Do đó, việc không sửa source trong kỳ đánh giá không có nghĩa toàn bộ thành phần thực thi giữ nguyên rủi ro.

### Test cũ có thể không còn đại diện cho hành vi hiện tại

Test từng đạt có thể chỉ bao phủ những tình huống đã biết ở thời điểm viết. Khi nghiệp vụ, dữ liệu và cách tích hợp thay đổi, các test đó có thể bỏ sót trường hợp biên mới. Một module có coverage cao từ nhiều năm trước vẫn có thể thiếu test cho các luồng quan trọng vừa được bổ sung ở tầng gọi.

Coverage cũng không chứng minh assertion có kiểm tra đúng kết quả. Mã được thực thi nhưng test không xác nhận hành vi cần thiết vẫn có thể để lỗi lọt qua.

### Thiết kế cũ có thể làm thay đổi mới khó an toàn

Một module có coupling cao, logic trùng lặp hoặc trách nhiệm không rõ ràng có thể không phát sinh issue mới trong kỳ này, nhưng vẫn làm tăng chi phí và rủi ro của mọi thay đổi tiếp theo. Code smell trong mã cũ thường trở thành yếu tố khuếch đại lỗi khi nhóm bổ sung tính năng hoặc sửa sự cố.

## Quality gate đạt không phải là chứng nhận an toàn cho toàn repository

Quality gate thường được cấu hình để đánh giá các điều kiện trên mã mới. Ví dụ, gate có thể yêu cầu coverage mã mới đạt một ngưỡng, không có blocker mới và duplication mới nằm trong giới hạn. Khi tất cả điều kiện này đạt, kết luận chính xác là thay đổi đã đáp ứng các tiêu chí được cấu hình trên phạm vi new code.

Gate đó không tự chứng minh rằng:

- Không còn vulnerability trong mã cũ.
- Tất cả module và file trong repository đều đã được phân tích đầy đủ.
- Các issue tồn đọng đã được xử lý.
- Dependency, secret, cấu hình triển khai và runtime đều an toàn.
- Các luồng nghiệp vụ quan trọng đều có test phù hợp.
- Mã cũ không có bug chỉ vì không xuất hiện trong diff.

Ví dụ, một PR chỉ thay đổi giao diện trang tra cứu có thể đạt gate mã mới. Trong khi đó, module xác thực được viết từ lâu vẫn có một vulnerability tồn đọng. Kết quả gate của PR không thay đổi mức rủi ro trong module xác thực. Nếu nhóm chỉ nhìn trạng thái xanh ở PR và dashboard new code, họ có thể bỏ qua một vấn đề đang ảnh hưởng toàn hệ thống.

Khi truyền đạt kết quả, cần dùng ngôn ngữ chính xác: “các điều kiện quality gate trên mã mới đã đạt” thay vì “repository đã sạch” hoặc “hệ thống không còn rủi ro”.

## Những dấu hiệu cần đánh giá ở mã cũ

Không phải mọi issue cũ đều có cùng mức ưu tiên. Nhóm cần xem cả loại phát hiện và bối cảnh thực tế.

### Vulnerability và security hotspot

Vulnerability đã được xác nhận trong mã cũ vẫn cần được xử lý theo khả năng khai thác, mức phơi nhiễm, quyền cần có và dữ liệu bị ảnh hưởng. Không nên hạ mức ưu tiên chỉ vì issue được tạo trước baseline.

Security hotspot cần được review trong bối cảnh hiện tại. Một đoạn mã từng được xác nhận an toàn có thể cần xem lại nếu nguồn dữ liệu, đường gọi, quyền truy cập hoặc cách triển khai đã thay đổi. Kết quả review cũ không phải giấy miễn trừ vĩnh viễn.

### Bug và lỗi nghiệp vụ

Bug cũ có thể chưa được phát hiện vì điều kiện kích hoạt hiếm, dữ liệu sản xuất chưa gặp trường hợp đó hoặc test không bao phủ. Nhóm cần xem log, báo cáo sự cố, phản hồi người dùng, điều kiện đầu vào và tác động đến dữ liệu.

### Code smell, duplication và complexity

Các vấn đề bảo trì cũ có thể làm thay đổi khó kiểm thử hoặc dễ tạo hồi quy. Nên ưu tiên khu vực thường xuyên thay đổi, có nhiều issue liên quan, có lịch sử sự cố hoặc nằm trên luồng nghiệp vụ quan trọng. Không cần refactor mọi đoạn mã có smell chỉ để giảm số đếm.

### Coverage thấp hoặc thiếu dữ liệu kiểm thử

Coverage thấp ở mã cũ có thể chỉ ra khu vực cần bổ sung test, nhưng cần đọc cùng criticality, độ phức tạp, lịch sử lỗi và mức thay đổi. Một hàm ít được gọi nhưng xử lý hoàn tiền hoặc quyền truy cập có thể quan trọng hơn một hàm tiện ích được gọi thường xuyên.

### Dependency, cấu hình và mã sinh tự động

Một số rủi ro không nằm trực tiếp trong dòng source của ứng dụng. Dependency lỗi thời, cấu hình bảo mật yếu, secret bị lộ hoặc generator tạo ra mã không an toàn đều có thể ảnh hưởng đến thành phần cũ. Cần kết hợp phân tích source với dependency scanning, secret scanning, kiểm tra cấu hình và các biện pháp phù hợp khác.

## Lập bản đồ rủi ro cho mã ngoài kỳ đánh giá

Để quản lý mã cũ, nhóm cần biết khu vực nào tồn tại, ai sở hữu và mức độ quan trọng ra sao. Không nên dùng duy nhất tuổi của file hoặc số issue để lập thứ tự xử lý.

Một hồ sơ khu vực mã có thể ghi nhận:

| Thuộc tính | Câu hỏi cần trả lời |
|---|---|
| Module và chức năng | Khu vực mã phục vụ nghiệp vụ nào? |
| Owner | Nhóm nào hiểu và chịu trách nhiệm với module? |
| Mức độ quan trọng | Lỗi ở đây ảnh hưởng đến giao dịch, dữ liệu hoặc vận hành nào? |
| Mức phơi nhiễm | Có thể truy cập từ Internet, mạng nội bộ, batch hay chỉ qua luồng giới hạn? |
| Dữ liệu xử lý | Có dữ liệu cá nhân, tài chính, thông tin xác thực hoặc dữ liệu nhạy cảm không? |
| Dependency | Có thư viện hoặc runtime lỗi thời, không còn hỗ trợ hay có cảnh báo bảo mật không? |
| Lịch sử thay đổi | Module có thường xuyên thay đổi hoặc có nhiều commit hoàn tác không? |
| Lịch sử sự cố | Đã từng có bug, incident hoặc cảnh báo bảo mật nào? |
| Bằng chứng test | Có test cho luồng chính, trường hợp biên và lỗi đã biết không? |
| Issue tồn đọng | Có bug, vulnerability, smell hoặc hotspot chưa được xử lý không? |

Lập bản đồ này giúp nhóm phát hiện một module cũ nhưng rủi ro cao, đồng thời tránh dồn nguồn lực vào các issue có số lượng lớn nhưng tác động thấp.

### Đánh giá theo xác suất và tác động

Có thể dùng mô hình rủi ro định tính để sắp xếp công việc. Xem xét ít nhất hai chiều:

- **Khả năng xảy ra hoặc bị khai thác:** mức phơi nhiễm, điều kiện kích hoạt, độ dễ khai thác, tần suất thay đổi và các biện pháp phòng vệ hiện có.
- **Tác động:** ảnh hưởng đến người dùng, dữ liệu, tài chính, tính sẵn sàng, tuân thủ và khả năng khôi phục.

Nhóm có thể dùng các mức cao, trung bình, thấp để ưu tiên ban đầu. Không nên biến một phép nhân tùy ý thành điểm rủi ro chính xác nếu chưa có dữ liệu hiệu chỉnh. Với vulnerability, cần xem xét các yếu tố bảo mật chuyên biệt và quy trình quản lý rủi ro của tổ chức.

| Mức ưu tiên gợi ý | Đặc điểm thường gặp | Hướng xử lý |
|---|---|---|
| Khẩn cấp | Có khả năng khai thác hoặc gây tác động lớn trên luồng đang phơi nhiễm | Đánh giá ngay, giảm thiểu hoặc khắc phục theo quy trình sự cố/bảo mật |
| Cao | Ảnh hưởng đáng kể đến chức năng hoặc dữ liệu; module quan trọng và thường được sử dụng | Đưa vào kế hoạch gần nhất, xác định owner và mốc xử lý |
| Trung bình | Có vấn đề thật nhưng tác động hoặc khả năng xảy ra được giới hạn | Lên backlog theo khu vực và cơ hội thay đổi |
| Thấp | Chủ yếu là cải thiện khả năng bảo trì, ít ảnh hưởng trong bối cảnh hiện tại | Xử lý khi refactor hoặc thay đổi khu vực liên quan |

Đây là cách tổ chức công việc tham khảo. Severity do công cụ gán, mức rủi ro thực tế và priority trong backlog nên được lưu thành các thông tin riêng.

## Không bỏ qua mã cũ khi thay đổi chạm tới nó

Một nguyên tắc thực tế là khi PR thay đổi một khu vực mã cũ, nhóm nên đánh giá các vấn đề liên quan trong khu vực đó. Không nhất thiết sửa mọi issue trong toàn repository, nhưng không nên tiếp tục mở rộng một phần mã đang có rủi ro đã biết mà không xem xét.

Ví dụ, một PR thêm chức năng xuất dữ liệu sử dụng module cũ đang có cảnh báo về kiểm soát quyền. Dù cảnh báo không nằm trong dòng mã mới, thay đổi hiện tại làm tăng thêm một đường gọi tới module đó. Nhóm nên xem lại quyền truy cập và luồng dữ liệu của cả phần tích hợp liên quan, bổ sung test cho các vai trò và trường hợp truy cập ngoài phạm vi.

Có thể áp dụng các quy ước sau:

- Nếu sửa trực tiếp một hàm cũ, xử lý issue liên quan đến hành vi mà PR đang thay đổi.
- Nếu thêm đường gọi tới module có vulnerability hoặc hotspot chưa review, đánh giá rủi ro trước khi mở rộng mức sử dụng.
- Nếu thay đổi API hoặc hợp đồng dữ liệu, xem lại caller và callee cũ có thể bị ảnh hưởng.
- Nếu refactor khu vực có duplication, xem các bản sao có cùng quy tắc nghiệp vụ hay không trước khi hợp nhất.
- Nếu chạm vào code smell lớn, cân nhắc refactor trong phạm vi nhỏ có test bảo vệ, thay vì mở rộng phạm vi thay đổi không kiểm soát.

Việc xử lý issue cũ trong PR có thể được ghi nhận là giảm nợ chất lượng. Cần giữ rõ hai kết quả: PR không tạo vấn đề mới và PR đã xử lý một hoặc nhiều vấn đề tồn đọng.

## Chiến lược xử lý mã cũ mà không làm gián đoạn phát triển

Mã cũ có thể lớn hơn nhiều so với khả năng sửa trong một giai đoạn. Nhóm nên chia nhỏ công việc và gắn khắc phục với bằng chứng, mức rủi ro và cơ hội thay đổi.

### Duy trì baseline nhưng không biến nó thành vùng miễn trừ

Baseline giúp xác định new code và ngăn gate bị chi phối bởi toàn bộ issue lịch sử. Nó không xóa issue cũ khỏi báo cáo tổng thể và không thay đổi mức độ rủi ro của chúng.

Hãy giữ baseline ổn định, ghi nhận thay đổi có chủ đích và tiếp tục theo dõi overall code. Nếu thay đổi rule hoặc phạm vi làm phát hiện thêm issue cũ, hãy phân loại lại theo lịch sử phát hiện thay vì gọi tất cả là vấn đề mới phát sinh.

### Xử lý theo rủi ro trước

Ưu tiên vulnerability có khả năng khai thác, bug ảnh hưởng dữ liệu hoặc giao dịch quan trọng, và khu vực thường xuyên gây sự cố. Các code smell ít tác động có thể được xếp sau nhưng vẫn cần owner hoặc kế hoạch xem xét.

### Sửa khi có cơ hội thay đổi

Khi PR đã chạm vào một hàm cũ, đây có thể là thời điểm phù hợp để sửa issue liên quan vì lập trình viên đang có ngữ cảnh và test có thể được cập nhật cùng thay đổi. Tuy nhiên, cần giới hạn phạm vi refactor để tránh biến một PR nhỏ thành thay đổi lớn khó review.

### Tạo chiến dịch cải thiện có mục tiêu

Với module có nhiều issue nghiêm trọng hoặc ảnh hưởng rộng, có thể tổ chức một chiến dịch riêng. Chọn phạm vi, mục tiêu, owner, thời hạn và tiêu chí xác minh. Ví dụ, giảm các vulnerability đã xác nhận trong module xác thực hoặc bổ sung test hồi quy cho các luồng hoàn tiền có lịch sử lỗi.

### Bảo vệ bằng test trước khi refactor

Trước khi thay đổi logic cũ, hãy xác định hành vi hiện tại và viết test cho những trường hợp quan trọng. Test giúp phân biệt refactor giữ nguyên hành vi với thay đổi nghiệp vụ ngoài dự kiến. Với code không có test, có thể dùng characterization tests để ghi nhận hành vi hiện tại trước khi sửa, sau đó bổ sung test cho hành vi đúng theo yêu cầu.

### Theo dõi dependency và cấu hình song song

Không phải mọi rủi ro legacy đều được giải quyết bằng refactor source. Cập nhật dependency, thay secret, sửa cấu hình, giới hạn quyền hoặc thay đổi kiến trúc có thể là biện pháp phù hợp hơn. Chọn biện pháp theo nguyên nhân gốc và bằng chứng.

## Theo dõi sức khỏe mã cũ bằng chỉ số phù hợp

Dashboard nên tách new code và overall code để tránh hiểu nhầm. Các chỉ số có thể theo dõi gồm:

| Chỉ số | Ý nghĩa đối với mã cũ | Lưu ý |
|---|---|---|
| Vulnerability tồn đọng theo mức độ | Rủi ro bảo mật đã biết chưa được xử lý | Xem khả năng khai thác, mức phơi nhiễm và dữ liệu bị ảnh hưởng |
| Bug tồn đọng | Vấn đề có thể làm sai hành vi | Ưu tiên theo tác động nghiệp vụ và khả năng tái hiện |
| Code smell và duplication | Chi phí bảo trì tích lũy | Xem phân bố theo module và khu vực thường xuyên thay đổi |
| Coverage trên mã cũ | Mức thực thi của phần mã trong phạm vi đo | Không coi coverage là bằng chứng test có assertion tốt |
| Tuổi issue | Thời gian phát hiện đến hiện tại hoặc đến khi xử lý | Tuổi cao không tự động đồng nghĩa rủi ro cao, nhưng có thể cho thấy vấn đề bị bỏ quên |
| Thời gian tồn tại của ngoại lệ | Thời gian một rủi ro được chấp nhận hoặc miễn trừ | Rà soát ngoại lệ quá hạn và thiếu owner |
| Tỷ lệ issue đã xác minh xử lý | Mức giảm nợ chất lượng có bằng chứng | Chỉ tính issue có kết quả phân tích/test phù hợp |
| Issue tái xuất hiện | Vấn đề quay lại sau khi sửa | Điều tra nguyên nhân và chất lượng biện pháp phòng ngừa |

Không nên chỉ theo dõi tổng số issue. Số issue có thể tăng sau khi bật rule mới hoặc mở rộng phạm vi phân tích, dù chất lượng mã không đột ngột xấu đi. Cần ghi lại thay đổi cấu hình, phiên bản analyzer và baseline để diễn giải xu hướng đúng.

### Theo dõi cả mức rủi ro và khả năng khắc phục

Một dashboard hữu ích cần giúp nhóm biết issue nào quan trọng, issue nào có owner, issue nào đang chờ, issue nào được miễn trừ và issue nào đã xác minh sửa. Số lượng không có trạng thái và trách nhiệm rõ ràng thường không giúp tạo ra hành động.

Nên xem các xu hướng theo module và nhóm vấn đề. Ví dụ, module có nhiều bug tồn đọng nhưng rất ít thay đổi có thể cần chiến dịch riêng; module có ít issue hơn nhưng thường xuyên thay đổi và có nhiều regression có thể cần test và refactor ưu tiên.

## Ví dụ: PR đạt gate nhưng module cũ vẫn có vulnerability

Một hệ thống thương mại điện tử có module `account-service` xử lý đăng nhập và quản lý phiên. Module này được xây dựng từ lâu và có một vulnerability đã được ghi nhận liên quan đến kiểm tra quyền khi truy cập tài nguyên. Nhóm đang tập trung cải thiện chức năng tìm kiếm trong module `catalog`.

PR mới chỉ thêm bộ lọc tìm kiếm. Phân tích trên mã mới cho thấy coverage đạt ngưỡng, không có blocker mới và duplication nằm trong giới hạn. Quality gate đạt. Kết quả này xác nhận PR tìm kiếm đáp ứng các điều kiện đã cấu hình trên phần mã mới.

Vulnerability trong `account-service` vẫn tồn tại. Nó không biến mất vì PR không chạm tới module đó và không được tính trong điều kiện gate mã mới. Nhóm cần giữ issue trong backlog bảo mật, xác định mức phơi nhiễm và owner, đánh giá biện pháp giảm thiểu, rồi lên kế hoạch sửa và xác minh riêng.

Nếu tính năng tìm kiếm mới gọi tới `account-service` để lấy thông tin người dùng, nhóm cần đánh giá thêm đường tích hợp. Khi thay đổi mở rộng cách sử dụng một module có rủi ro đã biết, phạm vi review phải xét cả tương tác đó dù issue ban đầu nằm trong mã cũ.

Ví dụ cho thấy hai kết luận có thể cùng đúng: PR hiện tại đạt gate mã mới, trong khi sản phẩm vẫn còn một rủi ro bảo mật cần xử lý. Báo cáo và quyết định phát hành cần thể hiện cả hai thông tin theo chính sách tổ chức.

## Ví dụ: mã cũ không thay đổi nhưng dependency có cảnh báo mới

Một dịch vụ Java có file source không thay đổi trong nhiều tháng. Thư viện xử lý XML được khai báo trong build file từ lâu. Sau khi một lỗ hổng mới được công bố cho phiên bản thư viện đang dùng, công cụ dependency scanning tạo cảnh báo.

Đây không phải vấn đề mới do commit source tạo ra, nhưng rủi ro mới được biết đến trong kỳ hiện tại. Nhóm cần đánh giá phiên bản đang triển khai, khả năng khai thác trong cách sử dụng thực tế, phiên bản vá và nguy cơ tương thích. Có thể cập nhật dependency, áp dụng cấu hình giảm thiểu hoặc cô lập luồng sử dụng trong lúc chờ bản vá.

Trường hợp này cho thấy thời điểm phát hiện và thời điểm đưa lỗi vào mã là hai khái niệm khác nhau. Không nên loại bỏ cảnh báo khỏi backlog chỉ vì dependency đã được thêm từ lâu.

## Những cách hiểu sai cần tránh

- **Gate mã mới đạt nghĩa là toàn bộ hệ thống an toàn:** gate chỉ đánh giá điều kiện và phạm vi được cấu hình.
- **Mã không đổi nghĩa là không có rủi ro mới:** threat, dependency, dữ liệu và môi trường có thể thay đổi.
- **Issue cũ không cần xử lý:** vulnerability hoặc bug nghiêm trọng vẫn có thể ảnh hưởng production.
- **Mã ít thay đổi là mã ít rủi ro:** tần suất thay đổi không phản ánh mức phơi nhiễm hoặc tác động.
- **Coverage cũ cao chứng minh test đầy đủ:** coverage không đánh giá chất lượng assertion và tính phù hợp của test.
- **Chỉ cần scan một lần khi tạo baseline:** phạm vi, rule, dependency và môi trường thay đổi nên cần quét lại theo lịch và sự kiện phù hợp.
- **Đưa toàn bộ legacy issue vào gate của mọi PR:** có thể làm gián đoạn phát triển mà không phân biệt rủi ro và trách nhiệm.
- **Chỉ xử lý issue khi có người phàn nàn:** sự cố chưa xảy ra không có nghĩa vấn đề không thể xảy ra.
- **Loại issue cũ khỏi dashboard:** làm mất khả năng theo dõi rủi ro và nợ chất lượng.
- **Refactor toàn bộ module để giảm số smell:** thay đổi lớn thiếu test có thể tạo thêm hồi quy và khó xác minh.

## Quy ước vận hành để không bỏ quên mã cũ

Nhóm có thể thống nhất các quy ước sau:

1. Quality gate mã mới bảo vệ các thay đổi hiện tại; dashboard overall code tiếp tục thể hiện issue tồn đọng.
2. Không dùng tuổi mã, ngày phát hiện hoặc việc nằm ngoài baseline làm căn cứ tự động giảm severity hay đóng issue.
3. Vulnerability và bug có tác động lớn được đánh giá theo rủi ro thực tế dù thuộc mã cũ.
4. Mỗi issue tồn đọng quan trọng có owner, trạng thái, mức ưu tiên và kế hoạch xử lý hoặc quyết định chấp nhận rủi ro.
5. Khi PR thay đổi hoặc mở rộng đường gọi tới mã cũ có vấn đề, review phải xem xét rủi ro liên quan.
6. Chạy phân tích toàn repository theo lịch hoặc khi thay đổi rule, dependency, phạm vi và kiến trúc có thể ảnh hưởng kết quả.
7. Kết hợp phân tích source với dependency scanning, kiểm tra cấu hình, test và review phù hợp.
8. Ghi nhận baseline, profile, phạm vi và phiên bản công cụ để có thể giải thích biến động số liệu.
9. Chỉ đóng issue sau khi có bằng chứng xác nhận; ngoại lệ phải có lý do, người phê duyệt và thời điểm xem xét lại.
10. Định kỳ xem backlog theo module và rủi ro để điều chỉnh kế hoạch cải thiện.

## Checklist đánh giá mã ngoài kỳ new-code

- [ ] Đã biết chính xác baseline và định nghĩa new code đang áp dụng.
- [ ] Không diễn giải quality gate đạt thành chứng nhận cho toàn repository.
- [ ] Dashboard overall code vẫn hiển thị issue tồn đọng và phạm vi phân tích.
- [ ] Vulnerability, bug và hotspot cũ được xem xét theo bối cảnh hiện tại.
- [ ] Đã kiểm tra dependency, runtime, cấu hình và ranh giới tin cậy có thay đổi không.
- [ ] Khu vực mã quan trọng có owner và bằng chứng test phù hợp.
- [ ] Issue tồn đọng quan trọng có mức ưu tiên và kế hoạch hoặc quyết định rủi ro.
- [ ] PR chạm tới mã cũ có xem xét các vấn đề liên quan trong khu vực đó.
- [ ] Phân tích tổng thể được chạy lại theo lịch hoặc khi có thay đổi đáng kể.
- [ ] Ngoại lệ và issue đã đóng có bằng chứng, người chịu trách nhiệm và lịch sử truy vết.

## Kết luận

Phân chia new code và legacy code là cách tổ chức phạm vi kiểm tra, không phải cách phân chia mã an toàn và mã nguy hiểm. Quality gate đạt trên mã mới chỉ xác nhận thay đổi hiện tại đáp ứng các điều kiện đã cấu hình; nó không loại bỏ bug, vulnerability, code smell hoặc rủi ro dependency trong phần mã cũ. Nhóm cần tiếp tục quan sát overall code, lập bản đồ rủi ro, ưu tiên theo tác động và mức phơi nhiễm, sửa issue cũ khi có cơ hội phù hợp, đồng thời xác minh bằng phân tích, test và review. Khi kiểm soát mã mới và quản lý mã cũ được vận hành song song, chất lượng có thể cải thiện qua từng thay đổi mà những rủi ro lịch sử vẫn được nhìn thấy và xử lý có trách nhiệm.
