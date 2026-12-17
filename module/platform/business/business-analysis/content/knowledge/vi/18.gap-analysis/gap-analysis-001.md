# Đối chiếu As-Is và To-Be theo năng lực, quy trình, con người và công nghệ

Một nhóm đã vẽ quy trình hiện tại và quy trình mục tiêu. Sơ đồ mới có ít bước hơn, một cổng điện tử và một bảng theo dõi. Nhóm kết luận rằng chênh lệch chính là “chưa có phần mềm mới”. Tuy nhiên, người xác nhận chứng từ chưa được phân công, ngưỡng cấp duyệt trong công cụ đang sai và dữ liệu không giữ được lần chọn cấp đầu tiên. Cài phần mềm chưa chắc khắc phục cả ba vấn đề.

Phân tích chênh lệch giúp BA trả lời: **so với điều cần đạt, tổ chức hiện còn thiếu hoặc chưa đáp ứng điều gì, bằng chứng nào cho thấy điều đó và những thành phần nào phải thay đổi cùng nhau?** Bài học tập trung vào cách đối chiếu As-Is và To-Be theo bốn góc nhìn: năng lực, quy trình, con người và công nghệ. Thông tin, dữ liệu và kiểm soát được xem xuyên suốt các góc nhìn để tránh bỏ sót yếu tố quyết định kết quả.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Thiết lập phạm vi và tiêu chí chung để hai trạng thái thực sự so sánh được.
- Phân biệt năng lực nghiệp vụ với quy trình, kỹ năng cá nhân và chức năng phần mềm.
- Viết chênh lệch có đầu hiện trạng, đầu mục tiêu, bằng chứng và tác động rõ ràng.
- Tách chênh lệch đã chứng minh khỏi giả thuyết nguyên nhân, phương án xử lý và thông tin còn thiếu.
- Lập ma trận đối chiếu, nhận diện phụ thuộc và nêu bằng chứng cần có để xác nhận chênh lệch đã được khắc phục.
- Tránh kết luận công nghệ là toàn bộ giải pháp hoặc dùng số đo không tương thích để tuyên bố cải thiện.

Tình huống chính là quy trình phiếu với quy tắc tiền, chứng từ và cấp duyệt được cung cấp. Mô tả As-Is, nguồn bằng chứng mẫu, vai trò và điều kiện mục tiêu bổ sung trong bài là **dữ liệu giả lập hoặc đề xuất học tập**. Chúng không mô tả một tổ chức đã được khảo sát thật.

## 2. As-Is, To-Be và chênh lệch

**As-Is** mô tả cách tổ chức đang hoạt động trong một phạm vi và thời điểm xác định: công việc thực hiện thế nào, ai làm, thông tin nào được dùng, công cụ hỗ trợ ra sao và kết quả quan sát được là gì.

**To-Be** mô tả điều kiện cần đạt để đáp ứng nhu cầu: kết quả mong muốn, quy tắc phải giữ, năng lực cần có và cách vận hành mục tiêu trong phạm vi đã thống nhất. To-Be có thể là đề xuất, đang chờ xác nhận hoặc đã được người có thẩm quyền xác nhận; cần ghi rõ trạng thái.

**Chênh lệch** là khác biệt có ý nghĩa giữa hai trạng thái được đối chiếu theo cùng tiêu chí. Khác biệt có thể là thiếu, chưa đủ, sai, không nhất quán hoặc có phần việc không còn cần thiết. Không phải mọi thay đổi hình thức đều tạo ra một chênh lệch nghiệp vụ cần xử lý.

IIBA mô tả việc xác định hiện trạng, mục tiêu và so sánh hai trạng thái để tìm khác biệt trong quy trình, công nghệ, kỹ năng, dữ liệu hoặc các khía cạnh liên quan. Việc đề xuất hành động, lập kế hoạch và theo dõi là các bước tiếp nối; cần giữ sự phân biệt giữa phát hiện và giải pháp. [IIBA — How to Perform Gap Analysis](https://www.iiba.org/contentassets/e5b5140b6c5649279eeddb7046db2a7c/how-to-perform-gap-analysis-infographic-detailed.pdf).

Có thể dùng cách diễn đạt trực quan:

```text
Điều kiện mục tiêu cần đạt
          đối chiếu với
Điều kiện hiện tại đã được xác minh
                 ↓
Khác biệt + bằng chứng + tác động + giới hạn kết luận
```

Không phải lúc nào “To-Be trừ As-Is” cũng là phép trừ số học. Có thể trừ hai số đo tương thích, nhưng không thể lấy “có cổng điện tử” trừ “dùng email”, hoặc trừ hai nhãn mức trưởng thành để suy ra công sức thay đổi.

### 2.1. Năm nội dung cần giữ riêng

| Nội dung | Câu hỏi | Ví dụ giả lập |
|---|---|---|
| Chênh lệch | Điều gì hiện chưa đáp ứng mục tiêu? | Phiếu đúng 20 triệu đồng đang được chọn trưởng bộ phận thay vì giám đốc |
| Triệu chứng/tác động | Điều gì xảy ra vì hoặc cùng với vấn đề đó? | Phiếu phải sửa cấp và chuyển lại; ảnh hưởng cụ thể cần đo |
| Giả thuyết nguyên nhân | Vì sao có thể xảy ra? | Có thể biểu thức cấu hình dùng dấu ≤ thay cho < |
| Hướng xử lý | Có thể thay đổi gì? | Xác minh và sửa cấu hình; hướng dẫn vận hành; đối chiếu phiếu bị ảnh hưởng |
| Bằng chứng khắc phục | Làm sao biết đã đáp ứng mục tiêu? | Ca 19.999.999 và 20.000.000 đồng đủ chứng từ cho kết quả đúng, có dấu vết |

Một lỗi định tuyến quan sát được đủ chứng minh trường hợp đó không đáp ứng quy tắc. Nó chưa chứng minh mọi người đều thiếu kỹ năng, mọi phiếu đều sai hoặc bắt buộc phải thay toàn bộ hệ thống.

### 2.2. Chưa biết không đồng nghĩa không có

Nếu chưa tìm thấy hồ sơ đào tạo, kết luận phù hợp là “chưa có đủ bằng chứng về khả năng thực hiện của nhóm trong phạm vi đã kiểm tra”. Không tự đổi thành “nhân viên không có năng lực”. Nếu chưa được xem cấu hình một chức năng, chưa thể khẳng định hệ thống không hỗ trợ chức năng đó.

Ngược lại, khi đã xác minh nguồn có thẩm quyền hoặc đã quan sát điều kiện thiếu cụ thể, có thể ghi một chênh lệch xác nhận. Ví dụ nhật ký được kiểm tra không lưu cấp lần đầu, trong khi To-Be cần đối chiếu lần đầu, là một chênh lệch về dấu vết trên nguồn đã kiểm tra. Cần ghi giới hạn nếu còn nguồn khác chưa được rà soát.

## 3. Hiểu đúng bốn góc nhìn đối chiếu

### 3.1. Năng lực: tổ chức cần có khả năng gì?

**Năng lực nghiệp vụ** là khả năng của tổ chức để đạt một kết quả hoặc thực hiện một chức năng nghiệp vụ. Ví dụ: tiếp nhận phiếu đủ điều kiện, định tuyến đúng thẩm quyền, quản lý công việc chờ và đo chất lượng định tuyến.

Năng lực không chỉ là kỹ năng của một người và không đồng nghĩa tên một ứng dụng. Nó được tạo bởi sự kết hợp của con người, quy trình, thông tin và công nghệ. APQC phân biệt năng lực như khả năng đạt mục tiêu với quy trình như chuỗi hoạt động biến đầu vào thành kết quả; các yếu tố hỗ trợ có thể dùng chung cho nhiều năng lực. [APQC — Process Framework and Capability Model](https://www.apqc.org/What-Is-the-Difference-Between-a-Process-Framework-and-a-Capability-Model).

Ở góc nhìn này, hỏi:

- Năng lực đã tồn tại chưa, đang hoạt động với phạm vi nào?
- Có đạt mức chất lượng, quy mô, khả năng giải thích và khả năng vận hành cần thiết không?
- Năng lực cần bổ sung mới, tăng cường, giữ nguyên hay ngừng sử dụng?
- Những quy trình, vai trò, dữ liệu và công cụ nào cùng tạo ra năng lực đó?

Ví dụ “định tuyến đúng thẩm quyền” có thể đã có nhưng chưa ổn định ở điểm ranh giới. Khi đó chênh lệch là mức thực hiện chưa đạt, không phải năng lực hoàn toàn chưa tồn tại. Đổi tên năng lực thành “định tuyến thông minh” không tự chứng minh giá trị mới.

### 3.2. Quy trình: công việc đi qua điều kiện và bàn giao nào?

Đối chiếu trình tự hoạt động, điều kiện đầu vào/đầu ra, điểm quyết định, luồng bổ sung, trách nhiệm khi bàn giao và ngoại lệ. Cần xem cả cách làm thực tế lẫn cách làm được văn bản quy định.

Câu hỏi trọng tâm gồm: kiểm tra nào đang bị bỏ qua; bước nào lặp không cần thiết; đầu ra có dùng được cho bước sau; công việc có thể bị kẹt ở đâu; điều kiện kết thúc hoặc quay lại được hiểu thế nào?

Một quy trình có ít bước hơn chưa chắc tốt hơn. Bỏ kiểm tra chứng từ làm giảm số bước nhưng vi phạm điều kiện bắt buộc. Ngược lại, thêm một trạng thái rõ cho kết quả chưa xác định có thể tăng số ô trên sơ đồ nhưng giúp tránh chuyển sai.

### 3.3. Con người: ai có quyền, biết cách và có thời gian làm?

Đối chiếu vai trò, trách nhiệm, quyền quyết định, kiến thức/kỹ năng, công suất, khả năng tiếp nhận ngoại lệ và nhu cầu thay đổi cách làm. Không quy mọi chênh lệch về cá nhân.

Cần tách:

- **Chưa rõ trách nhiệm:** chưa ai được giao nhận việc.
- **Thiếu quyền:** người đã nhận nhưng không được phép hành động cần thiết.
- **Thiếu kỹ năng/kiến thức:** cần bằng chứng qua việc thực hiện hoặc đánh giá phù hợp.
- **Thiếu công suất:** có thể làm đúng nhưng số việc vượt thời gian/nguồn lực có sẵn.
- **Khó sử dụng hoặc thiếu thông tin:** người có kỹ năng vẫn không thể làm tốt do thiết kế hỗ trợ chưa phù hợp.

Đào tạo không tự khắc phục một cấu hình sai. Phân công thêm người không tự làm rõ một chính sách mâu thuẫn. Có tên trong ma trận trách nhiệm cũng chưa chứng minh người đó đủ thời gian xử lý hàng chờ.

### 3.4. Công nghệ: công cụ thực sự hỗ trợ điều kiện nào?

Đối chiếu chức năng, cấu hình, tích hợp, dữ liệu, dấu vết, phân quyền, khả năng tra cứu, khả năng phục hồi và các giới hạn vận hành. Tập trung vào kết quả cần có, thay vì chỉ so tên sản phẩm hoặc số tính năng.

Ví dụ “công cụ có chức năng lịch sử” chưa đủ. Cần biết lịch sử có giữ cấp lần đầu và phiên bản đầu vào hay chỉ hiển thị cấp hiện tại. “Có API” chưa chứng minh gửi lại không tạo tác động trùng hoặc truy vấn được kết quả sau mất phản hồi.

Một chênh lệch công nghệ có thể do công cụ chưa có khả năng, cấu hình chưa đúng, dữ liệu nguồn chưa sẵn sàng hoặc tính năng chưa được sử dụng. Những trường hợp này có hướng xử lý khác nhau.

### 3.5. Bốn góc nhìn liên quan với nhau

Năng lực là góc nhìn tổng hợp về khả năng tạo kết quả. Quy trình, con người, thông tin và công nghệ giúp giải thích vì sao năng lực đang đạt hoặc chưa đạt. Không cần ghi bốn chênh lệch độc lập cho cùng một vấn đề rồi cộng tác động bốn lần.

Ví dụ chênh lệch “chưa quản lý được công việc chờ có chủ và tuổi chờ” có thể liên quan đồng thời:

```text
Năng lực quản lý công việc chờ
  ├─ Quy trình: chưa có điểm bàn giao/nhắc việc rõ
  ├─ Con người: chưa giao chủ hàng chờ ngoại lệ
  ├─ Thông tin: thiếu mốc vào hàng chờ và mã lượt
  └─ Công nghệ: chưa hiển thị danh sách công việc còn mở theo các mốc đó
```

Có thể dùng một chênh lệch năng lực làm bản ghi cha và liên kết các chênh lệch thành phần. Khi ghi nhiều dòng để giao việc, cần giữ quan hệ để tránh nhầm mỗi dòng là một lợi ích độc lập.

## 4. Thiết lập nền so sánh trước khi lập ma trận

### 4.1. Chốt cùng phạm vi

Một bản mô tả phạm vi tối thiểu gồm:

| Thuộc tính | Ví dụ đề xuất cho bài phiếu |
|---|---|
| Đối tượng | Phiếu cần xác định điều kiện và cấp duyệt theo quy tắc đã cho |
| Điểm bắt đầu/kết thúc | Từ tiếp nhận thông tin đến vào hàng chờ và bắt đầu xử lý |
| Đơn vị quan sát | Phiếu, lần định tuyến đầu và lượt vào hàng chờ được phân biệt |
| Nhóm tổ chức | Bộ phận/tập người tham gia cần được xác định trong khảo sát thật |
| Thời điểm/phiên bản | As-Is tại mốc khảo sát; To-Be ở phiên bản được dùng để đối chiếu |
| Phần chưa có dữ kiện | Chính sách chấp thuận/từ chối, thanh toán, hủy hoặc ủy quyền chi tiết |
| Mức xác nhận | Hiện trạng quan sát, hiện trạng được xác nhận, To-Be đề xuất hoặc đã xác nhận |

Không so chờ của toàn bộ tổ chức hiện tại với một nhóm phiếu dễ trong To-Be rồi tuyên bố quy trình đã tốt hơn. Không đối chiếu quy trình cấp tổ chức với một màn hình chi tiết mà bỏ các bước người vận hành còn phải làm ngoài màn hình.

### 4.2. Chuẩn hóa thuật ngữ và đơn vị

Cần thống nhất “đủ chứng từ”, “chọn cấp”, “người nhận”, “vào hàng chờ”, “bắt đầu xử lý” và “quyết định cuối”. Mỗi thuật ngữ phải có cách nhận biết trong phạm vi phân tích.

Chọn cùng mức chi tiết khi đối chiếu. Ví dụ một bên ghi “xử lý phiếu”, bên kia có tám hoạt động con thì chưa thể kết luận bảy hoạt động mới là bảy chênh lệch. Cần phân rã hoặc nhóm lại trước.

Với số đo, phải cùng đơn vị, cách chọn mẫu, định nghĩa sự kiện, lịch tính và mốc báo cáo. Nếu cách tính thay đổi, ghi chênh lệch về phép đo và hạn chế so sánh trước khi đưa ra chênh lệch hiệu năng.

### 4.3. Xác minh hiện trạng bằng nhiều loại nguồn

Nguồn có thể gồm tài liệu, cấu hình, hồ sơ, nhật ký, phỏng vấn, quan sát thao tác và thử lại tình huống trong phạm vi được phép. Ghi nguồn nào chứng minh điều gì và chưa chứng minh điều gì.

IIBA nêu phân tích hiện trạng nhằm hiểu lý do cần thay đổi và những phần bị ảnh hưởng, đồng thời tạo nền và bối cảnh cho thay đổi. Vì vậy, một mô tả As-Is chỉ sao chép quy trình ban hành mà không xem cách vận hành có thể thiếu căn cứ quan trọng. [IIBA — Analyze Current State, Strategy Analysis Task Cards](https://production.iiba.org/contentassets/f610413c42c24d839edc0547399d3a44/all-task-cards-strategy-analysis.pdf).

Khi lời kể khác nhật ký, giữ cả hai với phạm vi và thời điểm của chúng, rồi tìm nguyên nhân khác biệt. Không tự chọn nguồn thuận với giải pháp muốn đề xuất. Có thể tài liệu đã cũ, cách làm khác giữa các nhóm, hoặc nhật ký không ghi loại thao tác đang được nói tới.

## 5. Tình huống xuyên suốt: đối chiếu quy trình phiếu

### 5.1. Quy tắc và kết quả mục tiêu

Dữ kiện bắt buộc của tình huống:

1. Trước tiên kiểm tra số tiền phải là **số nguyên dương**.
2. Nếu tiền hợp lệ nhưng phiếu thiếu chứng từ, **trả lại để bổ sung trước khi chọn cấp duyệt**.
3. Với phiếu hợp lệ và đủ chứng từ: **dưới 20.000.000 đồng chọn trưởng bộ phận; từ 20.000.000 đồng chọn giám đốc**.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

Đây là cơ sở bắt buộc cho cả phân tích hiện trạng và thiết kế mục tiêu trong bài. Nếu As-Is đang vi phạm, đó là chênh lệch thực hiện so với quy tắc phải tuân theo; không được gọi là “thay chính sách” để hợp thức hóa cách làm sai.

Các điều kiện To-Be bổ sung sau là **đề xuất** để có một trạng thái vận hành kiểm chứng được:

- Người gửi phân biệt được lỗi tiền với yêu cầu bổ sung chứng từ.
- Kết quả chứng từ chưa xác định không bị mặc định là đủ; có chủ tiếp nhận việc xác minh.
- Phiếu đủ điều kiện được chọn đúng cấp và có cách phân công người nhận đúng thẩm quyền.
- Lưu được đầu vào và kết quả của lần định tuyến đầu, kể cả khi sau đó đã sửa.
- Công việc còn chờ có thể được theo dõi bằng mã lượt và mốc thời gian có nghĩa.
- Gửi lại được xử lý theo định nghĩa cùng yêu cầu đã chốt, tránh tạo thêm tác động ngoài ý định.

Cách xác nhận đủ chứng từ, phân công cá nhân, nhận diện gửi lại và nguồn sự kiện cần được chủ quy trình cùng các vai trò liên quan làm rõ. Trong bài không tự thêm chính sách ủy quyền, tự chấp thuận khi quá hạn hoặc thanh toán sau duyệt.

### 5.2. Bộ bằng chứng As-Is giả lập

Bộ dữ kiện dưới đây **được tạo để thực hành**, không phải kết quả khảo sát thật. Giả sử phạm vi là công cụ tiếp nhận của một bộ phận và cách làm tại thời điểm khảo sát T0.

| Mã nguồn mẫu | Nội dung quan sát/đã xác minh trong tình huống | Giới hạn |
|---|---|---|
| E-01 | Thử trên bản cấu hình T0: tiền 0 bị chặn; tiền 1.000,5 đồng vẫn được qua kiểm tra tiền | Chứng minh hai ca trên cấu hình đã thử; chưa đại diện mọi kiểu nhập |
| E-02 | Một phiếu tiền 12 triệu đồng, thiếu chứng từ, đã được chọn cấp trưởng bộ phận rồi mới trả bổ sung | Chứng minh một vi phạm thứ tự; chưa xác định tần suất toàn bộ |
| E-03 | Đối chiếu bốn hồ sơ đủ điều kiện: 10 triệu → trưởng bộ phận; 20 triệu → trưởng bộ phận; 25 triệu → giám đốc; 19.999.999 → trưởng bộ phận | Bốn hồ sơ có bằng chứng đầu vào và kết quả lần đầu; không suy rộng thành tỷ lệ dài hạn |
| E-04 | Phiếu 20 triệu ở E-03 đã được sửa thành giám đốc; giao diện và bảng dữ liệu đang dùng cho báo cáo chỉ giữ cấp hiện tại | Lần đầu được xác minh bằng hồ sơ đối chiếu riêng; chưa có nguồn lịch sử đầy đủ để báo cáo thường xuyên |
| E-05 | Nguồn báo cáo T0 có giờ tạo phiếu và giờ quyết định cuối, chưa có mốc vào hàng chờ/lúc bắt đầu xử lý với định nghĩa chung | Chưa thể dùng nguồn này tính đúng thời gian chờ theo định nghĩa đề xuất |
| E-06 | Chủ quy trình trong tình huống xác nhận hiện chưa giao vai trò tiếp nhận khi kết quả chứng từ chưa rõ hoặc không tìm được người nhận đúng cấp | Chênh lệch trách nhiệm đã được xác nhận trong phạm vi; chưa quyết định ai sẽ nhận |
| E-07 | Đã quan sát người tiếp nhận xử lý được phiếu 10 triệu đồng có chứng từ đủ; chưa có quan sát độc lập về khả năng xử lý ca chứng từ mâu thuẫn | Không có cơ sở kết luận toàn nhóm đủ hoặc thiếu kỹ năng với mọi loại ngoại lệ |
| E-08 | Chưa được kiểm tra hợp đồng giao tiếp và hành vi của công cụ khi gửi lại sau mất phản hồi | Đây là thông tin còn thiếu, chưa chứng minh có lỗi trùng hoặc thiếu cơ chế |

Cách viết giữ sự khác nhau giữa **không đáp ứng đã quan sát** và **chưa đủ bằng chứng**. Các ca cho kết quả đúng cũng cần được giữ lại: chúng cho thấy năng lực đang tồn tại một phần và là cơ sở tránh thay đổi quá mức.

### 5.3. Ma trận đối chiếu theo bốn góc nhìn

| Mã | Góc nhìn | As-Is có căn cứ | To-Be cần đạt | Chênh lệch/kết luận |
|---|---|---|---|---|
| G-01 | Quy trình, công nghệ | E-01 cho phép tiền có phần lẻ qua điều kiện | Tiền phải nguyên dương trước bước tiếp | Kiểm tra tiền chưa đáp ứng đầy đủ quy tắc trên cấu hình T0 |
| G-02 | Quy trình | E-02 chọn cấp trước trả bổ sung | Thiếu chứng từ phải trả bổ sung trước chọn cấp | Thứ tự/điều kiện chuyển bước không được bảo đảm trong ca quan sát |
| G-03 | Công nghệ, quy trình | E-03 cho 20 triệu vào cấp trưởng bộ phận | Từ 20 triệu, đủ điều kiện, chọn giám đốc | Kết quả ở ranh giới không đúng; cần xác minh nguyên nhân cấu hình/quy tắc thực thi |
| G-04 | Thông tin, công nghệ | E-04 chỉ giữ cấp hiện tại trong nguồn báo cáo | Đối chiếu được lần định tuyến đầu và phiên bản đầu vào | Nguồn báo cáo hiện chưa đáp ứng dấu vết cần thiết |
| G-05 | Năng lực đo lường; quy trình, công nghệ | E-05 thiếu mốc/sự kiện có định nghĩa chung | Đo chờ theo lượt và theo dõi phiếu còn mở | Chưa có cơ sở dữ liệu sự kiện đủ cho phép đo đề xuất |
| G-06 | Con người, quy trình | E-06 xác nhận chưa giao chủ nhận ngoại lệ | Có người/vai trò nhận và quyền xử lý phù hợp | Thiếu phân định trách nhiệm cho các trường hợp đã nêu |
| U-01 | Con người | E-07 chưa đủ quan sát ca ngoại lệ | Người được giao thực hiện đúng nhiệm vụ trong phạm vi | Chưa xác định chênh lệch kỹ năng; cần thu bằng chứng |
| U-02 | Công nghệ, quy trình | E-08 chưa kiểm tra hành vi gửi lại | Cùng yêu cầu gửi lại không tạo tác động mới theo quy tắc đã chốt | Chưa xác định mức đáp ứng; cần làm rõ quy tắc và thử |

Chữ G trong bảng là chênh lệch đã có căn cứ trong dữ liệu giả lập; chữ U là câu hỏi còn mở. Mã và trạng thái là cách tổ chức đề xuất, không phải ký hiệu bắt buộc.

G-05 được ghi ở cấp năng lực vì liên quan tới khả năng đo lường, nhưng cần thành phần quy trình và công nghệ để khắc phục. Không tính thêm một chênh lệch “không có bảng theo dõi” rồi cộng lợi ích của nó với toàn bộ lợi ích G-05 nếu cùng tạo một kết quả.

Ở cấp tổng hợp, có thể ghi năng lực **tiếp nhận và định tuyến phiếu đúng điều kiện** chưa đáp ứng đầy đủ, liên kết G-01, G-02, G-03 và G-06. Không ghi “chưa có năng lực định tuyến” vì E-03 và E-07 chứng minh một số trường hợp đã thực hiện được.

### 5.4. Viết một bản ghi chênh lệch đủ dùng

Ví dụ chi tiết cho G-03:

```text
Mã: G-03
Đối tượng: lần chọn cấp đầu của phiếu đủ điều kiện tại cấu hình T0.
As-Is: E-03 có phiếu tiền đúng 20.000.000 đồng, chứng từ đủ,
        lần đầu chọn trưởng bộ phận.
To-Be/cơ sở bắt buộc: từ 20.000.000 đồng chọn giám đốc.
Chênh lệch: kết quả chọn cấp ở điểm ranh giới không đáp ứng quy tắc.
Tác động quan sát: phiếu phải sửa cấp như E-04.
Tác động tiềm năng: có thể chuyển sai thẩm quyền ở những ca tương tự;
                    quy mô ảnh hưởng chưa được xác định.
Nguyên nhân: chưa xác nhận; cần kiểm tra cấu hình và đường xử lý thực tế.
Hướng xử lý xem xét: sửa thực thi quy tắc nếu sai; đối chiếu trường hợp
                    bị ảnh hưởng; hướng dẫn lại thao tác liên quan nếu cần.
Phụ thuộc: thống nhất giá trị tiền/phiên bản đầu vào và quyền sửa cấu hình.
Bằng chứng khắc phục đề xuất: 19.999.999 chọn trưởng bộ phận,
                            20.000.000 chọn giám đốc khi chứng từ đủ;
                            giữ được dấu vết lần đầu.
Người xác nhận đề xuất: chủ quy trình và nhóm triển khai theo trách nhiệm.
```

Bản ghi không kết luận đào tạo hay mua phần mềm là đáp án duy nhất. Nó tạo một câu hỏi kiểm chứng rõ cho người phân tích tiếp.

## 6. Thực hiện đối chiếu theo trình tự

### Bước 1 — Xác định câu hỏi và điều kiện mục tiêu

Ví dụ: “Bộ phận có thể tiếp nhận và chuyển phiếu đúng điều kiện/cấp, đồng thời giải thích và đo được quá trình chờ chưa?” Tách các điều kiện bắt buộc khỏi mục tiêu đề xuất để người đọc biết cơ sở của từng dòng.

Không dùng những câu như “nâng cao hiệu quả số” làm tiêu chí duy nhất. Cần nêu đầu ra hoặc khả năng quan sát được, chẳng hạn “trả bổ sung trước chọn cấp” hoặc “giữ được cấp lần đầu”.

### Bước 2 — Lập danh mục đối tượng cùng mức chi tiết

Có thể bắt đầu từ năng lực, ánh xạ sang quy trình và những thành phần hỗ trợ:

| Năng lực | Quy trình/tác vụ liên quan | Con người | Công nghệ/thông tin |
|---|---|---|---|
| Xác định phiếu đủ điều kiện | Kiểm tra tiền, xác nhận chứng từ, trả bổ sung | Người gửi, người xác minh, chủ quy tắc | Trường tiền, danh mục chứng từ, kết quả xác nhận |
| Định tuyến đúng thẩm quyền | Chọn cấp, phân công người nhận | Người điều phối, người có thẩm quyền | Quy tắc ngưỡng, dữ liệu ánh xạ, dấu vết |
| Quản lý công việc chờ | Nhận hàng chờ, bắt đầu xử lý, theo dõi ngoại lệ | Chủ hàng chờ, người nhận việc | Mã lượt, sự kiện, danh sách còn mở |
| Đánh giá chất lượng | Đối chiếu lần đầu, tính chỉ số, giải thích sai khác | Chủ chỉ số, chủ quy trình | Dữ liệu lịch sử, định nghĩa đo, nguồn báo cáo |

Mối quan hệ có thể nhiều–nhiều: dữ liệu người có thẩm quyền hỗ trợ cả định tuyến lẫn quản lý hàng chờ; một người có thể tham gia nhiều quy trình. Mục đích ánh xạ là phát hiện phần thiếu, không ép mọi thành phần vào quan hệ một–một.

### Bước 3 — Điền As-Is bằng bằng chứng, To-Be bằng cơ sở mục tiêu

Mỗi đầu cần có mô tả và trạng thái. Với hiện trạng, ghi nguồn và mốc. Với mục tiêu, ghi nguồn quy tắc/yêu cầu hoặc nhãn đề xuất. Nếu mục tiêu còn mơ hồ, cần làm rõ trước khi kết luận mức thiếu.

Ví dụ As-Is “nhân viên thường xử lý chậm”, To-Be “phản hồi nhanh” chưa tạo phép đối chiếu tốt. Chưa biết loại phản hồi, nhóm việc và khoảng thời gian. Có thể ghi câu hỏi còn mở, tìm mốc cần đo và vai trò xác nhận, thay vì gán một chênh lệch 50%.

### Bước 4 — Xác định loại chênh lệch và mức chắc chắn

Một tập nhãn đề xuất:

- **Chưa có:** khả năng/thành phần cần thiết được xác minh là chưa tồn tại trong phạm vi.
- **Có nhưng chưa đạt:** đang hoạt động nhưng sai điều kiện, thiếu chất lượng, quy mô hoặc độ tin cậy cần thiết.
- **Không nhất quán:** khác nhau giữa nhóm, kênh, phiên bản hoặc tình huống trong khi cần cùng cách áp dụng.
- **Thừa/không còn phù hợp:** phần việc hoặc thành phần không còn phục vụ nhu cầu mục tiêu và có thể xem xét loại bỏ.
- **Đáp ứng/giữ lại:** không có chênh lệch theo tiêu chí đã kiểm tra.
- **Chưa đánh giá được:** thiếu bằng chứng hoặc đầu mục tiêu chưa rõ; đây chưa phải kết luận không đáp ứng.

Giữ riêng loại chênh lệch và mức chắc chắn. “Có nhưng chưa đạt” ở một ca đã xác minh không có nghĩa đã biết tần suất. “Giữ lại” cũng có phạm vi; một ca đúng không chứng minh tất cả đều đúng.

### Bước 5 — Phân tích liên hệ và tránh đếm lặp

G-04 về lịch sử hỗ trợ việc đo sai cấp. G-05 về sự kiện hỗ trợ việc đo chờ. G-06 về chủ ngoại lệ hỗ trợ việc không để công việc mất trách nhiệm. Thêm màn hình chỉ giải quyết một phần nếu chưa có dữ liệu và người sử dụng thông tin để hành động.

Có thể biểu diễn phụ thuộc đề xuất:

```text
Định nghĩa lần định tuyến đầu + phiên bản dữ liệu
        → Dấu vết lần đầu (G-04)
        → Phép đo sai cấp có thể đối chiếu

Định nghĩa mốc hàng chờ + mã lượt
        → Thu sự kiện (G-05)
        → Theo dõi tuổi chờ
        → Người có trách nhiệm hành động (G-06)
```

Chuỗi này giúp xác định thứ tự nghiên cứu và thay đổi. Nó chưa tự chứng minh chi phí hoặc thời gian thực hiện từng phần.

### Bước 6 — Xác nhận cách hiểu và chuẩn bị đầu ra tiếp theo

Người nghiệp vụ xác nhận quy tắc và kết quả mong đợi; người vận hành xác nhận cách làm thực tế, trách nhiệm và khả năng tiếp nhận; nhóm kỹ thuật xác nhận hành vi công cụ/nguồn dữ liệu; chủ chỉ số xác nhận phép đo. BA giữ ma trận nhất quán và làm rõ nơi các bên có ý kiến khác nhau.

Không dùng chữ “đã xác nhận” cho cả tài liệu khi chỉ có một số dòng được xác nhận. Ghi trạng thái theo dòng hoặc theo quyết định cần thiết. Đầu ra của bài đối chiếu có thể gồm danh sách chênh lệch, phần đáp ứng cần giữ, câu hỏi còn mở, phụ thuộc và bằng chứng cần có cho bước lựa chọn hướng xử lý.

## 7. Đối chiếu định lượng mà không làm sai ý nghĩa

### 7.1. Tỷ lệ sai cấp lần đầu

Định nghĩa đề xuất trong bài:

```text
Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Với bốn hồ sơ E-03, có một sai ở đúng 20 triệu đồng: `1/4 × 100% = 25%` trên **tập bốn hồ sơ giả lập đã đối chiếu**. Không gọi đây là tỷ lệ thực tế của toàn bộ bộ phận. Phiếu thiếu chứng từ ở E-02 vi phạm điều kiện đầu vào, báo riêng; nó không nằm trong mẫu số phiếu đủ điều kiện theo định nghĩa này.

Nếu nhóm đề xuất mục tiêu chất lượng quan sát là 0% sai cấp trên tập thí điểm đã xác định, khoảng cách so với 25% của mẫu minh họa là **25 điểm phần trăm**, không phải tự chứng minh mức giảm đã đạt. Cũng chưa thể nói giải pháp nào làm giảm lỗi nếu chưa thực hiện và đo với phạm vi phù hợp. Mẫu số bằng 0 phải báo chưa đánh giá được, không mặc định 0%.

Trong thực tế As-Is T0 chưa có lịch sử thường xuyên như E-04, cần ghi hai nội dung riêng: một phép đối chiếu mẫu cho thấy lỗi; năng lực đo lường thường xuyên còn thiếu dữ liệu. Không lấy cấp hiện tại sau sửa để thay cấp lần đầu.

### 7.2. Thời gian chờ và tuổi chờ

Định nghĩa đề xuất:

```text
Chờ của một lượt đã bắt đầu xử lý
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ

Tuổi chờ của lượt còn mở
= Mốc báo cáo − Thời điểm vào hàng chờ
```

Cần thống nhất lịch tính, múi giờ, mã lượt, sự kiện và cách chọn kỳ báo cáo. Giờ tạo phiếu chưa chắc là lúc vào hàng chờ duyệt; giờ quyết định cuối không phải lúc bắt đầu xử lý. Vì vậy, E-05 chưa đủ cho phép đo này.

Giả sử có **một quan sát thủ công bổ sung độc lập**, cùng ngày, cùng múi giờ, tính thời gian lịch:

| Lượt quan sát | Vào hàng chờ | Bắt đầu xử lý | Mốc báo cáo | Kết quả |
|---|---|---|---|---|
| Q-01 | 09:00 | 09:40 | 12:00 | Chờ đã kết thúc 40 phút |
| Q-02 | 09:10 | Chưa bắt đầu | 12:00 | Còn mở, tuổi chờ 170 phút |
| Q-03 | 10:00 | 11:00 | 12:00 | Chờ đã kết thúc 60 phút |

Trung bình hai lượt đã bắt đầu xử lý là 50 phút. Nếu dùng **ngưỡng tham khảo giả định** 30 phút cho cùng thống kê, chênh lệch số học là 20 phút. Đây chỉ là minh họa cách tính: chưa có mục tiêu chờ chính thức trong dữ kiện; chưa đủ mẫu để xác lập đường cơ sở; không bỏ qua Q-02 đang chờ 170 phút.

Muốn đánh giá trước/sau cần giữ định nghĩa tương thích, xem cả công việc còn mở, cơ cấu phiếu, khối lượng, lịch làm việc và nguồn lực. Không tuyên bố giảm 40% từ một trung bình của mẫu nhỏ hoặc một nhóm chỉ gồm phiếu đã xử lý.

### 7.3. Không trừ điểm trưởng thành như số đo công sức

Nếu tự xây thang “chưa có — làm không ổn định — làm nhất quán — đo được”, phải định nghĩa bằng chứng cho từng mức và ghi đây là thang đánh giá đề xuất. Khoảng cách giữa hai nhãn không có đơn vị phút, tiền hoặc người.

Mức 4 không mặc nhiên tốt gấp đôi mức 2. Chênh hai mức cũng chưa cho biết cần bao nhiêu tháng triển khai. Tốt hơn là nêu rõ điều kiện còn thiếu, chẳng hạn “chưa lưu mốc bắt đầu xử lý” và “chưa có người chịu trách nhiệm giải thích số liệu”, rồi ước lượng từng phần bằng thông tin phù hợp.

## 8. Chuyển kết quả đối chiếu thành đầu việc phù hợp

### 8.1. Không biến mọi chênh lệch thành yêu cầu mua phần mềm

Một chênh lệch có thể cần nhiều loại hành động; một hành động cũng có thể hỗ trợ nhiều chênh lệch. Ví dụ:

| Chênh lệch/câu hỏi | Hướng hành động cần xem xét | Vì sao chưa thể chỉ chọn một loại thay đổi? |
|---|---|---|
| G-01 kiểm tra tiền chưa đúng | Đặc tả cách diễn giải tiền; kiểm tra cấu hình; sửa thực thi; thử ca không hợp lệ | Hướng dẫn người dùng không ngăn mọi đầu vào sai nếu công cụ vẫn cho qua |
| G-02 thiếu chứng từ vẫn chọn cấp | Làm rõ tiêu chuẩn đủ; sửa điều kiện chuyển bước; thống nhất thao tác trả bổ sung | Một danh sách chứng từ chưa bảo đảm thứ tự được thực thi |
| G-03 sai ở 20 triệu | Xác minh nguyên nhân; sửa nơi thực hiện sai; kiểm tra ảnh hưởng và ca ranh giới | Đào tạo không sửa được biểu thức sai nếu nguyên nhân nằm ở cấu hình |
| G-04 thiếu lịch sử lần đầu | Xác định nguồn chính, dữ liệu cần giữ, quyền xem và cách ghi/tra cứu | Chỉ thêm cột cấp hiện tại không tạo lại được lịch sử |
| G-05 chưa đo chờ đúng | Định nghĩa sự kiện, thu dữ liệu, đối chiếu và thiết kế báo cáo | Bảng theo dõi không tự tạo ra sự kiện còn thiếu |
| G-06 chưa có chủ ngoại lệ | Giao vai trò, quyền, thời hạn, tuyến xử lý và công suất | Một địa chỉ nhận thông báo không tự chứng minh có người nhận việc |
| U-01 kỹ năng chưa đủ bằng chứng | Quan sát ca đại diện, làm rõ nhiệm vụ; chỉ đào tạo nếu xác định nhu cầu | Chưa có căn cứ kết luận mọi người cần cùng một khóa học |
| U-02 gửi lại chưa được kiểm tra | Chốt định nghĩa cùng yêu cầu; đọc hợp đồng giao tiếp được phép; thử gửi lại và mất phản hồi | Chưa thể yêu cầu thay công cụ chỉ vì chưa xem bằng chứng |

Các hướng này là đầu vào phân tích tiếp, không phải lệnh triển khai đã được phê duyệt. Cần có người chịu trách nhiệm xác nhận phần thuộc thẩm quyền của mình.

### 8.2. Xác định ưu tiên từ kết quả và ràng buộc

Trong bài này, G-01, G-02 và G-03 liên quan trực tiếp tới điều kiện bắt buộc. Không dùng điểm tiện lợi hoặc chi phí thấp để bù việc không đáp ứng quy tắc. Cần làm rõ cách kiểm soát và khắc phục phù hợp với thẩm quyền, phạm vi thực tế.

Với các thay đổi có thể lựa chọn trình tự, xem tác động tới mục tiêu, phạm vi ảnh hưởng, phụ thuộc, độ chắc của bằng chứng, nguồn lực và công sức dự kiến. Điểm chưa biết nhưng có thể làm phương án không khả thi cũng có thể cần được nghiên cứu sớm.

Không sắp xếp chỉ theo số dòng chênh lệch. Ba dòng nhỏ trong một màn hình có thể ít ảnh hưởng hơn một chênh lệch trách nhiệm khiến mọi phiếu ngoại lệ không có người nhận. Đồng thời không cộng lợi ích của G-04 và báo cáo sai cấp như hai lợi ích độc lập nếu báo cáo phụ thuộc hoàn toàn vào cùng dấu vết.

Nếu dùng mức ưu tiên, nêu lý do và người có quyền quyết định. Mức ưu tiên cao không tự chứng minh nguyên nhân, chi phí hoặc giải pháp đã được chọn.

### 8.3. Phân biệt chênh lệch mục tiêu và chênh lệch chuyển tiếp

Để đạt To-Be, có thể xuất hiện nhu cầu tạm thời: đối chiếu phiếu cũ, hướng dẫn hai cách làm trong giai đoạn thí điểm hoặc lập bảng liên kết mã phiếu giữa hai công cụ. Các việc này không nhất thiết tồn tại trong trạng thái mục tiêu cuối cùng nhưng cần cho chuyển đổi.

Ví dụ đề xuất khi chuyển công cụ:

- Phiếu đang mở phải có chủ tiếp nhận và quy tắc phân định nơi xử lý.
- Mốc vào hàng chờ gốc cần được giữ nếu muốn đo tổng chờ theo định nghĩa cũ.
- Phiên bản dữ liệu và quy tắc áp dụng phải được hiểu rõ; không tự áp dụng hồi tố một chính sách mới.
- Không tự tạo một “lần định tuyến đầu” giả cho phiếu đã có lịch sử bị thiếu. Dữ liệu không khôi phục được phải có nhãn hạn chế.
- Nếu cùng phiếu xuất hiện ở hai nơi, cần cơ chế tránh hai bên xử lý độc lập ngoài ý định.

Ghi riêng nhu cầu chuyển tiếp giúp tránh đưa mọi công việc tạm vào thiết kế dài hạn hoặc bỏ quên nó vì chỉ quan tâm sơ đồ To-Be.

## 9. Xác định khi nào chênh lệch được coi là đã khắc phục

Một việc hoàn thành không đồng nghĩa kết quả nghiệp vụ đã đạt. “Đã đào tạo”, “đã cài công cụ”, “đã thêm trường dữ liệu” là bằng chứng hoạt động; cần đối chiếu điều kiện mục tiêu.

| Mã | Bằng chứng chưa đủ | Bằng chứng khắc phục đề xuất |
|---|---|---|
| G-01 | Đã thêm thông báo “chỉ nhập số nguyên” | Ca 0, âm, phần lẻ bị chặn trước bước tiếp; ca nguyên dương hợp lệ được xử lý đúng |
| G-02 | Đã thêm nút yêu cầu bổ sung | Phiếu tiền hợp lệ nhưng thiếu chứng từ được trả bổ sung mà chưa chọn cấp |
| G-03 | Đã sửa một dòng cấu hình | Các ca dưới/ngay ngưỡng cho đúng cấp; kiểm tra đúng đường xử lý và phiên bản áp dụng |
| G-04 | Màn hình có mục lịch sử | Đối chiếu được đầu vào và cấp lần đầu dù kết quả hiện tại đã sửa; có quyền truy cập phù hợp |
| G-05 | Báo cáo có cột “thời gian” | Tính lại được chờ và tuổi chờ từ sự kiện theo định nghĩa; nhận diện thiếu dữ liệu |
| G-06 | Đã ghi tên nhóm hỗ trợ | Nhóm nhận được ca, có đủ thông tin/quyền, thực hiện được nhiệm vụ và có tuyến khi chưa giải quyết |

Với U-01 và U-02, bước đầu là thu bằng chứng và phân loại. Nếu kết quả cho thấy đã đáp ứng, ghi “không phát hiện chênh lệch theo phạm vi kiểm tra” hoặc cách diễn đạt tương đương, không buộc phải tạo dự án sửa. Nếu phát hiện thiếu, cập nhật bản ghi với nguồn, phạm vi và tiêu chí khắc phục.

Cần phân biệt **đã sửa thiết kế**, **đã kiểm chứng điều kiện trong môi trường thử** và **đã đạt mục tiêu vận hành trong kỳ đo**. Một ca thử ranh giới đúng chưa chứng minh thời gian chờ thực tế đã giảm. Một chỉ số kỳ đầu tốt cũng cần xem dữ liệu, phạm vi và công việc còn mở trước khi kết luận.

## 10. Bộ đầu ra có thể chuyển cho người khác sử dụng

Một bộ đối chiếu gọn nhưng đủ căn cứ có thể gồm:

1. Phạm vi, thời điểm và phiên bản As-Is/To-Be.
2. Từ điển thuật ngữ, tiêu chí và cách đo dùng chung.
3. Danh mục năng lực và liên kết tới quy trình, con người, dữ liệu, công nghệ liên quan.
4. Ma trận hiện trạng — mục tiêu — chênh lệch với nguồn bằng chứng.
5. Danh sách phần đáp ứng cần giữ, giả định và câu hỏi chưa đánh giá được.
6. Quan hệ phụ thuộc, tác động quan sát và tác động tiềm năng có giới hạn.
7. Hướng xử lý cần xem xét, người xác nhận và bằng chứng khắc phục đề xuất.

Mẫu một dòng bản ghi:

```text
Mã / đối tượng / phạm vi:
Góc nhìn chính và liên quan:
As-Is + nguồn + mốc + giới hạn:
To-Be + cơ sở + trạng thái xác nhận:
Khác biệt và loại chênh lệch:
Mức chắc chắn / điều chưa biết:
Tác động đã quan sát / tác động tiềm năng:
Giả thuyết nguyên nhân và cách xác minh:
Liên kết năng lực / chênh lệch khác / phụ thuộc:
Hướng xử lý có thể xem xét:
Tiêu chí và bằng chứng khắc phục:
Người xác nhận / quyết định tiếp theo:
```

Khi trình bày, có thể nhóm theo năng lực để người quản lý thấy kết quả cần cải thiện, rồi dùng các dòng thành phần để nhóm nghiệp vụ và kỹ thuật hiểu việc cần phân tích. Nếu tô màu, cần chú giải và dẫn tới bằng chứng; màu đỏ không thay thế được phát biểu chênh lệch.

Không cần biến bài đối chiếu thành danh sách tính năng đã chọn sẵn. Một phát biểu tốt còn cho phép nhiều cách khắc phục được xem xét, trong khi giữ rõ những điều kiện bắt buộc.

## 11. Bài tập thực hành

Hãy làm bài trước khi đọc phần tự đối chiếu. Các tình huống là dữ liệu giả lập phục vụ kỹ năng đối chiếu.

### Bài 1 — Sửa phát biểu chênh lệch

Một báo cáo viết:

> “Hiện tại dùng email, tương lai có hệ thống tự động nên gap là phải mua phần mềm và đào tạo toàn bộ nhân viên. Nhân viên chưa có chứng chỉ nên thiếu năng lực. Hệ thống mới có bảng theo dõi nên sẽ giảm chờ 50%.”

Yêu cầu:

1. Chỉ ra ít nhất bốn vấn đề trong cách kết luận.
2. Viết lại thành hai phát biểu chênh lệch có thể kiểm chứng và một câu hỏi chưa đủ bằng chứng. Bạn được đặt giả định nhưng phải ghi rõ.
3. Nêu vai trò cần tham gia xác nhận mỗi nội dung, không mặc định BA tự quyết mọi chính sách.

### Bài 2 — Lập ma trận theo bốn góc nhìn

Dùng bộ dữ kiện giả lập sau:

- Cấu hình cho tiền 2.000,5 đồng qua kiểm tra, còn tiền 0 bị chặn.
- Phiếu 15 triệu đồng thiếu chứng từ đã được chọn cấp rồi mới trả bổ sung.
- Phiếu đúng 20 triệu đồng, chứng từ đủ, lần đầu chọn trưởng bộ phận.
- Nguồn báo cáo chỉ giữ cấp hiện tại và thời điểm quyết định cuối.
- Chủ quy trình xác nhận chưa giao người tiếp nhận khi không tìm được cá nhân nhận đúng cấp.
- Chưa quan sát được cách người tiếp nhận xử lý một chứng từ mâu thuẫn; chưa kiểm tra khả năng gửi lại của công cụ.

Quy tắc To-Be bắt buộc vẫn là: tiền nguyên dương kiểm tra trước; thiếu chứng từ trả bổ sung trước chọn cấp; phiếu đủ điều kiện dưới 20 triệu đồng chọn trưởng bộ phận, từ 20 triệu đồng chọn giám đốc. Cần đo chờ và sai cấp.

Yêu cầu:

- Lập ít nhất năm dòng chênh lệch có As-Is, To-Be, bằng chứng, góc nhìn liên quan và tiêu chí khắc phục.
- Ghi riêng hai thông tin chưa đánh giá được.
- Nêu một năng lực tổng hợp bị ảnh hưởng và các thành phần hỗ trợ nó.
- Chỉ ra một hướng xử lý không thể giải quyết toàn bộ vấn đề nếu thực hiện đơn lẻ.

### Bài 3 — Kiểm tra phép đo và giới hạn kết luận

Một mẫu có bốn phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu; một phiếu đúng 20 triệu đồng chọn trưởng bộ phận rồi được sửa. Một phiếu khác thiếu chứng từ vẫn bị chọn cấp.

Quan sát thủ công bổ sung, cùng ngày/múi giờ, theo thời gian lịch:

| Lượt | Vào hàng chờ | Bắt đầu xử lý | Mốc báo cáo |
|---|---|---|---|
| A | 08:00 | 08:30 | 11:00 |
| B | 08:10 | Chưa bắt đầu | 11:00 |
| C | 09:00 | 09:50 | 11:00 |

Yêu cầu:

1. Tính sai cấp lần đầu và nêu vi phạm báo riêng.
2. Tính chờ đã kết thúc của A, C; tuổi chờ của B; trung bình của các lượt đã bắt đầu xử lý.
3. Nếu nhóm đề xuất ngưỡng minh họa 30 phút cho cùng thống kê trung bình, chênh lệch số học là bao nhiêu? Điều đó đã chứng minh hiệu quả cải thiện chưa?
4. Nếu hệ thống chỉ có giờ tạo phiếu và giờ quyết định cuối, có dùng ngay để xác lập đường cơ sở chờ theo định nghĩa trong bài không?

### Bài 4 — Xác định bằng chứng khắc phục và phụ thuộc

Nhóm đã mua bảng theo dõi hàng chờ và ghi nhận “G-05 đã đóng”, nhưng chưa có mốc bắt đầu xử lý, chưa thống nhất mã lượt và chưa có người chịu trách nhiệm với hàng chờ ngoại lệ. Cấp được sửa trên phiếu sẽ ghi đè cấp cũ.

Hãy viết phản hồi ngắn gồm:

- Điều kiện nào chưa được chứng minh đã đạt.
- Ít nhất ba đầu việc cần làm rõ hoặc thực hiện, kèm quan hệ phụ thuộc.
- Một điều cần giữ khi chuyển phiếu đang mở sang công cụ mới để không làm mất thời gian đã chờ.
- Cách ghi trạng thái phù hợp, phân biệt hoàn tất mua/cài công cụ và hoàn tất khắc phục chênh lệch.

## 12. Gợi ý tự đối chiếu

### Bài 1

Các vấn đề gồm:

- So một kênh trao đổi với một phương án rộng mà chưa có tiêu chí chung về kết quả.
- Trộn chênh lệch với giải pháp mua và đào tạo; chưa có bằng chứng đây là cách phù hợp.
- Không có chứng chỉ chưa chứng minh thiếu khả năng thực hiện công việc; cần hiểu nhiệm vụ và quan sát/đánh giá phù hợp.
- Chưa có đường cơ sở, định nghĩa chờ hoặc bằng chứng nhân quả để khẳng định giảm 50%.
- Chưa xem trách nhiệm, dữ liệu và công việc ngoài công cụ.

Hai phát biểu mẫu, với giả định ghi rõ:

> Giả định nguồn nhật ký đã được kiểm tra chỉ lưu cấp hiện tại. So với mục tiêu đối chiếu cấp lần đầu sau khi có sửa, nguồn đó chưa cung cấp dấu vết cần thiết. Cần xác nhận nguồn khác có thể bổ sung và thống nhất dữ liệu phải giữ.
>
> Giả định chủ quy trình xác nhận hiện chưa giao người nhận ngoại lệ chứng từ chưa rõ. So với mục tiêu mỗi ca có chủ tiếp nhận và quyền xử lý, còn chênh lệch về trách nhiệm; cần xác nhận vai trò, tuyến bàn giao và khả năng nhận việc.

Câu hỏi chưa đủ bằng chứng: người được giao có thực hiện được các ca chứng từ phức tạp trong quyền hạn hay chưa? Cần quan sát ca đại diện và làm rõ tiêu chuẩn, thay vì kết luận chỉ dựa vào chứng chỉ.

Chủ quy trình xác nhận mục tiêu/quy tắc và trách nhiệm; chủ dữ liệu cùng kỹ thuật xác nhận nguồn và khả năng lưu dấu vết; người vận hành cùng người quản lý phù hợp xác nhận khả năng thực hiện và công suất. BA tổng hợp, làm rõ và giữ liên kết.

### Bài 2

Một ma trận rút gọn có thể gồm:

| Chênh lệch | Góc nhìn | Tiêu chí khắc phục đề xuất |
|---|---|---|
| Tiền có phần lẻ vẫn qua kiểm tra | Quy trình, công nghệ | Chặn phần lẻ trước bước tiếp; thử cả tiền nguyên dương và các loại không hợp lệ |
| Thiếu chứng từ vẫn chọn cấp | Quy trình, dữ liệu kiểm soát | Tiền hợp lệ/thiếu chứng từ được trả bổ sung, chưa có lần chọn cấp |
| Đúng 20 triệu chọn trưởng bộ phận | Quy trình, công nghệ | Với chứng từ đủ: 19.999.999 chọn trưởng bộ phận; 20.000.000 chọn giám đốc |
| Nguồn chỉ giữ cấp hiện tại | Thông tin, công nghệ | Đối chiếu được cấp lần đầu và đầu vào dùng lúc đó sau khi có sửa |
| Thiếu mốc để đo chờ theo định nghĩa | Năng lực đo lường, quy trình, công nghệ | Tính lại được chờ và tuổi chờ từ mốc/sự kiện đã chốt |
| Chưa có chủ nhận khi thiếu cá nhân đúng cấp | Con người, quy trình | Ca được tiếp nhận với đủ thông tin và quyền; không bị hạ cấp hay mất theo dõi |

Hai điểm chưa đánh giá được là khả năng xử lý chứng từ mâu thuẫn của người tiếp nhận và hành vi của công cụ khi gửi lại. Thiếu quan sát chưa chứng minh cả hai đều không đáp ứng.

Năng lực tổng hợp có thể là tiếp nhận và định tuyến phiếu đúng điều kiện/thẩm quyền. Nó cần quy trình kiểm tra, người xác minh/nhận ngoại lệ, dữ liệu chứng từ và ánh xạ, công cụ thực thi quy tắc và dấu vết. Chỉ đào tạo không sửa được một cấu hình sai; chỉ thêm công cụ không tự giao trách nhiệm hoặc tạo tiêu chuẩn đủ chứng từ.

### Bài 3

Sai cấp lần đầu là `1/4 × 100% = 25%` trên mẫu được cho. Phiếu thiếu chứng từ bị định tuyến là một vi phạm điều kiện đầu vào báo riêng, không nằm trong mẫu số đủ điều kiện. Sửa cấp sau không xóa sai ở lần đầu.

A chờ 30 phút, C chờ 50 phút; trung bình các lượt đã bắt đầu xử lý là `(30 + 50)/2 = 40 phút`. B còn mở, tuổi chờ tại 11:00 là 170 phút; không ghi chờ hoàn tất bằng 0.

So với ngưỡng minh họa 30 phút cho cùng trung bình, chênh lệch là 10 phút. Đây là so sánh số học trên một mẫu nhỏ và mục tiêu giả định, chưa chứng minh cải thiện đã xảy ra hoặc nguyên nhân của chờ. Cần giữ thông tin B còn mở và xác nhận đường cơ sở, phạm vi, kỳ đo, mục tiêu thực tế.

Giờ tạo phiếu và giờ quyết định cuối không tự tương đương mốc vào hàng chờ và bắt đầu xử lý. Chưa dùng ngay để lập đường cơ sở chờ theo định nghĩa này; cần xác minh ý nghĩa sự kiện hoặc thu dữ liệu phù hợp, ghi giới hạn của những khoảng thời gian có thể tính được.

### Bài 4

Phản hồi phù hợp có thể viết:

> Đã hoàn tất mua/cài công cụ chưa chứng minh G-05 được khắc phục. Chưa có mốc bắt đầu xử lý và mã lượt nên chưa tính lại được chờ/tuổi chờ theo định nghĩa; thiếu chủ hàng chờ ngoại lệ nên thông tin có thể chưa dẫn tới hành động. Việc ghi đè cấp cũ cũng chưa đáp ứng đối chiếu lần đầu.

Các đầu việc: thống nhất ý nghĩa sự kiện và mã lượt trước khi cấu hình thu dữ liệu; kiểm tra nguồn và đối chiếu dữ liệu trước khi xác nhận báo cáo; giao chủ tiếp nhận với quyền/công suất phù hợp; giữ lịch sử cấp và phiên bản đầu vào để đo sai cấp. Những việc về quyền, dữ liệu và vận hành cần các vai trò có thẩm quyền xác nhận.

Khi chuyển phiếu đang mở, cần giữ mốc vào hàng chờ gốc và liên kết lượt nếu còn dữ liệu đáng tin; không khởi tạo lại đồng hồ để xóa phần đã chờ. Nếu thiếu dữ liệu, ghi hạn chế thay vì tạo mốc quá khứ giả.

Có thể ghi “hoàn tất cài công cụ; chênh lệch chưa đủ bằng chứng khắc phục” và liệt kê các điều kiện còn mở. Chỉ cập nhật đạt khi bằng chứng phù hợp với tiêu chí và được vai trò liên quan xác nhận.

## 13. Những lỗi thường làm sai kết quả đối chiếu

| Lỗi | Dấu hiệu | Cách sửa |
|---|---|---|
| Phạm vi hai đầu khác nhau | Hiện trạng toàn bộ, mục tiêu chỉ xét nhóm dễ | Chốt đối tượng, điểm đầu/cuối và mức chi tiết chung |
| Chỉ nhìn công nghệ | Ma trận chỉ có các màn hình cần mua | Ánh xạ kết quả/năng lực với quy trình, người, dữ liệu và công cụ |
| Trộn thiếu bằng chứng với không đáp ứng | Chưa xem tính năng đã kết luận không có | Ghi câu hỏi, nguồn cần kiểm tra và giới hạn |
| Quy lỗi con người quá sớm | Thấy sai cấp là yêu cầu đào tạo toàn bộ | Tách hiện tượng, nguyên nhân giả định và bằng chứng xác minh |
| Gọi giải pháp là chênh lệch | “Gap: cần phần mềm mới” | Viết hiện chưa đáp ứng điều kiện nào trước |
| Đếm lặp tác động | Năng lực và các thành phần cùng được cộng toàn bộ lợi ích | Liên kết bản ghi cha/con và nguồn lợi ích |
| So chỉ số không cùng nghĩa | Dùng thời gian quyết định cuối thay thời gian chờ | Chuẩn hóa định nghĩa, đơn vị, mẫu và sự kiện |
| Quên phiếu còn mở | Báo trung bình đẹp của phiếu đã xử lý | Giữ số lượng và tuổi chờ còn mở |
| Đóng chênh lệch bằng hoạt động | Đã cài/đã học nên đánh dấu đạt | Yêu cầu bằng chứng kết quả theo tiêu chí |

Một phép đối chiếu tốt giữ được cả điều tổ chức đang làm được, điều chưa đáp ứng và điều chưa biết. Từ đó, nhóm có thể lựa chọn thay đổi vừa đủ và kiểm chứng được, thay vì suy rằng thêm công nghệ sẽ tự tạo ra năng lực mục tiêu.