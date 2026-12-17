# Đo hiệu quả hoạt động BA và cải tiến cách làm việc

Một BA viết nhiều tài liệu chưa chắc đã giúp nhóm quyết định tốt hơn. Một đợt phân tích hoàn thành nhanh cũng có thể để lại quy tắc mơ hồ khiến nhóm phải làm lại. Đo hiệu quả hoạt động BA cần trả lời đồng thời: công việc có hỗ trợ đúng nhu cầu không, chất lượng có đủ dùng không, thời gian và công sức được sử dụng thế nào, và nhóm học được gì để làm tốt hơn.

Phép đo hữu ích giúp phát hiện điểm cần cải tiến. Nó trở nên phản tác dụng khi được dùng để làm đẹp báo cáo, so người mà không xét bối cảnh hoặc tối ưu tốc độ bằng cách bỏ qua rủi ro. BA cần cùng các bên liên quan thiết kế chỉ số, kiểm tra dữ liệu và đưa kết quả vào một vòng thay đổi có thể quan sát.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt hiệu quả hoạt động BA với kết quả chung của sản phẩm hoặc dự án.
- Chọn chỉ số phản ánh chất lượng, thời gian, công sức và khả năng hỗ trợ quyết định.
- Viết định nghĩa chỉ số có phạm vi, mẫu số, nguồn dữ liệu và giới hạn rõ ràng.
- Phân tích kết quả mà không quy mọi sai lệch cho cá nhân BA.
- Thiết kế một thử nghiệm cải tiến nhỏ và quyết định duy trì, điều chỉnh hoặc dừng dựa trên bằng chứng.

## 1. BA tạo đóng góp theo một chuỗi

```mermaid
flowchart LR
    A[Cách làm việc của BA] --> B[Thông tin rõ, đúng và đủ dùng]
    B --> C[Quyết định và thực hiện có căn cứ]
    C --> D[Hành vi vận hành được cải thiện]
    D --> E[Giá trị cho các bên liên quan]
    B --> F[Phản hồi về chất lượng phân tích]
    F --> A
    D --> G[Đánh giá giả định và kết quả]
    G --> A
```

BA đóng góp vào chuỗi nhưng không kiểm soát toàn bộ chuỗi. Ví dụ, BA làm rõ cấp duyệt và tiêu chí đúng ngưỡng tiền; nhóm phát triển thực thi; người nghiệp vụ sử dụng; cấp duyệt xử lý hàng chờ. Thời gian chờ cuối cùng còn chịu ảnh hưởng của lượng phiếu và năng lực người duyệt.

Vì thế, nên phân biệt hai nhóm câu hỏi:

| Cấp đo | Câu hỏi | Ví dụ |
|---|---|---|
| Hoạt động phân tích | BA và các bên phối hợp có tạo đủ thông tin cho quyết định với chất lượng, thời gian và công sức phù hợp không? | Thời gian để một nội dung đạt điều kiện trình quyết định; công sức làm lại do thiếu sót đã xác minh. |
| Kết quả nghiệp vụ | Sau khi thay đổi được đưa vào sử dụng, hoạt động có cải thiện không? | Thời gian chờ duyệt và tỷ lệ sai cấp. |

Không nên bỏ nhóm thứ hai vì cho rằng BA chỉ chịu trách nhiệm tài liệu. Nhưng cũng không dùng mọi kết quả nghiệp vụ như thành tích hoặc lỗi riêng của BA. Cần kiểm tra cơ chế đóng góp và những yếu tố khác tác động.

## 2. Bắt đầu từ câu hỏi cải tiến, không bắt đầu từ dữ liệu có sẵn

Nếu muốn giảm số lần phải hỏi lại quy tắc, chỉ đếm số trang tài liệu không giải quyết câu hỏi. Nếu muốn tránh quyết định bị chặn, chỉ theo dõi BA đã họp bao nhiêu giờ cũng chưa đủ.

Có thể đi theo trình tự:

1. Chọn một vấn đề ảnh hưởng công việc, chẳng hạn nhiều yêu cầu bị trả lại vì thiếu trường hợp ngoại lệ.
2. Xác định biểu hiện quan sát được và phạm vi cần đo.
3. Chọn một vài chỉ số đủ để thấy thay đổi, kèm chỉ số bảo vệ chất lượng.
4. Đo mức nền theo một định nghĩa thống nhất.
5. Tìm nguyên nhân có bằng chứng và thử một thay đổi.
6. Đo lại, kiểm tra tác động và quyết định bước tiếp theo.

Một câu hỏi cải tiến cụ thể là: “Việc dùng ví dụ tại điều kiện biên trước buổi rà soát có giảm công sức làm lại do bỏ sót quy tắc mà không kéo dài quá mức thời gian phân tích không?”. Câu hỏi này giúp chọn dữ liệu và đặt giới hạn tốt hơn mục tiêu chung chung “BA phải năng suất hơn”.

Không cần thu thập mọi chỉ số ngay từ đầu. Một bộ nhỏ, định nghĩa rõ và dùng được để quyết định thường hữu ích hơn bảng điều khiển lớn nhưng không ai giải thích được mẫu số.

## 3. Bốn góc nhìn cần cân bằng

| Góc nhìn | Điều cần hiểu | Chỉ số hoặc bằng chứng có thể dùng | Điểm cần bảo vệ |
|---|---|---|---|
| Khả năng hỗ trợ quyết định | Thông tin có giải quyết đúng câu hỏi và thể hiện bất định không? | Tỷ lệ nội dung đủ điều kiện trình quyết định ngay lần rà soát đầu; phản hồi có ví dụ của người quyết định. | Không che câu hỏi mở chỉ để được đánh dấu “sẵn sàng”. |
| Chất lượng phân tích | Có thiếu sót làm nhóm hiểu sai hoặc làm lại không? | Nội dung có thiếu sót đã xác minh; công sức làm lại; mức độ tác động. | Không đánh đồng mọi thay đổi phát sinh với lỗi BA. |
| Dòng công việc | Nội dung chờ ở đâu, mất bao lâu để đủ dùng? | Thời gian chu kỳ, thời gian chờ phản hồi, tuổi việc đang mở. | Không chỉ đo việc hoàn thành rồi bỏ những việc bị kẹt. |
| Sử dụng nguồn lực và học hỏi | Công sức có tập trung vào phần hữu ích không, cách làm mới có cải thiện không? | Công sức phân tích và làm lại theo loại việc; kết quả thử nghiệm cải tiến. | Không cắt thời gian khảo sát đến mức bỏ kiểm chứng cần thiết. |

Một chỉ số đơn lẻ dễ bị tối ưu sai. Rút ngắn thời gian chu kỳ có thể làm tăng thiếu sót; yêu cầu tài liệu quá nhiều để giảm số lần hỏi lại có thể làm chậm quyết định và tăng chi phí duy trì. Cần đánh giá tác động chung trong bối cảnh cụ thể.

## 4. Định nghĩa chỉ số trước khi xem kết quả

Mỗi chỉ số nên có một bản mô tả ngắn:

```text
Tên chỉ số và câu hỏi cần trả lời:
Đơn vị phân tích: yêu cầu, quyết định, nhóm công việc hay đợt khảo sát?
Phạm vi, kỳ đo và cách chọn nhóm dữ liệu:
Điểm bắt đầu, điểm kết thúc hoặc điều kiện được tính:
Công thức và đơn vị:
Nguồn dữ liệu, người chịu trách nhiệm:
Cách xử lý thiếu dữ liệu, việc chưa xong và ngoại lệ:
Cách phân nhóm theo quy mô, rủi ro hoặc độ phức tạp:
Phiên bản định nghĩa và giới hạn khi diễn giải:
Hành động hoặc quyết định mà chỉ số hỗ trợ:
```

Nếu thay đổi định nghĩa sau khi nhìn kết quả, cần ghi lý do và ảnh hưởng. Không thay mẫu số để vừa mục tiêu đã công bố. Nếu định nghĩa mới tốt hơn, áp dụng nhất quán khi so sánh hoặc trình bày rõ hai cách đo khác nhau.

### 4.1. Thời gian chu kỳ phân tích

Một định nghĩa dùng trong bài học:

```text
Thời gian chu kỳ của một nội dung =
  Thời điểm đạt điều kiện trình quyết định
  − Thời điểm bắt đầu phân tích nội dung đó
```

Thời gian tính theo ngày làm việc trong cùng lịch đã thống nhất. “Đạt điều kiện trình quyết định” nghĩa là nhóm đã có đủ thông tin theo mục đích quyết định, các câu hỏi mở quan trọng được thể hiện cùng tác động và người xử lý. Nó không đồng nghĩa đã được chấp thuận hay không còn bất kỳ bất định nào.

Thời gian này có thể gồm chờ phản hồi, không phải toàn bộ là công sức BA. Nếu cần tìm nguyên nhân chậm, tách các khoảng chờ và công việc thực tế theo nguồn dữ liệu đủ tin cậy.

Với việc chưa đạt điểm kết thúc, báo riêng số lượng, ngày bắt đầu và tuổi việc tại thời điểm chốt. Không gán thời gian chu kỳ bằng 0, cũng không giả vờ rằng các việc đó không tồn tại. Khi dữ liệu đủ, có thể xem phân bố hoặc các nhóm thời gian thay vì chỉ một số trung bình.

### 4.2. Tỷ lệ nội dung sẵn sàng ngay lần rà soát đầu

Đặt trước các điều kiện phù hợp với mục đích, ví dụ:

- Nhu cầu, phạm vi và người có quyền quyết định đã rõ.
- Quy tắc chính và trường hợp biên đã được kiểm tra với nguồn phù hợp.
- Dữ liệu, ngoại lệ, giả định và rủi ro quan trọng được thể hiện.
- Có tiêu chí kiểm tra đủ dùng và các liên kết cần thiết.
- Câu hỏi còn mở được ghi rõ tác động; nội dung chưa có căn cứ không bị trình bày như đã xác nhận.

Sau đó tính:

```text
Tỷ lệ sẵn sàng lần đầu (%) =
  Số nội dung đạt điều kiện tại lần rà soát đầu
  / Tổng số nội dung đã được rà soát lần đầu trong phạm vi đo
  × 100
```

Đây là quy ước của nhóm trong tình huống cụ thể, không phải điều kiện bắt buộc cho mọi phương pháp phát triển. Một nội dung được quyết định dừng vì không có giá trị vẫn có thể là nội dung đã được phân tích tốt. Ngược lại, người quyết định đồng ý vội không chứng minh phân tích đã đủ rõ.

Không dùng chỉ số để làm mọi người ngại nêu vấn đề trong buổi rà soát. Phát hiện bất định có ý nghĩa là một kết quả có ích, không nên bị che để giữ tỷ lệ đẹp.

### 4.3. Tỷ lệ nội dung phải làm lại do thiếu sót phân tích

Cần thống nhất thế nào là “thiếu sót đã xác minh”. Ví dụ: quy tắc đã có trong nguồn được xác nhận nhưng bị bỏ khỏi yêu cầu, dẫn đến người thực hiện hiểu sai. Không mặc định mọi yêu cầu bổ sung hoặc mọi lỗi phát triển đều là thiếu sót phân tích.

```text
Tỷ lệ nội dung phải làm lại (%) =
  Số nội dung có ít nhất một thiếu sót phân tích đã xác minh
  / Tổng số nội dung trong nhóm theo dõi đã qua giai đoạn quan sát thống nhất
  × 100
```

Một nội dung có ba thiếu sót vẫn chỉ được đếm một lần trong tử số này. Nếu cần đo số thiếu sót hoặc mức nghiêm trọng, dùng trường khác; không đổi cách đếm giữa các kỳ.

Phải cho các nhóm thời gian theo dõi tương đương. Nhóm vừa hoàn thành hôm qua chưa có cơ hội bộc lộ lỗi như nhóm đã vận hành một tháng. Cần ghi cửa sổ quan sát và loại nguồn được dùng để xác minh.

### 4.4. Công sức làm lại

```text
Tỷ trọng công sức làm lại (%) =
  Công sức sửa phần phân tích do thiếu sót đã xác minh
  / Tổng công sức phân tích trong cùng phạm vi
  × 100
```

Trong định nghĩa này, tổng công sức ở mẫu số **đã gồm** công sức làm lại. Dùng cùng đơn vị giờ-người và cùng phạm vi. Không đưa cả giờ phát triển vào mẫu số BA rồi gọi là công sức phân tích.

Nếu cần biết tác động toàn nhóm, có thể ghi công sức bị ảnh hưởng ở các vai trò khác một cách tách biệt. Một thiếu sót nhỏ về số lượng nhưng gây hoàn tiền trùng có thể nghiêm trọng hơn nhiều lỗi diễn đạt; phải xem cả tác động, không chỉ tổng số giờ.

## 5. Phân loại thay đổi trước khi kết luận chất lượng BA

| Tình huống | Cách xem xét | Không nên kết luận vội |
|---|---|---|
| Bỏ sót quy tắc đã được xác nhận từ đầu. | Kiểm tra nguồn, phiên bản yêu cầu và thời điểm; có thể là thiếu sót phân tích. | “Chắc chắn do người viết bất cẩn” khi chưa xét quy trình rà soát và cung cấp thông tin. |
| Chủ nghiệp vụ đổi chính sách sau baseline. | Thay đổi nhu cầu/quy tắc; phân tích tác động và quản lý theo cơ chế thay đổi. | Mọi công sức sửa đều là lỗi BA. |
| Thử nghiệm làm lộ một giả định chưa đúng. | Học hỏi mới; xem giả định đã được ghi và thử có chủ đích không. | Học được điều mới luôn chứng minh phân tích thất bại. |
| Giải pháp thực thi sai tiêu chí rõ ràng. | Kiểm tra thực hiện và kiểm chứng giải pháp. | Sửa tài liệu để làm kết quả sai trở thành đúng. |
| Dữ liệu nguồn sai hoặc đến muộn. | Kiểm tra trách nhiệm dữ liệu, khả năng phát hiện và cách phản ứng. | Toàn bộ thời gian chờ là công sức không hiệu quả của BA. |

Việc phân loại nên dựa trên bằng chứng cùng thỏa thuận giữa những người liên quan, có cách xem lại khi phát hiện dữ kiện mới. Mục tiêu là hiểu nguyên nhân và cải tiến, không phải chuyển lỗi sang vai trò khác.

Các nguyên nhân có thể thuộc cách làm chung: chưa mời đúng người, mẫu câu hỏi thiếu trường hợp biên, lịch quá gấp, nguồn chính sách khó tìm hoặc không có vòng đối chiếu. Hành động cải tiến cần tương ứng với nguyên nhân đã kiểm chứng.

## 6. Liên hệ với kết quả nghiệp vụ của luồng duyệt phiếu

Quy tắc giả lập cho ví dụ:

1. Kiểm tra trước tiên số tiền là **số nguyên dương**.
2. Số tiền hợp lệ nhưng thiếu chứng từ thì trả lại bổ sung **trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ và đủ chứng từ **dưới 20.000.000 đồng** do trưởng bộ phận duyệt.
4. Phiếu hợp lệ và đủ chứng từ **từ 20.000.000 đồng** do giám đốc duyệt.
5. Đo thời gian chờ và tỷ lệ sai cấp.

Một thiếu sót phân tích có thể là yêu cầu chỉ ghi “trên 20 triệu đến giám đốc”, bỏ đúng trường hợp 20 triệu. Một thay đổi chính sách trong tương lai là việc người có thẩm quyền quyết định ngưỡng khác; hai tình huống không được gộp thành cùng một loại làm lại.

Nhóm cải tiến cách phân tích bằng việc đối chiếu một bảng ví dụ trước rà soát: số tiền 0, số âm, số có phần lẻ, phiếu 25 triệu thiếu chứng từ, 19.999.999 đồng đủ chứng từ và đúng 20.000.000 đồng đủ chứng từ. Mục đích là phát hiện hiểu sai trình tự và điều kiện biên sớm. Không tự làm tròn phần lẻ để qua kiểm tra.

Có thể đo hoạt động BA bằng số nội dung phải sửa do bỏ sót quy tắc, công sức sửa và khả năng sẵn sàng trình quyết định. Khi giải pháp được dùng, đo thêm kết quả nghiệp vụ:

```text
Thời gian chờ ở hàng đợi duyệt =
  Thời điểm bắt đầu xem xét − Thời điểm được giao vào hàng đợi

Tỷ lệ sai cấp (%) =
  Số phiếu đủ điều kiện được phân lần đầu sai cấp
  / Tổng số phiếu đủ điều kiện đã được phân cấp lần đầu
  × 100
```

Phiếu đủ điều kiện có số tiền nguyên dương và đủ chứng từ. Mỗi phiếu tính theo lần phân cấp đầu; sửa lại không xóa lỗi cũ. Khi không có phiếu thuộc mẫu số, tỷ lệ chưa xác định. Lỗi cho phiếu chưa đủ điều kiện lọt vào hàng duyệt được báo riêng.

Với phiếu chưa bắt đầu xem xét, theo dõi số lượng và tuổi hàng chờ tại thời điểm chốt, không gán bằng 0. Mốc có quyết định không thay thế mốc bắt đầu xem xét vì còn gồm thời gian xử lý.

Nếu chất lượng phân tích tốt hơn nhưng thời gian chờ chưa giảm, cần kiểm tra triển khai, việc sử dụng, tải công việc và năng lực duyệt. Nếu thời gian chờ giảm, vẫn cần xác định những yếu tố khác đã thay đổi trước khi quy toàn bộ công lao cho cách làm BA mới.

## 7. Đưa phép đo vào một vòng cải tiến nhỏ

Một vòng cải tiến có thể tổ chức như sau:

| Bước | Câu hỏi | Ví dụ |
|---|---|---|
| Xác định vấn đề | Điều gì đang ảnh hưởng quyết định hoặc làm việc lại? | Hay bỏ trường hợp đúng ngưỡng tiền. |
| Đo mức nền | Hiện tượng xảy ra bao nhiêu, ở loại việc nào? | Thống kê nội dung có thiếu sót và công sức sửa trong nhóm theo dõi. |
| Tìm nguyên nhân | Bằng chứng nào chỉ ra điểm cần sửa? | Câu hỏi khảo sát chỉ có ví dụ dưới và trên ngưỡng; chưa kiểm tra đúng ngưỡng. |
| Đặt giả thuyết | Thay đổi nào có thể giúp, vì sao? | Bảng ví dụ biên trước rà soát giúp phát hiện sai cách diễn đạt sớm. |
| Thử ở phạm vi nhỏ | Ai làm, trong bao lâu, dữ liệu nào được giữ? | Áp dụng cho nhóm nội dung tiếp theo, lưu thời gian chuẩn bị và kết quả rà soát. |
| Đánh giá | Chất lượng có tốt hơn, chi phí và tác động phụ thế nào? | Xem làm lại, thời gian chu kỳ, phản hồi và mức nghiêm trọng lỗi. |
| Quyết định | Giữ, điều chỉnh hay dừng thử nghiệm? | Giữ bảng ví dụ nhưng rút gọn phần trùng, tiếp tục theo dõi. |

Đừng thay nhiều thứ cùng lúc rồi kết luận một thay đổi cụ thể đã tạo kết quả. Trong thực tế có thể không kiểm soát hết yếu tố, nhưng cần ghi điều gì cùng thay đổi, chẳng hạn thêm người rà soát hoặc giảm độ phức tạp công việc.

Giao người phụ trách, ngày xem lại và tiêu chí quyết định. “Cần cải thiện giao tiếp” chưa phải hành động đủ cụ thể. “Gửi ba câu hỏi chưa rõ cùng ví dụ trước workshop một ngày, người chủ trì đối chiếu đầu buổi trong hai tuần thử nghiệm” là một thay đổi có thể thực hiện và quan sát.

## 8. Những cách đo dễ làm sai hành vi

- **Đếm số trang hoặc số yêu cầu như sản lượng duy nhất:** khuyến khích chia nhỏ và viết dài mà chưa chắc tăng giá trị.
- **Chỉ khen thời gian ngắn:** khuyến khích bỏ khảo sát, giấu câu hỏi mở hoặc chuyển việc khó sang kỳ khác.
- **Đặt mục tiêu không có bất kỳ thay đổi nào:** khiến nhóm ngại phản hồi và ngại học từ thử nghiệm.
- **Gán mọi lỗi cho người viết yêu cầu:** làm mất động lực chia sẻ sai lệch và bỏ qua nguyên nhân trong phối hợp.
- **So người khác phạm vi:** BA làm tích hợp nhiều hệ thống không thể được so trực tiếp với BA xử lý một biểu mẫu đơn giản chỉ bằng số nội dung hoàn thành.
- **Đổi cách đếm giữa kỳ:** tạo xu hướng giả và làm người đọc tin vào cải thiện không có thật.

Khi báo cáo theo cá nhân là cần thiết trong cơ chế tổ chức, vẫn phải xét vai trò, phạm vi được giao, cơ hội tác động và chất lượng nguồn dữ liệu. Với mục tiêu cải tiến cách làm, dữ liệu theo dòng công việc hoặc theo nhóm thường giúp tìm vấn đề phối hợp tốt hơn một bảng xếp hạng người.

Phản hồi định tính cũng cần thiết. Hỏi người quyết định “phần nào đã giúp anh chọn được phương án?” và “điều gì vẫn chưa rõ khi quyết định?” thường hữu ích hơn chỉ xin một điểm hài lòng. Cần bảo vệ người phản hồi, tránh ghi chi tiết nhận diện ngoài mục đích sử dụng.

## 9. Bài thực hành: đánh giá một thử nghiệm cải tiến

### Đề bài và dữ liệu

Một nhóm BA thử dùng bảng ví dụ về điều kiện biên và ngoại lệ trước lần rà soát đầu. Nhóm so sánh hai đợt nội dung phân tích giả lập. Mỗi đợt có năm nội dung đã hoàn thành và đã có **cùng cửa sổ quan sát mười ngày làm việc** sau khi hoàn thành. Hai đợt áp dụng cùng định nghĩa ở mục 4.

Tất cả công sức trong bảng là của hoạt động phân tích, tính bằng giờ-người; tổng công sức đã gồm công sức làm lại. Công sức làm lại chỉ ghi cho thiếu sót đã được nhóm xác minh theo tiêu chí thống nhất.

| Đợt | Mã | Thời gian chu kỳ (ngày làm việc) | Sẵn sàng ngay rà soát đầu? | Có thiếu sót phải làm lại? | Công sức làm lại (giờ) |
|---|---|---:|---|---|---:|
| Trước thử nghiệm | B01 | 2 | Có | Không | 0 |
| Trước thử nghiệm | B02 | 4 | Không | Có | 4 |
| Trước thử nghiệm | B03 | 4 | Có | Không | 0 |
| Trước thử nghiệm | B04 | 6 | Không | Có | 6 |
| Trước thử nghiệm | B05 | 9 | Có | Không | 0 |
| Sau thử nghiệm | A01 | 2 | Có | Không | 0 |
| Sau thử nghiệm | A02 | 3 | Có | Không | 0 |
| Sau thử nghiệm | A03 | 3 | Có | Không | 0 |
| Sau thử nghiệm | A04 | 4 | Không | Có | 3 |
| Sau thử nghiệm | A05 | 8 | Có | Không | 0 |

Thông tin bổ sung:

- Tổng công sức phân tích của nhóm năm nội dung trước thử nghiệm: **40 giờ**; sau thử nghiệm: **38 giờ**.
- Tại thời điểm chốt, đợt trước còn **hai nội dung đang mở**, tuổi lần lượt **12 và 15 ngày làm việc**; đợt sau còn **một nội dung đang mở**, tuổi **11 ngày làm việc**. Chúng chưa có thời gian chu kỳ hoàn tất và chưa vào nhóm năm nội dung ở bảng.
- Nhóm chưa xác minh hai đợt có độ phức tạp và điều kiện cung cấp thông tin tương đương hay không.
- Chưa có dữ liệu vận hành sản phẩm sau thay đổi để đánh giá thời gian chờ duyệt hoặc tỷ lệ sai cấp nghiệp vụ.

Thực hiện:

1. Tính thời gian chu kỳ trung bình, tỷ lệ sẵn sàng ngay lần đầu, tỷ lệ nội dung phải làm lại và tỷ trọng công sức làm lại của mỗi đợt.
2. Viết nhận xét về cải thiện quan sát được, kèm đúng đơn vị khi so sánh tỷ lệ.
3. Giải thích cách báo các nội dung còn mở và vì sao không gán chúng bằng 0.
4. Chỉ ra ít nhất ba điều chưa thể kết luận từ dữ liệu.
5. Đề xuất vòng thử tiếp theo, gồm hành động, dữ liệu cần thu, người phụ trách và điều kiện xem lại.

Hãy tự tính và viết nhận xét trước khi đọc phần đối chiếu.

### Tự đối chiếu

**1. Các chỉ số**

```text
Trước thử nghiệm:
  Thời gian chu kỳ trung bình = (2 + 4 + 4 + 6 + 9) / 5 = 5 ngày làm việc
  Sẵn sàng lần đầu = 3 / 5 × 100 = 60%
  Nội dung phải làm lại = 2 / 5 × 100 = 40%
  Công sức làm lại = 4 + 6 = 10 giờ
  Tỷ trọng công sức làm lại = 10 / 40 × 100 = 25%

Sau thử nghiệm:
  Thời gian chu kỳ trung bình = (2 + 3 + 3 + 4 + 8) / 5 = 4 ngày làm việc
  Sẵn sàng lần đầu = 4 / 5 × 100 = 80%
  Nội dung phải làm lại = 1 / 5 × 100 = 20%
  Công sức làm lại = 3 giờ
  Tỷ trọng công sức làm lại = 3 / 38 × 100 ≈ 7,89%
```

Công sức làm lại đã nằm trong 40 và 38 giờ; không cộng thêm lần nữa vào mẫu số.

**2. Nhận xét về thay đổi**

Trong nhóm năm nội dung đã hoàn thành ở mỗi đợt, thời gian chu kỳ trung bình giảm từ năm xuống bốn ngày làm việc, tương đương giảm 20% so với mức trước. Tỷ lệ sẵn sàng lần đầu tăng 20 điểm phần trăm; tỷ lệ nội dung phải làm lại giảm 20 điểm phần trăm. Tỷ trọng công sức làm lại giảm khoảng 17,11 điểm phần trăm.

Có thể nêu công sức làm lại giảm từ mười xuống ba giờ trong các nhóm đang xét. Chưa nên gọi chênh lệch đó là khoản tiết kiệm chắc chắn cho mọi đợt sau, vì phạm vi và độ phức tạp chưa được đối chiếu.

**3. Việc còn mở phải được nhìn thấy**

Báo riêng hai nội dung trước thử nghiệm với tuổi 12, 15 ngày và một nội dung sau thử nghiệm với tuổi 11 ngày tại thời điểm chốt. Không đưa chúng vào công thức thời gian chu kỳ hoàn tất như thể bằng 0; cũng không dùng tuổi hiện tại như thời gian hoàn tất rồi coi hai chỉ số là giống nhau.

Chỉ số trung bình của việc hoàn thành có thể bỏ sót những việc bị kẹt lâu. Cần xem nguyên nhân các việc mở, thời điểm chốt, nhóm bắt đầu trong kỳ và năng lực xử lý khi đánh giá dòng công việc chung.

**4. Những điều chưa thể kết luận**

- Chưa chứng minh bảng ví dụ mới là nguyên nhân duy nhất của cải thiện; nguồn dữ liệu, độ phức tạp hoặc người rà soát có thể khác.
- Chưa chứng minh kết quả bền vững vì mỗi nhóm mới có năm nội dung và còn việc đang mở.
- Chưa biết các thiếu sót có cùng mức nghiêm trọng; ít lỗi hơn chưa chắc giảm rủi ro nhiều hơn.
- Chưa có căn cứ kết luận thời gian chờ duyệt hoặc tỷ lệ sai cấp nghiệp vụ đã cải thiện.
- Chưa thể xếp hạng năng lực cá nhân BA từ dữ liệu tổng hợp này.

**5. Một vòng thử tiếp theo**

Tiếp tục dùng bảng ví dụ ở nhóm nội dung kế tiếp có phân loại độ phức tạp và rủi ro. Người phụ trách phân tích giữ định nghĩa chỉ số, ghi thời gian chuẩn bị bảng ví dụ, công sức làm lại, mức độ thiếu sót và tuổi việc đang mở. Người rà soát cùng xác minh phân loại làm lại để tránh tự chấm theo ý muốn.

Chốt trước cửa sổ theo dõi mười ngày làm việc cho từng nội dung như đợt trước; chỉ so kết quả khi các nội dung đã đủ thời gian quan sát, đồng thời báo riêng phần chưa đủ. Đến buổi xem lại đã thống nhất, đánh giá liệu chất lượng có tiếp tục tốt hơn, chi phí chuẩn bị có phù hợp và vấn đề nào vẫn còn. Duy trì bảng ví dụ nếu bằng chứng ủng hộ; điều chỉnh hoặc thu hẹp nếu nó gây thêm công việc mà không giải quyết nguyên nhân.

Khi sản phẩm đi vào sử dụng, bổ sung đo kết quả nghiệp vụ theo định nghĩa đã xác nhận và trách nhiệm vận hành được giao. Cách đo hoạt động BA và cách đo giá trị sau thay đổi cần nối với nhau, đồng thời giữ đúng phạm vi mà từng loại dữ liệu có thể chứng minh.