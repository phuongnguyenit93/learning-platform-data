# Lập bản đồ câu chuyện người dùng theo hành trình và mục tiêu từng đợt phát hành

## 1. Vì sao một danh sách câu chuyện chưa cho thấy bức tranh sản phẩm?

Một danh sách công việc có thể chứa “thêm trường số tiền”, “cấu hình người duyệt”, “làm báo cáo” và “gửi thông báo”. Từng mục có thể hữu ích, nhưng người đọc vẫn chưa biết một người gửi sẽ đi từ lập phiếu đến nhận kết quả như thế nào. Cũng chưa biết đợt đầu có đi trọn một công việc hay chỉ giao vài màn hình rời nhau.

Bản đồ câu chuyện người dùng đặt công việc trong bối cảnh hành trình và mục tiêu. Các hoạt động lớn tạo khung chung; nhiệm vụ cùng câu chuyện cụ thể nằm dưới hoạt động liên quan. Nhóm dùng bản đồ để nhìn khoảng trống, ngoại lệ, sự bàn giao giữa vai trò và các phần có thể đưa vào từng đợt phát hành.

BA điều phối việc nối nhu cầu, quy trình và quy tắc với câu chuyện, tiêu chí nghiệm thu cùng bằng chứng. Bản đồ không tự thay thế mô hình quy trình hoặc đặc tả chi tiết ở nơi cần độ chính xác. Nó giúp các bên cùng hiểu sản phẩm và lựa chọn phạm vi có ý nghĩa.

Sau bài học, người học có thể:

- Xác định mục tiêu, vai trò và ranh giới hành trình cần lập bản đồ.
- Phân biệt hoạt động, nhiệm vụ, câu chuyện và công việc thực hiện.
- Tổ chức bản đồ theo chiều hành trình và chiều mức cần thiết.
- Cắt các phạm vi đi trọn công việc theo mục tiêu phát hành.
- Nhận ra ngoại lệ, phụ thuộc và điều kiện bắt buộc không được lùi tùy tiện.
- Liên kết bản đồ với backlog, nghiệm thu và đo kết quả sau phát hành.

**Tình huống xuyên suốt:** luồng duyệt phiếu chi phí. Các vai trò bổ sung, mã câu chuyện, phạm vi đợt, thứ tự đề xuất và dữ liệu đo đều là giả định học tập. Bài không tuyên bố đã khảo sát hoặc phát hành một sản phẩm thật. Các ca hoàn tiền, hai CRM, ba nhà cung cấp và API giao hàng là tình huống khác, không được cộng vào bản đồ này.

## 2. Chọn mục tiêu và ranh giới trước khi viết thẻ

Một mục tiêu có thể là “người gửi có một phiếu được kiểm tra đúng điều kiện, được xử lý bởi đúng thẩm quyền và biết kết quả”. Mục tiêu này mô tả công việc cần đạt, không khóa ngay vào một màn hình hoặc kênh thông báo.

Ranh giới cần có điểm bắt đầu và kết thúc. Trong bài, hành trình bắt đầu khi người gửi chuẩn bị phiếu và kết thúc khi quyết định đã được ghi nhận, người gửi có thể biết kết quả trong phạm vi quyền. Việc thực hiện thanh toán nằm ngoài phạm vi giả lập.

Phạm vi bao gồm việc trả lại để sửa hoặc bổ sung trước phân cấp. Đây không chỉ là một lỗi nhỏ của biểu mẫu; nó ảnh hưởng đường đi của người gửi và điều kiện để người duyệt nhận việc.

Các vai trò giả lập:

| Vai trò | Mục tiêu trong hành trình |
|---|---|
| Người gửi | Lập phiếu, biết cần sửa gì, gửi lại và xem tình trạng hoặc kết quả được phép |
| Người kiểm tra | Biết phiếu đã qua điều kiện đầu vào nào, yêu cầu bổ sung khi cần theo quy trình được xác nhận |
| Trưởng bộ phận | Nhận và xử lý các phiếu thuộc cấp của mình |
| Giám đốc | Nhận và xử lý các phiếu từ ngưỡng thuộc cấp của mình |
| Người phụ trách quy trình | Đối chiếu giao cấp, hàng chờ và ngoại lệ, đề nghị xử lý vấn đề |
| Người quản trị danh mục theo phân công | Duy trì đơn vị, người nhận và quyền theo quyết định của tổ chức |

Các vai trò này chưa xác định tên cá nhân hoặc mọi quyền thao tác. Quyền xem, quyền chuyển và quyền duyệt phải được làm rõ riêng; người phụ trách theo dõi không tự có quyền duyệt thay người khác.

Nếu các vai trò tham gia cùng một dòng giá trị, có thể đặt thẻ theo vai trò trong cùng bản đồ và làm rõ điểm bàn giao. Không nên vẽ chỉ người gửi rồi ngầm coi phần quyết định của người duyệt sẽ tự xảy ra. Với hành trình khác hẳn hoặc mục tiêu độc lập, có thể cần bản đồ riêng với liên kết, thay vì ghép mọi người vào một hàng rất dài.

## 3. Bốn mức thẻ giúp giữ đúng độ chi tiết

| Mức | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Hoạt động lớn | Người dùng thực hiện phần việc lớn nào để đạt mục tiêu? | Chuẩn bị và gửi; nhận và bắt đầu xử lý |
| Nhiệm vụ | Trong hoạt động đó, người hoặc hệ thống phải làm gì? | Nhập số tiền; trả lại thiếu chứng từ; chọn đúng cấp |
| Câu chuyện | Ai cần hành vi hoặc khả năng nào, để đạt kết quả gì trong phạm vi nào? | Người gửi cần biết phiếu thiếu gì trước phân cấp để bổ sung đúng |
| Công việc thực hiện | Đội cần xây, cấu hình, kiểm tra hoặc chuẩn bị gì? | Thiết lập điều kiện số nguyên, thêm sự kiện và viết phép đối chiếu |

Một câu chuyện có thể mở bằng “Là… tôi cần… để…”, nhưng câu văn theo mẫu chưa đủ tạo giá trị hoặc hiểu biết. Cần có ví dụ, quy tắc, ngoại lệ và tiêu chí kiểm tra thích hợp cho phần sắp làm.

Không dùng thành phần kỹ thuật làm toàn bộ khung hành trình. “Cơ sở dữ liệu – API – giao diện – báo cáo” mô tả cách tổ chức giải pháp, chưa mô tả người dùng đi qua công việc ra sao. Các phần kỹ thuật vẫn cần được quản lý, liên kết tới câu chuyện và điều kiện vận hành.

Một thẻ “hệ thống hoàn hảo, nhanh và linh hoạt” quá rộng. Một thẻ “đổi màu nút” có thể quá nhỏ để hiểu kết quả nếu không liên kết bối cảnh. Mức thẻ cần đủ để thảo luận, cắt phạm vi và kiểm chứng; không cần mọi thẻ trên bản đồ cùng số dòng.

Các nhóm nên thống nhất cách gọi trong buổi làm việc. Mục tiêu là hiểu chung, không tranh luận tên gọi trong khi thiếu một đoạn hành trình quan trọng.

## 4. Đọc hai chiều của bản đồ

Chiều ngang thường biểu diễn trình tự hành trình hoặc một cách kể công việc từ đầu đến cuối. Các hoạt động lớn tạo phần khung. Dưới mỗi hoạt động là nhiệm vụ và các câu chuyện liên quan.

Chiều dọc giúp thảo luận mức cần thiết, các biến thể và phần chi tiết tăng thêm. Những câu chuyện cần cho một phạm vi sớm thường được đưa lên cao. Tuy nhiên, vị trí dọc dưới một hoạt động không tự là thứ hạng tuyệt đối trên toàn sản phẩm. Một thẻ thấp ở cột này vẫn có thể là điều kiện cho một phạm vi người dùng khác.

Các đường cắt ngang để xác định đợt phát hành có thể đi qua nhiều cột. Mỗi đợt cần một mục tiêu, kết quả đi trọn và điều kiện chấp nhận. Không chọn hết cột “lập phiếu” cho đợt đầu, cột “duyệt” cho đợt sau rồi gọi đợt đầu đã hoàn thành mục tiêu xin duyệt nếu người dùng chưa nhận được một kết quả chấp nhận được.

Bản đồ không phải sơ đồ luồng đầy đủ. Việc trả lại rồi gửi lại tạo vòng; người gửi có thể xem trạng thái trong lúc chờ, không chỉ sau quyết định. Có thể ghi đường quay lại, thẻ xuyên suốt hoặc liên kết BPMN để tránh đọc chiều ngang thành mọi bước chỉ xảy ra đúng một lần.

Cũng không phải mọi cột bên trái đều phải được xây xong trước mọi cột bên phải. Đội có thể chuẩn bị các phần song song khi đầu vào đủ rõ. Điều cần giữ là thứ tự xử lý nghiệp vụ và các phụ thuộc trước tích hợp, chấp nhận dùng thật.

## 5. Giữ quy tắc bắt buộc trước khi cắt đợt

Dữ kiện của luồng duyệt:

1. Trước tiên kiểm tra số tiền là **số nguyên dương**. Số 0, số âm hoặc phần thập phân không hợp lệ. Không làm tròn để hợp lệ hóa.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung **trước khi chọn hoặc tạo cấp duyệt**.
3. Với phiếu hợp lệ và đủ chứng từ: dưới 20.000.000 đồng chọn trưởng bộ phận; từ 20.000.000 đồng chọn giám đốc.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chọn cấp hoặc giao phiếu vào hàng chờ chưa có nghĩa người có thẩm quyền đã duyệt. Sự kiện bắt đầu xử lý khác giao và khác hoàn tất.

Những kiểm soát này không phải tiện ích có thể lùi để bản phát hành trông nhỏ hơn. Nếu đợt dùng thật có phiếu trong phạm vi trên, cần giữ đúng thứ tự và ngưỡng. “Chọn giám đốc rồi trả lại vì thiếu chứng từ” vẫn sai, dù cấp trên màn hình cuối đã trống.

Có thể chia công việc xây hoặc làm bản thử từng phần bằng dữ liệu giả lập. Nhưng một bản thử chỉ có phân cấp theo số tiền chưa phải một đợt vận hành thật được chấp nhận khi kiểm tra số nguyên, chứng từ hoặc thẩm quyền còn thiếu.

Bài bổ sung giả định: người chỉ được ghi quyết định trong phạm vi được giao quyền, người gửi có cách tra trạng thái tối thiểu và việc gửi lại sau bổ sung được kiểm tra theo dữ liệu hiện tại. Đây là yêu cầu bổ sung để hành trình học tập đi trọn, cần được chủ quy trình xác nhận nếu áp dụng thật.

## 6. Dựng khung hành trình qua một tình huống cụ thể

Có thể bắt đầu bằng việc cùng kể một phiếu đủ điều kiện, sau đó thêm trường hợp sai số tiền, thiếu chứng từ và gửi lại.

| Hoạt động | Nhiệm vụ của người hoặc hệ thống | Điểm bàn giao hoặc vòng quay |
|---|---|---|
| A1. Chuẩn bị và gửi | Nhập dữ liệu, kèm chứng từ, gửi và biết kết quả tiếp nhận | Chỉ dữ liệu được tiếp nhận mới đi vào kiểm tra tương ứng |
| A2. Sửa hoặc bổ sung | Nhận thông tin cần sửa, cập nhật, gửi lại | Quay về kiểm tra số tiền rồi chứng từ theo dữ liệu hiện tại |
| A3. Giao đúng trách nhiệm | Kiểm tra đủ điều kiện, chọn cấp và xác định người nhận | Giao vào hàng duyệt, giữ cấp và thời điểm lần đầu |
| A4. Nhận và bắt đầu xử lý | Người có quyền thấy phần việc, bắt đầu xử lý thực tế | Ghi sự kiện bắt đầu, không dùng mở màn hình tùy ý thay thế khi chưa xác nhận |
| A5. Ghi nhận quyết định | Người có thẩm quyền ghi kết quả theo phạm vi chính sách | Giữ người thực hiện, thời điểm và kết quả |
| A6. Theo dõi và đối chiếu | Người gửi xem tình trạng; người phụ trách xem hàng chờ, lịch sử, lỗi | Hoạt động xuyên suốt, không chỉ xảy ra sau A5 |

A2 là nhánh có điều kiện, không phải mọi phiếu đều phải thiếu dữ liệu để đi qua. A3 phải kiểm tra điều kiện, không tự chọn cấp ngay khi người dùng nhập số tiền. A6 có thể được dùng từ sau gửi trong toàn bộ thời gian xử lý.

Những câu hỏi như khi người duyệt vắng, đổi tổ chức hoặc sửa dữ liệu sau giao cần được ghi thành ngoại lệ cần xác nhận. Đề không cung cấp chính sách chi tiết cho mọi trường hợp đó, nên không tự bịa rằng bất kỳ người quản trị nào cũng được duyệt thay.

Ngoài hành trình của phiếu, còn có hoạt động hỗ trợ: quản lý danh mục, phân quyền, dữ liệu sự kiện, hỗ trợ người dùng và xử lý lỗi. Có thể đặt một hàng hỗ trợ liên kết nhiều cột. Không đặt “cập nhật danh mục” như thể nó luôn xảy ra sau mỗi quyết định của một phiếu.

## 7. Viết các câu chuyện có mã và kết quả rõ

Các thẻ sau là ví dụ giả lập để thảo luận, chưa phải backlog đã được phê duyệt:

| Mã | Câu chuyện hoặc kết quả cần có | Ghi chú kiểm chứng |
|---|---|---|
| S01 | Người gửi lập và gửi phiếu với dữ liệu cần thiết, biết phiếu đã được tiếp nhận hay cần sửa | Kiểm tra đầu vào và thông tin trả về đúng trường hợp |
| S02 | Người gửi biết số tiền không hợp lệ và sửa trước khi có cấp duyệt | Chặn 0, âm, thập phân, không làm tròn |
| S03 | Người gửi nhận yêu cầu bổ sung chứng từ trước phân cấp và gửi lại | Dấu vết chưa tạo cấp; gửi lại phải kiểm tra dữ liệu hiện tại |
| S04 | Phiếu đủ điều kiện được chọn đúng cấp và giao đúng người theo danh mục được xác nhận | Biên dưới, đúng và trên 20 triệu; cấp giao đầu và mã người nhận |
| S05 | Người duyệt xem được phần việc theo quyền và ghi nhận bắt đầu xử lý thực tế | Vai trò được phép/không được phép, sự kiện và trạng thái chưa bắt đầu |
| S06 | Người có thẩm quyền ghi quyết định và giữ dấu vết kết quả | Thử quyền, người thực hiện, thời điểm, kết quả |
| S07 | Người gửi xem trạng thái tối thiểu và kết quả trong phạm vi quyền | Không lộ phiếu của người khác khi quyền chưa cho phép |
| S08 | Người phụ trách đối chiếu được cấp giao đầu, lịch sử, chờ và dữ liệu thiếu | Đúng tập, mốc; không dùng hoàn tất thay bắt đầu |
| S09 | Người phụ trách lọc hàng chờ theo đơn vị và tuổi chờ trong quyền | Không bỏ phiếu lâu, không hiện ngoài phạm vi |
| S10 | Người gửi được cập nhật trạng thái chủ động theo thiết kế được chấp nhận | Người nhận, thời điểm, tần suất và tác động làm phiền cần thử |
| S11 | Người phụ trách nhận bản tóm tắt hỗ trợ xử lý ngoại lệ | Nội dung đúng nguồn, không coi tóm tắt thay quyền quyết định |

S01 không làm S02 hoặc S03 thừa. Nó là bối cảnh tiếp nhận; hai thẻ sau làm rõ những đường sửa quan trọng. Nếu đội triển khai gộp chúng thành một mục, vẫn phải giữ các điều kiện nghiệm thu, không xóa ngoại lệ khỏi phạm vi.

S07 là trạng thái cơ bản; S10 là thông báo chủ động thêm. Có thể dùng bản đầu có S07 mà chưa có S10 nếu cách làm và nhu cầu được chấp nhận. Không nói người gửi chưa có cách biết kết quả mà vẫn cho rằng hành trình đã trọn.

Một số thẻ có thể cần chia thêm trước khi ước lượng. Khi chia, giữ kết quả có thể kiểm chứng và các phụ thuộc. Đừng chia S04 thành “giao trưởng bộ phận trước, giám đốc sau” rồi đưa vào dùng toàn bộ loại phiếu trong khi nhánh từ 20 triệu chưa có người đúng quyền.

## 8. Bản đồ mẫu và các phạm vi ứng viên

Bảng dưới dùng các cột hoạt động của hành trình. Những thẻ xuyên suốt được đặt ở cột dễ đọc nhất và giữ liên kết, không hiểu là chỉ xuất hiện cuối luồng.

| Mức hoặc phạm vi | A1. Chuẩn bị, gửi | A2. Sửa, bổ sung | A3. Giao trách nhiệm | A4. Nhận, bắt đầu | A5. Quyết định | A6. Theo dõi, đối chiếu |
|---|---|---|---|---|---|---|
| Nhiệm vụ chính | Tiếp nhận dữ liệu | Sửa đúng điều kiện | Chọn cấp, người nhận | Thấy việc, bắt đầu | Ghi kết quả đúng quyền | Biết trạng thái và giữ bằng chứng |
| Phạm vi dùng thật đầu tiên ứng viên | S01 và kiểm tra số tiền của S02 | S02, S03 cùng kiểm tra lại khi gửi lại | S04 với cả hai cấp trong phạm vi | S05 cơ bản | S06 | S07, S08 cơ bản |
| Phần cải thiện ứng viên | Hướng dẫn nhập theo vấn đề quan sát | Hỗ trợ biết nội dung cần bổ sung rõ hơn | Cải thiện phân công theo quy tắc đã xác nhận | S09 | Làm rõ thao tác dựa trên phản hồi, vẫn đúng quyền | S10 và cách trình bày trạng thái phù hợp |
| Phần xa cần thêm bằng chứng | Kênh nhập khác nếu thật sự cần | Ngoại lệ chưa được xác nhận | Mở rộng đơn vị sau kiểm tra danh mục | Hỗ trợ tải công việc sau quan sát | Không tự thêm quyền duyệt thay | S11 hoặc thiết kế hỗ trợ khác được chọn sau kiểm chứng |

Đây là cách biểu diễn bằng bảng, không phải một công cụ có thể tự tính lịch. Những thẻ lặp trong A1/A2 thể hiện cùng kiểm soát cho lần đầu và lần sửa, không được tính công sức hai lần mà không phân rã rõ.

Các công việc hỗ trợ cần đi cùng: danh mục đơn vị và người duyệt được quản lý; phân quyền; ghi sự kiện; dữ liệu kiểm tra; hướng dẫn và đầu mối hỗ trợ. Bản đồ không được coi chúng vô giá trị chỉ vì người gửi không gọi tên.

Phạm vi đầu ứng viên đã đi từ lập phiếu tới kết quả và theo dõi tối thiểu. Nó hẹp về đơn vị hoặc tiện ích nhưng không bỏ kiểm soát. Các mục ở hàng dưới không tự là cam kết sẽ phát hành; cần mục tiêu, bằng chứng, ước lượng và người có quyền chọn.

## 9. Cắt đợt theo mục tiêu có thể chấp nhận

Một đợt có thể được mô tả bằng mục tiêu, nhóm dùng, phạm vi, điều kiện và cách đo. Một nhãn “bản đầu” hoặc “MVP” không tự cho phép bỏ điều kiện bắt buộc. Nhóm phải nói rõ bản đó dùng để học hay được phép dùng thật.

Ba đợt dưới là **ứng viên giả lập**, chưa có ngày hoặc ngân sách được cam kết:

| Đợt ứng viên | Mục tiêu | Phạm vi và câu chuyện | Bằng chứng để chấp nhận hoặc quyết định tiếp |
|---|---|---|---|
| R1. Đi trọn một luồng có kiểm soát | Người gửi trong một đơn vị thử được lập, sửa/bổ sung, nhận xử lý đúng cấp và biết kết quả; người phụ trách đối chiếu được | S01–S08 cơ bản; giới hạn một đơn vị được xác nhận, nhưng có cả phiếu dưới và từ 20 triệu cùng vai trò tương ứng | Ca đầu vào, chứng từ, ngưỡng và quyền đạt; danh mục, lịch sử, sự kiện, hướng dẫn và hỗ trợ sẵn; quyết định dùng trong phạm vi rõ |
| R2. Cải thiện công việc xử lý dựa trên kết quả R1 | Người xử lý phát hiện và nhận xử lý phiếu đang chờ tốt hơn, người gửi biết việc cần làm | Chọn S09, S10 hoặc thay đổi quy trình/hỗ trợ khác theo điểm nghẽn; không mặc định phải làm mọi thẻ | Có đường cơ sở, bộ đo chờ cùng người còn chờ, sai cấp, thiếu mốc và phản hồi vai trò; xem đủ tác động trước quyết định |
| R3. Mở rộng khi có bằng chứng và nguồn lực | Phạm vi mới vận hành được cùng kiểm soát và trách nhiệm | Thêm đơn vị hoặc kênh cần thiết, có thể cân nhắc S11; yêu cầu mở rộng phải được làm rõ | Danh mục, quyền, dữ liệu, năng lực và hỗ trợ của phần mới được xác nhận; chạy lại các ca liên quan, không tự kế thừa mọi kết luận |

Giả định “một đơn vị” chỉ để minh họa phạm vi hạn chế. Đề không cung cấp đơn vị thật, nhân sự hoặc quyền triển khai. Không nói đã có người thử hoặc đã được cho phép dùng.

R1 không phải “chỉ biểu mẫu”. Nó đi trọn kết quả trong một phạm vi hẹp. R2 không phải “chỉ báo cáo” mà là một mục tiêu công việc, có nhiều cách thực hiện. R3 không tự xảy ra ngay khi R2 giao đủ tính năng; cần điều kiện mở rộng.

Các mục tiêu chất lượng hoặc thời gian số phải được xác nhận sau khi có đường cơ sở phù hợp. Không tự đặt “chờ dưới 15 phút” hoặc “giảm 50%” như SLA của các đợt khi bài chưa cung cấp căn cứ. Có thể viết câu hỏi học hoặc mức ứng viên có nhãn, nhưng phải giữ khác với cam kết.

Một bản thử trước R1 có thể chỉ mô phỏng luồng bằng dữ liệu giả lập để kiểm tra hiểu biết. Gọi rõ nó là hoạt động học hoặc bản thử, không tính như một phát hành thật đã đạt mục tiêu đầu-cuối.

## 10. Kiểm tra đường cắt bằng cách đi qua các tình huống

Đặt từng tình huống lên bản đồ và hỏi vai trò nào có thể hoàn thành công việc, ở đâu bị chặn, ở đâu cần quay lại và bằng chứng nào được giữ.

| Tình huống | Các thẻ liên quan | Điều phải xảy ra trong phạm vi R1 |
|---|---|---|
| V01: 0 đồng, đồng thời thiếu chứng từ | S01, S02, S07, dữ liệu hỗ trợ | Dừng vì số tiền không hợp lệ trước phân cấp; người gửi biết cần sửa; không tạo cấp |
| V02: -100.000 đồng, đủ chứng từ | S01, S02, S07 | Từ chối số tiền không hợp lệ, không chọn cấp |
| V03: 12.000.000,5 đồng, đủ chứng từ | S01, S02, S07 | Từ chối phần thập phân, không làm tròn để tiếp tục |
| V04: 12.000.000 đồng, thiếu chứng từ | S01, S03, S07, S08 | Trả lại trước chọn/tạo cấp, người gửi thấy việc bổ sung; dấu vết chứng minh thứ tự |
| V05: 20.000.000 đồng, thiếu chứng từ | S01, S03, S07, S08 | Chưa chọn giám đốc chỉ vì đúng ngưỡng; trả lại bổ sung trước |
| V06: 19.999.999 đồng, đủ chứng từ | S01, S04–S08 | Giao trưởng bộ phận đúng danh mục; bắt đầu, quyết định và theo dõi theo quyền |
| V07: 20.000.000 đồng, đủ chứng từ | S01, S04–S08 | Giao giám đốc; kiểm tra chính giá trị ngưỡng, không chỉ “trên 20” |
| V08: 20.000.001 đồng, đủ chứng từ | S01, S04–S08 | Giao giám đốc, giữ dữ liệu và quyền tương ứng |
| V09: sau trả lại vì thiếu chứng từ, số tiền đổi từ 12 lên 21 triệu và nay đủ chứng từ | S02–S04, S07, S08 | Theo giả định gửi lại của bài, kiểm tra lại dữ liệu hiện tại và chọn giám đốc; không tái dùng một cấp đã tính trước khi đủ điều kiện |

V09 là tình huống mở rộng giả lập để kiểm tra vòng gửi lại. Đề gốc không nêu cơ chế phiên bản phiếu cụ thể; thiết kế cần được xác nhận, nhưng phải biết lần kiểm tra và dữ liệu nào tạo phân cấp hiện tại.

Với V04–V05, cần kiểm tra dữ liệu hoặc sự kiện, không chỉ ảnh màn hình cuối. Với V06–V08, chọn đúng cấp chưa chứng minh người không có quyền bị chặn ghi quyết định. Phải thêm ca quyền theo phân công đã được xác nhận.

Nếu đi V04 mà không có thẻ giúp người gửi hiểu và bổ sung, bản đồ có khoảng trống ở A2. Nếu đi V07 mà giám đốc chưa có cách nhận và xử lý, bản đầu chưa đi trọn phạm vi đã nói. Nếu người gửi không có cách biết kết quả cho đến R2, cần xem lại R1 hoặc mục tiêu của nó, không gọi hành trình đã hoàn chỉnh chỉ vì hệ thống lưu một trạng thái.

Cách đi qua tình huống còn giúp phát hiện thẻ bị trùng hoặc phụ thuộc chưa hiện. Không cần mọi tình huống thành một thẻ riêng; cần bảo đảm tiêu chí vẫn được giữ dưới các câu chuyện liên quan.

## 11. Từ thẻ trên bản đồ tới yêu cầu đủ rõ để thực hiện

Một thẻ ngắn tạo bối cảnh; phần sắp làm cần thêm điều kiện và ví dụ. Có thể mở rộng S03 như sau:

**Nhu cầu:** người gửi có số tiền hợp lệ biết chứng từ còn thiếu, bổ sung được và chỉ sau đủ điều kiện mới được giao cấp.

**Điều kiện và quy tắc:** số tiền phải qua kiểm tra trước; chưa đủ chứng từ thì chưa chọn hoặc tạo cấp; gửi lại dùng dữ liệu hiện tại theo giả định hành trình đã xác nhận.

**Ví dụ kiểm tra:** V04, V05 và V09, cộng ca người gửi xem đúng thông tin trong phạm vi quyền.

**Bằng chứng:** đầu vào, tình trạng chứng từ, trạng thái trả lại, thời điểm hoặc thứ tự sự kiện và lịch sử tạo cấp. Cần biết việc chọn cấp chưa từng xảy ra trước bước bổ sung.

**Câu hỏi mở:** ai xác nhận đủ chứng từ theo từng loại phiếu; loại dữ liệu và cách liên kết phiên bản; nội dung thông báo cần hiển thị. Đề chưa trả lời toàn bộ nên cần người có thẩm quyền xác nhận, không tự dựng chính sách.

Công việc kỹ thuật bên dưới có thể gồm trường dữ liệu, điều kiện luồng, ghi lịch sử, giao diện và kiểm tra. Những phần đó không thay câu chuyện người dùng trên bản đồ; chúng giải thích cách thực hiện và ước lượng.

Đối với S08, phải viết công thức số đo và tập dữ liệu, không chỉ “có dashboard”. Đối với S05–S06, cần vai trò cùng hành vi được phép, không chỉ tên người duyệt hiển thị. Mỗi phần có mức chi tiết phù hợp trước khi xây và trước nghiệm thu.

Một thẻ có thể được cấu hình hoặc xây theo cách khác sau làm rõ. Giữ mục tiêu và điều kiện, đánh giá cách thực hiện phù hợp thay vì khóa thiết kế quá sớm từ tên một tính năng.

## 12. Ghi công việc hỗ trợ và phụ thuộc để đợt thực sự khả thi

Bản đồ cần liên kết với kế hoạch thực hiện:

| Phụ thuộc | Thẻ chịu ảnh hưởng | Điều kiện cần có |
|---|---|---|
| Quy tắc và trách nhiệm được thống nhất | S02–S06, S08 | Định nghĩa số tiền, chứng từ, ngưỡng, vai trò và ngoại lệ đúng phạm vi |
| Danh mục người nhận và đơn vị | S04–S06, S09 | Mã, trạng thái, người quản lý và cách cập nhật được xác nhận |
| Phân quyền và tài khoản | S05–S08, các tiện ích sau | Xem đúng và thao tác đúng; không suy quyền duyệt từ quyền theo dõi |
| Sự kiện và lịch sử | S05, S08–S11 | Mã phiếu, lần giao đầu, sửa cấp, bắt đầu, quyết định và trạng thái dữ liệu |
| Kiểm tra tích hợp | Toàn phạm vi R1 | Các điểm nối giữ đúng thứ tự, dữ liệu và quyền; không chỉ từng màn hình đạt |
| Hướng dẫn, hỗ trợ và người vận hành | R1 và phần mở rộng | Người dùng biết làm, người xử lý lỗi và duy trì danh mục rõ |

Một bản mẫu S09 có thể được làm sớm với dữ liệu giả lập. Nó chưa là một bộ lọc vận hành có dữ liệu đúng. Trước khi sử dụng cần có sự kiện, quyền và danh mục tương ứng.

Ước lượng nên tính cả công việc hỗ trợ cần thiết của phạm vi được chọn. Không chỉ đếm số thẻ người dùng rồi loại chi phí dữ liệu, kiểm tra và hướng dẫn khỏi kế hoạch. Không cộng lặp cùng một sự kiện nền dưới nhiều câu chuyện mà không phân rã rõ.

Nếu năng lực không đủ cho R1, hãy thu hẹp số đối tượng hoặc loại bỏ tiện ích không bắt buộc, điều chỉnh thời gian/nguồn lực, hoặc tiếp tục bản thử giới hạn để học. Mọi phạm vi mới phải có điều kiện chấp nhận tương ứng. Không tự bỏ kiểm tra chứng từ, cấp hoặc quyền chỉ để đường cắt trông vừa sức.

Một đợt có thể giao ít thẻ hơn nhưng tạo kết quả hoàn chỉnh, có bằng chứng. Ngược lại, giao nhiều thẻ ở cột đầu vẫn chưa đủ nếu điểm bàn giao không hoạt động.

## 13. Đo mục tiêu đợt phát hành bằng dữ liệu đúng nghĩa

### 13.1. Chờ và hàng chờ

**Thời gian chờ của phiếu đã bắt đầu = thời điểm bắt đầu xử lý thực tế − thời điểm giao vào hàng duyệt lần đầu.**

Khi sửa cấp, giữ mốc giao đầu. Nếu đo từng chặng, định nghĩa chỉ số khác. Không dùng hoàn tất thay bắt đầu.

Phiếu chưa bắt đầu cần báo số lượng và tuổi hàng chờ tại mốc chốt. Phiếu đã bắt đầu nhưng thiếu mốc là dữ liệu thiếu, không phải chưa bắt đầu. Không gán cả hai thời gian chờ bằng 0. Thời gian lập hoặc bổ sung chứng từ trước khi đủ điều kiện giao hàng chờ cần đo riêng nếu đánh giá toàn trình.

### 13.2. Sai cấp và đầu vào

**Tỷ lệ sai cấp = số phiếu đủ điều kiện giao sai cấp ở lần đầu / số phiếu đủ điều kiện đã giao lần đầu.**

Đủ điều kiện là số tiền nguyên dương và đủ chứng từ; mỗi mã phiếu tính một lần. Sửa đúng sau đó không xóa lỗi đầu tiên. Giao phiếu chưa hợp lệ hoặc thiếu chứng từ là lỗi kiểm soát đầu vào, báo riêng và không nằm trong mẫu số trên. Mẫu số bằng 0 thì tỷ lệ chưa xác định, không ghi 0%.

### 13.3. Nhật ký minh họa độc lập

Dữ liệu dưới chỉ để luyện đọc chỉ số, **không phải kết quả đã phát hành R1, R2 hoặc đã dùng bản đồ trên**. Mọi mốc cùng ngày, tính phút lịch, chốt 10:00. Sáu mã phiếu duy nhất được gửi trong [08:00, 09:00). Dấu “—” được giải thích bằng trạng thái, không phải giá trị 0.

| Phiếu | Số tiền, đồng | Chứng từ | Cấp giao đầu | Giao đầu | Bắt đầu | Trạng thái tại mốc chốt |
|---|---:|---|---|---|---|---|
| D01 | 12.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 | Đã bắt đầu |
| D02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:05 | 09:30 | Sửa giám đốc 09:15 rồi bắt đầu |
| D03 | 25.000.000 | Đủ | Giám đốc | 09:10 | — | Chưa bắt đầu |
| D04 | 18.000.000 | Đủ | Trưởng bộ phận | 09:20 | — | Xác nhận đã bắt đầu nhưng thiếu mốc |
| D05 | 12.000.000 | Thiếu | Giám đốc | 09:25 | — | Chưa bắt đầu; bị giao khi thiếu chứng từ |
| D06 | 0 | Thiếu | — | — | — | Dừng sửa số tiền, chưa chọn cấp |

Kết quả đối chiếu:

- D01–D04 là bốn phiếu đủ điều kiện đã giao; D02 sai ở lần giao đầu. Sai cấp **1/4 = 25%**.
- D01 chờ 10 phút; D02 chờ 25 phút tính từ 09:05. Trung bình **hai phiếu đủ điều kiện có đủ mốc** là **17,5 phút**.
- D03 là một phiếu đủ điều kiện chưa bắt đầu, tuổi chờ **50 phút** tại mốc 10:00.
- D04 là một phiếu đủ điều kiện đã bắt đầu nhưng thiếu mốc; không gán 0 và không coi chưa bắt đầu.
- D05 là một lỗi giao phiếu thiếu chứng từ, báo riêng; D06 chưa hợp lệ về số tiền và chưa được giao.

Một báo cáo chỉ ghi 17,5 phút sẽ bỏ mất dữ liệu cần cho mục tiêu R2. Một báo cáo chỉ dùng cấp hiện tại sẽ xóa lỗi ban đầu của D02. Các thẻ S05 và S08 phải giữ những yêu cầu dữ liệu đó ngay từ phạm vi nền, không chờ đến khi muốn làm màn hình đẹp hơn mới tìm mốc.

Không ngoại suy mẫu này thành lợi ích năm hoặc tác động của một tính năng. Không lấy chờ nhân đơn giá nhân sự vì chưa đo thời gian người làm việc. Nếu muốn đối soát bằng SQL, cần lược đồ và dữ liệu nguồn thật; bài không cung cấp để tuyên bố đã thực hiện truy vấn.

## 14. Dùng phản hồi để cập nhật bản đồ, không chỉ thêm thẻ

Sau một bản thử hoặc một đợt dùng có phạm vi, cần hỏi:

1. Người dùng đã đi trọn mục tiêu chưa, ở đâu phải làm ngoài hệ thống?
2. Bản đồ bỏ sót vai trò, vòng quay, ngoại lệ hoặc điều kiện nào?
3. Các kiểm soát và dữ liệu có đúng ở điểm bàn giao không?
4. Hạng mục đã giao có được dùng đúng và tạo kết quả mong đợi không?
5. Cần giữ mục tiêu nhưng đổi cách làm, hay mục tiêu/phạm vi cần người có thẩm quyền xác nhận lại?

Ví dụ giả lập: bản đồ đã có thông báo, nhưng người duyệt biết phiếu đang chờ mà không có khả năng xử lý đúng lúc. Thêm một loại thông báo nữa chưa chắc giúp. Có thể cần xem công việc, tải, trách nhiệm hoặc cách phân công được phép. Đó là giả thuyết điều tra, chưa phải kết luận từ nhật ký mẫu.

Nếu phát hiện thiếu đường gửi lại, bổ sung thẻ hoặc điều kiện ở A2 cùng kiểm tra dữ liệu hiện tại. Nếu phát hiện nguồn chưa ghi bắt đầu, cần thay cách ghi sự kiện, không chỉ thêm một thẻ báo cáo. Nếu đơn vị mới có danh mục và quyền khác, cập nhật phụ thuộc cùng bộ nghiệm thu trước mở rộng.

Giữ phiên bản, lý do thay đổi, bằng chứng và người xác nhận. Phân biệt lỗi so với quy tắc đã có với nhu cầu mới cần ưu tiên. Không đổi đường cắt sau khi xem kết quả rồi trình bày như phạm vi ban đầu đã đạt.

Một thẻ bị lùi không mặc định sẽ được làm đợt sau. Xem lại mục tiêu, bằng chứng và nguồn lực trước khi giữ nó. Một thẻ được đổi tên hoặc chuyển cột không tự làm Gap biến mất.

## 15. Điều phối buổi lập bản đồ

Một cách tổ chức có thể gồm:

- Trước buổi: chốt câu hỏi quyết định, phạm vi, người có kinh nghiệm công việc và dữ kiện đã có.
- Mở đầu: nêu mục tiêu người dùng và điều kiện không đánh đổi; phân biệt thông tin thật, giả định và câu hỏi.
- Dựng khung: kể một hành trình rồi thêm vai trò bàn giao, vòng sửa và điểm theo dõi xuyên suốt.
- Đi sâu: thêm nhiệm vụ, câu chuyện và ngoại lệ; ghi thẻ cần làm rõ thay vì tranh luận thiết kế chưa cần.
- Cắt phạm vi: đặt mục tiêu từng đợt, thử đi trọn các tình huống và kiểm tra phần hỗ trợ.
- Kiểm tra khả thi: đội làm việc xác nhận phụ thuộc, ước lượng, năng lực và điều kiện trước dùng.
- Kết thúc: lưu bản đồ, quyết định, người xử lý câu hỏi mở và thời điểm xem lại.

Không có một độ dài buổi hoặc số thẻ chuẩn cần áp cho mọi đội. Cần đủ các vai trò ảnh hưởng tới quyết định, không nhất thiết mọi người luôn tham gia mọi chi tiết. Người có kinh nghiệm thực tế có thể chỉ ra đường vòng mà mô tả chính thức chưa có; cần ghi nhận và xác minh, không tự coi mọi đường vòng là đúng chính sách.

Khi dùng bảng trực tuyến hoặc thẻ giấy, cần giữ mã và chú giải để người vắng buổi vẫn đọc được. Màu sắc có thể hỗ trợ phân loại vai trò, trạng thái hoặc đợt, nhưng phải có chữ và quy ước rõ. Không dùng cùng một màu cho ba ý nghĩa mà không ai biết thẻ đang nói gì.

Nếu bất đồng, ghi điều cần quyết định và thẩm quyền tương ứng. Bỏ phiếu có thể giúp thảo luận sở thích, nhưng không thay quyền xác nhận quy tắc duyệt. Số người thích một tiện ích không bù cho kiểm soát bắt buộc.

## 16. Bài tập thực hành

Phần này là đề bài. Hãy hoàn thành trước khi xem phần tự đối chiếu ở mục 17. Các tình huống đều giả lập, không cần tra cứu sản phẩm thật.

### Bài tập 1 — Dựng khung hành trình

Từ mục tiêu “người gửi có phiếu được xử lý đúng thẩm quyền và biết kết quả”, lập các hoạt động lớn, vai trò và điểm bàn giao. Phải có đường sửa/bổ sung, sự kiện giao/bắt đầu/quyết định và hoạt động theo dõi xuyên suốt.

Nêu vì sao A2 không là bước bắt buộc cho mọi phiếu và A6 không chỉ xảy ra sau quyết định.

### Bài tập 2 — Phân biệt mức thẻ

Phân loại các mục sau thành hoạt động lớn, nhiệm vụ/câu chuyện hoặc công việc thực hiện. Viết lại một mục nếu thiếu mục tiêu người dùng:

1. Nhận và bắt đầu xử lý phiếu.
2. Người gửi biết phiếu thiếu chứng từ để bổ sung trước khi có cấp duyệt.
3. Thêm cột lưu mã sự kiện bắt đầu theo thiết kế đã xác nhận.
4. “Làm toàn bộ API, rồi làm toàn bộ màn hình, rồi mới có duyệt.”

Vì sao cấu trúc số 4 chưa phải khung hành trình để chọn một đợt đi trọn?

### Bài tập 3 — Cắt phạm vi đầu

Một nhóm muốn R1 chỉ gồm S01, S04 và S10: nhập phiếu, chọn cấp, gửi thông báo. S02, S03, S05–S08 sẽ làm đợt sau.

Hãy nêu khoảng trống so với mục tiêu và quy tắc. Đề xuất một phạm vi R1 hẹp nhưng đi trọn, chỉ ra những phần có thể lùi và điều kiện trước dùng thật. Không tự đặt ngày hoặc ngân sách.

### Bài tập 4 — Đi qua ngoại lệ

Dùng V03, V05, V07 và V09. Với mỗi ca, chỉ ra câu chuyện cần có, kết quả kỳ vọng và bằng chứng giúp biết thứ tự đúng. Có được tạo cấp cho V05 rồi xóa khi trả lại không?

Nếu bản đồ không có đường gửi lại theo dữ liệu mới, phải cập nhật những gì?

### Bài tập 5 — Từ thẻ tới nghiệm thu

Mở rộng S05 và S08 thành yêu cầu đủ rõ để kiểm tra. Phải có vai trò, sự kiện bắt đầu thực tế, trường hợp chưa bắt đầu, dữ liệu thiếu và cấp giao đầu. Phân biệt dữ liệu cần cho số đo với giao diện hiển thị nâng cao.

Không tự lấy mốc hoàn tất thay bắt đầu hoặc tự tạo một chính sách quyền chưa có.

### Bài tập 6 — Đọc nhật ký độc lập

Dùng D01–D06 ở mục 13 để tính sai cấp, chờ trung bình đúng nhóm, tuổi hàng chờ, số thiếu mốc và lỗi đầu vào. Nêu các câu chuyện hoặc công việc hỗ trợ nào cần giữ các dữ kiện này.

Mẫu đó có chứng minh R2 đã giảm chờ hay bản đồ đã tạo hiệu quả không? Nêu giới hạn.

### Bài tập 7 — Phụ thuộc và lịch

S09 được ưu tiên cao nhưng dữ liệu bắt đầu và lịch sử ở S08 chưa được ghi nhận đúng. Có thể làm bản mẫu S09 sớm không? Có được đưa vào dùng và công bố kết quả ngay không?

Giải thích vì sao thứ tự cột hành trình không tự là thứ tự xây kỹ thuật, nhưng cũng không làm phụ thuộc dữ liệu biến mất.

### Bài tập 8 — Cập nhật theo mục tiêu

Sau một đợt dùng được phép, người duyệt cho biết thông báo đủ nhưng thiếu người nhận trong vài thời điểm. Chưa có dữ liệu xác minh nguyên nhân. Hãy đề xuất câu hỏi và bằng chứng cần thu, cách cập nhật giả thuyết R2, điều kiện xem lại phạm vi và cách tránh tự thêm tính năng thông báo như lời giải mặc định.

## 17. Gợi ý tự đối chiếu

### Bài tập 1

Khung có thể dùng A1–A6: chuẩn bị/gửi, sửa/bổ sung có điều kiện, giao đúng trách nhiệm, nhận/bắt đầu, ghi quyết định, theo dõi/đối chiếu. Phải thấy người gửi, vai trò kiểm tra, hai cấp duyệt và người phụ trách dữ liệu/quy trình theo phạm vi giả lập.

A2 chỉ xuất hiện khi dữ liệu cần sửa hoặc thiếu; sau gửi lại phải kiểm tra điều kiện hiện tại. A6 diễn ra trong lúc chờ và sau quyết định, không chỉ là bước cuối. Quản lý danh mục và quyền là hoạt động hỗ trợ, không phải mỗi phiếu luôn phải đi cập nhật danh mục một lần.

### Bài tập 2

1. Hoạt động lớn trong hành trình.
2. Câu chuyện có tác nhân, nhu cầu và bối cảnh; cần ví dụ và dấu vết để nghiệm thu.
3. Công việc thực hiện phục vụ dữ liệu sự kiện, cần liên kết tới S05/S08 và thiết kế.
4. Cách chia tầng kỹ thuật, chưa cho thấy người dùng đi trọn công việc hoặc điều kiện phát hành. Có thể cần các tầng đó, nhưng phải liên kết chúng với câu chuyện, phụ thuộc và một phạm vi đầu-cuối.

Không coi công việc kỹ thuật vô giá trị; chỉ cần đặt nó đúng lớp và tính đủ trong phạm vi.

### Bài tập 3

Phạm vi đề xuất thiếu kiểm tra số tiền, chứng từ, đường sửa, quyền/bắt đầu/ghi quyết định, trạng thái tối thiểu và dữ liệu đối chiếu. Có thông báo không làm người dùng đạt mục tiêu nếu chưa có đúng quyết định hoặc luồng đã phân cấp sai điều kiện.

R1 có thể giới hạn một đơn vị được chấp nhận nhưng giữ S01–S08 cơ bản, có cả hai cấp cần cho loại phiếu trong phạm vi, danh mục, dữ liệu, quyền, hướng dẫn và hỗ trợ. S09–S11 có thể lùi nếu nhu cầu và cách cơ bản được chấp nhận. Bản thử giới hạn có thể làm sớm để học; luồng thật chỉ dùng khi đủ kiểm soát và quyết định sẵn sàng.

### Bài tập 4

V03 cần S02 chặn phần thập phân, không làm tròn. V05 cần S03 trả lại trước chọn/tạo cấp, không tạo giám đốc rồi xóa. V07 cần S04 giao giám đốc đúng ngưỡng cùng S05–S08 cho phần đi trọn. V09 cần đường bổ sung, kiểm tra lại dữ liệu mới và phân cấp 21 triệu sang giám đốc.

Giữ đầu vào, trạng thái, dấu vết hoặc lịch sử liên quan theo phiên bản. Nếu thiếu đường gửi lại, cập nhật nhiệm vụ A2, câu chuyện, quy tắc và dữ liệu phiên bản cần xác nhận, ca nghiệm thu và phạm vi đợt. Không chỉ thêm một mũi tên trên bảng rồi bỏ qua tác động tới cấu hình hoặc dữ liệu.

### Bài tập 5

S05 cần xác nhận người nào xem phần việc và người nào được ghi bắt đầu; sự kiện phải đại diện bắt đầu xử lý thực tế, không tùy ý lấy mọi lần mở màn hình. Thử vai trò được phép/không được phép theo quyền đã được chủ quy trình xác nhận.

S08 cần mã phiếu, điều kiện hợp lệ, cấp giao đầu, lịch sử sửa, mốc giao đầu, mốc bắt đầu nếu đã bắt đầu, trạng thái chưa bắt đầu và đã bắt đầu nhưng thiếu mốc. Đối chiếu công thức và tập phiếu, không gán thiếu bằng 0 hoặc dùng hoàn tất thay thế.

Dữ liệu đó là nền để kiểm chứng; bộ lọc hoặc đồ họa nâng cao là cách hiển thị có thể thêm sau. Chưa có chính sách cụ thể thì ghi cần xác nhận, không tự tạo quyền duyệt thay.

### Bài tập 6

D01–D04 là bốn phiếu đủ điều kiện đã giao, D02 sai lần đầu nên 1/4 = 25%. D01 chờ 10 phút; D02 chờ 25 phút từ 09:05; trung bình hai phiếu có đủ mốc là 17,5 phút.

D03 là một phiếu đủ điều kiện chưa bắt đầu, tuổi chờ 50 phút. D04 là một phiếu đã bắt đầu nhưng thiếu mốc. D05 là một lỗi giao phiếu thiếu chứng từ, báo riêng; D06 chưa hợp lệ và chưa giao. Không xóa lỗi D02 sau sửa, không gán 0 cho D04 hoặc tính D05 vào mẫu số.

S02–S06 cùng công việc dữ liệu phải tạo đúng sự kiện; S08 giữ và đối chiếu. Mẫu độc lập không có so sánh trước/sau hoặc thiết kế xác định tác động, nên chưa chứng minh R2 hay hiệu quả bản đồ. Trung bình cũng chưa bao quát nhóm đang chờ và dữ liệu thiếu.

### Bài tập 7

Có thể làm bản mẫu S09 với dữ liệu giả lập theo định nghĩa đã chốt để học về cách tìm hàng chờ, ghi rõ giới hạn. Trước dùng và công bố kết quả, cần nguồn thật ghi đúng, quyền, mã, lịch sử và phép đối chiếu.

Các cột mô tả hành trình người dùng, không buộc mọi phần kỹ thuật phải xây tuần tự. Nhưng kết quả S09 vẫn phụ thuộc dữ liệu và quyền. Làm song song không thay thế tích hợp và nghiệm thu.

### Bài tập 8

Cần xem phiếu nào chờ, lịch nhận việc, danh mục, quyền, tải, số người sẵn có, việc chuyển hoặc thay người có được cho phép không và dữ liệu sự kiện có đúng không. Phản hồi là đầu mối điều tra, chưa chứng minh chắc thiếu người là nguyên nhân duy nhất.

Giữ mục tiêu R2 về phát hiện và xử lý chờ, nhưng xem lại giả thuyết cách hỗ trợ: có thể là phân công, trách nhiệm hoặc năng lực thay vì thêm thông báo. Ghi phần cần làm rõ, người có quyền xác nhận, tác động phạm vi và tiêu chí đo lại. Không đổi quyền hoặc hứa thêm nhân sự khi chưa có quyết định.

## 18. Những lỗi thường gặp khi dùng bản đồ câu chuyện

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Bắt đầu từ danh sách tính năng không có mục tiêu | Không biết khoảng trống công việc và giá trị đợt | Chốt người dùng, kết quả, bắt đầu/kết thúc và ràng buộc |
| Khung chỉ có tầng kỹ thuật | Không thấy người dùng đi trọn | Dựng hoạt động và điểm bàn giao; liên kết công việc kỹ thuật bên dưới |
| Chỉ kể luồng thuận lợi | Bỏ đường sửa, trả lại, thiếu quyền hoặc thiếu dữ liệu | Đi qua ngoại lệ và giá trị biên |
| Phát hành nguyên một cột trước | Có nhiều phần đã xây nhưng chưa tạo kết quả đầu-cuối | Cắt ngang đủ hành trình trong một phạm vi hẹp |
| Lùi kiểm soát để gọi bản đầu tối thiểu | Luồng dùng thật sai nghiệp vụ | Giữ điều kiện bắt buộc; tách bản học với phát hành được phép |
| Chỉ dùng vai trò người gửi | Bỏ điểm nhận, bắt đầu, quyết định và trách nhiệm duy trì | Thêm vai trò cùng dòng giá trị và hoạt động hỗ trợ |
| Đếm thẻ thay kết quả | Nhiều tính năng hoàn thành nhưng người dùng vẫn bị chặn | Gắn mỗi đợt với mục tiêu và bằng chứng |
| Bỏ công việc nền vì ít người thấy | Thiếu dữ liệu, quyền và hỗ trợ | Liên kết phụ thuộc, tính đủ công sức |
| Coi hàng dưới chắc chắn là đợt sau | Hứa công việc chưa có bằng chứng hoặc nguồn lực | Giữ trạng thái ứng viên và điều kiện xem lại |
| Coi mũi tên hành trình là lịch kỹ thuật | Bỏ cơ hội song song hoặc ghép sai phụ thuộc | Có kế hoạch thực hiện riêng, kiểm tra điểm tích hợp |

## 19. Hồ sơ tối thiểu để bản đồ tiếp tục hữu ích

Có thể giữ một bộ hiện vật ngắn:

| Hiện vật | Nội dung cần có |
|---|---|
| Mục tiêu và phạm vi | Hành trình, vai trò, ranh giới, điều kiện không đánh đổi |
| Bản đồ có chú giải | Hoạt động, nhiệm vụ, mã câu chuyện, ngoại lệ và điểm xuyên suốt |
| Mục tiêu từng đợt | Đối tượng, kết quả, thẻ được chọn, phần bị lùi, điều kiện chấp nhận |
| Chi tiết phần sắp làm | Quy tắc, dữ liệu, quyền, ví dụ và câu hỏi cần xác nhận |
| Phụ thuộc và công việc nền | Danh mục, sự kiện, kỹ thuật, hướng dẫn, hỗ trợ và nguồn lực |
| Bằng chứng và số đo | Ca thử, hiện vật, định nghĩa chỉ số, tập phiếu, mốc và giới hạn |
| Lịch sử quyết định | Phiên bản, lý do đổi, người xác nhận và khi xem lại |

Bản đồ không cần chứa mọi chi tiết trên cùng một mặt. Nó cần dẫn được tới hiện vật phù hợp mà vẫn giữ bức tranh công việc chung. Khi mỗi đợt có một mục tiêu đi trọn, kiểm soát được giữ và câu chuyện dẫn tới bằng chứng, BA có thể hỗ trợ đội lựa chọn phạm vi có ý nghĩa, phát hiện khoảng trống và điều chỉnh cách làm theo kết quả sử dụng.
