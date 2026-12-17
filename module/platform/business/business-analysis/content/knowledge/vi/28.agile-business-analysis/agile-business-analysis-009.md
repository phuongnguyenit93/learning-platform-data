# Phân biệt tiêu chí chấp nhận của một story với Definition of Done

## 1. Hai câu hỏi khác nhau khi nói một phần việc đã xong

Một nhóm trình diễn story chọn cấp duyệt. Tám trường hợp nghiệp vụ đều cho kết quả đúng trong bản thử. Nhưng thay đổi mới chưa được ghép với luồng đang dùng, chưa kiểm tra ảnh hưởng đến quyền và chưa có hiện vật xác nhận phiên bản bàn giao. Nhóm có thể nói đã kiểm chứng tám hành vi trong phạm vi thử; chưa nên dùng kết quả đó để khẳng định phần việc đã hoàn thành theo mọi điều kiện chất lượng.

Một nhóm khác có mã đã được xem xét, build thành công và các phép kiểm tra kỹ thuật đang xanh. Tuy nhiên, phiếu thiếu chứng từ vẫn bị tạo cấp rồi mới trả lại. Checklist kỹ thuật không làm hành vi đó thành đúng nghiệp vụ.

Hai câu hỏi cần được giữ riêng:

- **Tiêu chí chấp nhận của story:** trong phạm vi câu chuyện này, kết quả hoặc hành vi cụ thể nào phải đúng?
- **Definition of Done, viết tắt DoD:** phần sản phẩm được coi là hoàn thành phải đạt những điều kiện chất lượng chung nào, với bằng chứng nào?

Cần đồng thời làm rõ cả hai. Một bên không thay cho bên kia. Chúng cũng không tự thay quyền chấp nhận, quyết định phát hành hoặc bằng chứng về lợi ích sau khi đưa vào dùng.

Sau bài học, người học có thể phân loại điều kiện, viết tiêu chí theo hành vi, xây một DoD dùng chung có phạm vi rõ, liên kết bằng chứng và báo trạng thái trung thực. Người học cũng biết xử lý khi tiêu chí đổi, khi phát hiện Gap hoặc khi một bên muốn hạ chuẩn để kết thúc công việc.

**Phạm vi bài:** tình huống duyệt phiếu chi phí. Mọi mã story, phiên bản, kết quả giả lập và DoD mẫu đều dùng cho học tập, không phải quy trình được áp cho một đội thật. Không ghép dữ liệu hoàn tiền, hai CRM, ba hồ sơ nhà cung cấp hoặc API giao hàng vào bài.

## 2. Tiêu chí chấp nhận mô tả phạm vi đúng của một story

Tiêu chí chấp nhận, gọi tắt là AC trong các bảng của bài, là những điều kiện cụ thể giúp xác định story có đáp ứng nhu cầu đã thống nhất hay không. Chúng nên mô tả dữ liệu, điều kiện, hành động và kết quả có thể quan sát hoặc đối chiếu.

Ví dụ story:

> ST-01: Người gửi cần phiếu được kiểm tra đầu vào và chỉ khi đủ điều kiện mới giao đúng cấp, để tránh phân công sớm hoặc sai ngưỡng.

Tiêu chí của ST-01 cần nói rõ số tiền nào hợp lệ, khi thiếu chứng từ thì điều gì xảy ra và chính ngưỡng 20 triệu thuộc ai. Chúng không chỉ là “có biểu mẫu” hoặc “xử lý xong”.

Đặc điểm của một AC hữu ích:

- Có liên hệ với nhu cầu và phạm vi story.
- Diễn đạt kết quả thay vì khóa một thiết kế kỹ thuật không có căn cứ.
- Nêu điều kiện, dữ liệu và trường hợp biên cần thiết.
- Có cách kiểm chứng và xác định bằng chứng.
- Không để các từ như “đúng”, “nhanh”, “an toàn” hoặc “đầy đủ” đứng một mình mà không được làm rõ.

AC không chỉ giới hạn ở chức năng nhìn thấy trên màn hình. Một story có thể cần quyền, bảo toàn lịch sử, đặc điểm dữ liệu hoặc một mức hiệu năng cụ thể nếu có căn cứ và phạm vi được xác nhận. Không tự đặt một thời gian phản hồi hay SLA khi đề chưa có.

AC cũng không nhất thiết là danh sách mọi ca kiểm tra. Một tiêu chí có thể cần nhiều ca biên, vai trò hoặc kênh để kiểm chứng. Ví dụ “số tiền là số nguyên dương” cần xét 0, âm, thập phân và số nguyên dương, cùng các dạng đầu vào khác nếu chúng nằm trong phạm vi thật.

Câu chuyện ngắn tạo bối cảnh; AC cùng ví dụ và trao đổi làm rõ cách hiểu. Không coi một câu theo mẫu “Là… tôi cần… để…” là đã đủ chi tiết để thực hiện và nghiệm thu.

## 3. Definition of Done giữ điều kiện chất lượng chung

DoD tạo một cách hiểu chung về khi nào một phần sản phẩm đạt mức hoàn thành được yêu cầu. Nó có thể gồm điều kiện tích hợp, kiểm tra, chất lượng dữ liệu, quyền, tài liệu cần thiết và khả năng bàn giao phù hợp với sản phẩm cùng tổ chức.

Trong bài, dùng một **DoD mẫu do đội giả lập thống nhất**, không coi đây là danh sách bắt buộc cho mọi dự án hay một trích dẫn quy tắc của một framework cụ thể. Cách tổ chức trách nhiệm có thể khác; điều cần giữ là các bên có chung định nghĩa, nguồn chuẩn có thẩm quyền và bằng chứng.

Một DoD tốt cần:

1. Dùng chung trong phạm vi sản phẩm hoặc đội đã xác định, thay vì mỗi story tự hạ chuẩn.
2. Mô tả điều kiện có thể kiểm tra, không chỉ một lời khẳng định “đạt chất lượng cao”.
3. Gắn kiểm tra với loại thay đổi và tác động, không yêu cầu máy móc mọi phép thử không liên quan.
4. Nói rõ hiện vật hoặc bằng chứng nào giúp biết đã đạt.
5. Có cách quản lý phiên bản và xem lại khi sản phẩm hoặc yêu cầu chất lượng đổi.

Ví dụ, DoD có thể yêu cầu các thay đổi tác động phân quyền phải được kiểm tra tích hợp theo vai trò liên quan. Nó không nhất thiết chép lại mọi ngưỡng duyệt và giá trị tiền của từng story. Các giá trị cụ thể vẫn nằm ở quy tắc và AC được liên kết.

Nếu có chuẩn chất lượng chung của tổ chức áp dụng, một đội không tự bỏ bằng cách viết DoD riêng nhẹ hơn. Cần xác định nguồn, phạm vi và thẩm quyền thay đổi. Bài không giả định có một chuẩn tổ chức cụ thể chưa được cung cấp.

DoD không phải chỉ là danh sách thao tác “đã mở công cụ”, “đã họp” hoặc “đã gửi tài liệu”. Cần kết quả của hoạt động: kiểm tra nào, phiên bản nào, còn lỗi gì và đã đáp ứng điều kiện hay chưa.

## 4. So sánh trực tiếp hai loại điều kiện

| Khía cạnh | AC của story | DoD dùng chung |
|---|---|---|
| Câu hỏi | Story phải làm đúng điều gì trong phạm vi này? | Phần được bàn giao phải đạt mức hoàn thành/chất lượng chung nào? |
| Độ đặc thù | Gắn người dùng, quy tắc và tình huống cụ thể | Áp dụng nhất quán cho các thay đổi thuộc phạm vi, có điều kiện theo tác động |
| Ví dụ | Đúng 20.000.000 đồng và đủ chứng từ thì chọn giám đốc | Thay đổi đã tích hợp và các kiểm tra bắt buộc liên quan đã có kết quả đạt |
| Dữ liệu cụ thể | Giá trị biên, trạng thái, quyền, trường hoặc kết quả của story | Cách yêu cầu bằng chứng, kiểm tra chất lượng và xử lý phần chưa đạt |
| Ai tham gia | Người hiểu nhu cầu, chủ quy tắc, người thực hiện và kiểm tra | Các vai trò tạo và chịu chất lượng sản phẩm theo cơ chế tổ chức |
| Khi thay đổi | Nhu cầu hoặc cách hiểu cụ thể đổi, cần xem tác động và phạm vi | Chuẩn chất lượng hoặc cách bảo đảm chất lượng đổi, cần áp dụng nhất quán |
| Điều không thay thế | Không thay điều kiện tích hợp, chất lượng chung hay quyết định phát hành | Không tự diễn đạt đầy đủ mọi quy tắc riêng của story |

Sự phân biệt không có nghĩa hai bên không được liên hệ hoặc có phần giao nhau. DoD có thể yêu cầu các tiêu chí và phép kiểm tra liên quan được đáp ứng; AC có thể chứa một yêu cầu chất lượng đặc thù. Điều quan trọng là biết điều kiện có nguồn ở đâu, áp dụng cho phần nào và bằng chứng nào được dùng.

Không sao chép một câu vào hai danh sách rồi coi như có hai lớp kiểm soát độc lập. Có thể dẫn từ DoD tới bộ yêu cầu và phép kiểm tra hiện hành. Cũng không xóa AC cụ thể chỉ vì DoD có dòng “kiểm tra đã chạy”. Một hoạt động chạy xong có thể cho kết quả không đạt.

## 5. Tách thêm việc chấp nhận và quyết định phát hành

| Khái niệm | Ý nghĩa trong bài | Điều chưa được suy ra |
|---|---|---|
| AC đạt | Hành vi cụ thể đã được kiểm chứng trong phạm vi | Chưa tự đủ mọi điều kiện chất lượng chung |
| DoD đạt | Có bằng chứng mức chất lượng chung được yêu cầu | Chưa tự nói mọi lợi ích kinh doanh đã hiện thực hóa |
| Chấp nhận kết quả | Vai trò được giao xem bằng chứng và kết luận theo quyền | Không tự thay tiêu chí hoặc bỏ điều kiện bắt buộc |
| Cho phép phát hành hoặc dùng thật | Quyết định về phạm vi, thời điểm và điều kiện vận hành | Không tự xảy ra chỉ vì một story đạt hoặc buổi trình diễn đã diễn ra |
| Lợi ích được xác nhận | Có kết quả sử dụng hoặc dòng tiền trong kỳ được đo | Không chỉ dựa số story xong hoặc mã đã được ghép |

Có thể một phần đạt AC và DoD nhưng chưa đưa vào dùng vì cần đào tạo, mốc chuyển đổi hoặc quyết định về phạm vi. Cần xác định điều kiện nào phải nằm ngay trong DoD của sản phẩm, điều kiện nào thuộc quyết định phát hành riêng theo cách làm được tổ chức xác nhận. Không tùy tiện đẩy một điều kiện chất lượng chưa đạt sang “việc phát hành” để gọi phần việc là Done.

Nếu DoD đã bao gồm điều kiện phát hành nào, phải đạt chính điều kiện đó theo phạm vi. Ngược lại, một yêu cầu thời điểm công bố không nhất thiết làm thay đổi hành vi của mỗi story. Hãy ghi rõ cách phân chia trong thỏa thuận làm việc.

Một khái niệm khác là điều kiện “đủ rõ để bắt đầu”, đôi khi đội lập thành checklist riêng. Nó phục vụ chuẩn bị, không thay AC hoặc DoD, và không phải bắt buộc mọi đội phải có một tài liệu tên giống nhau. Story đủ rõ để làm chưa có nghĩa kết quả đã đạt.

## 6. Quy tắc của ca duyệt và AC cho ST-01

Giữ nguyên dữ kiện:

1. Trước tiên kiểm tra số tiền là **số nguyên dương**. Số 0, số âm và số có phần thập phân không hợp lệ; không làm tròn để hợp lệ hóa.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, trả lại để bổ sung **trước khi chọn hoặc tạo cấp duyệt**.
3. Chỉ khi hợp lệ và đủ chứng từ mới chọn trưởng bộ phận nếu dưới 20.000.000 đồng, giám đốc nếu từ 20.000.000 đồng.
4. Cần đo thời gian chờ và tỷ lệ sai cấp.

ST-01 trong bài tập trung kiểm tra đầu vào và giao cấp. Nó không tự bao gồm toàn bộ quyết định duyệt hoặc lợi ích vận hành. Những yêu cầu dữ liệu cần để giữ cấp giao đầu được làm rõ trong ST-01; mốc bắt đầu và báo cáo chờ sẽ có story ST-02 riêng với dữ liệu nguồn cần thiết. Không vì chia story mà bỏ các điều kiện trước khi công bố số đo hoặc đưa luồng đầy đủ vào dùng.

AC mẫu của ST-01:

| Mã | Điều kiện cụ thể của story | Bằng chứng cần có |
|---|---|---|
| AC1 | Số tiền không nguyên dương bị từ chối trước chọn cấp; không làm tròn | Đầu vào, kết quả và dấu vết không tạo cấp cho các ca 0, âm, thập phân |
| AC2 | Số tiền hợp lệ nhưng thiếu chứng từ thì trả lại, chưa chọn hoặc tạo cấp | Trạng thái và trình tự sự kiện của phiếu thiếu chứng từ |
| AC3 | Hợp lệ, đủ chứng từ, dưới 20 triệu thì chọn trưởng bộ phận | Dữ liệu và cấp giao đầu với giá trị sát dưới ngưỡng |
| AC4 | Hợp lệ, đủ chứng từ, từ 20 triệu thì chọn giám đốc | Chính giá trị 20 triệu và giá trị trên ngưỡng |
| AC5 | Lần giao đầu, thời điểm giao và lịch sử đổi cấp nếu có được giữ để đối chiếu | Mã phiếu, dữ liệu đầu, lịch sử và phép tra sau thay đổi được phép |
| AC6 | Kết quả gửi được gắn đúng phiếu và được trả cho người gửi trong phạm vi quyền đã xác nhận | Ca theo tài khoản, mã phiếu, kết quả và quyền tương ứng |

AC5 và AC6 là cách diễn đạt bổ sung giả lập để kết quả có thể tra và sử dụng đúng trong phạm vi bài. Cần xác nhận chi tiết quyền, sự kiện và cách giữ lịch sử khi áp dụng thật, không tự gán người quản trị được đổi mọi cấp hoặc duyệt thay.

Chọn đúng cấp chưa có nghĩa người đó đã duyệt. Nếu phần phát hành thật còn cần nhận việc, bắt đầu, quyết định và xem trạng thái, những yêu cầu liên quan phải có story hoặc điều kiện tương ứng; ST-01 đạt một mình chưa là toàn bộ luồng sẵn sàng.

## 7. Bộ ca minh họa cho AC của story

Các ca sau giúp kiểm tra AC1–AC4; chúng chưa tự bao phủ AC5–AC6, quyền ghi quyết định, báo cáo chờ hoặc mọi điều kiện chất lượng khác.

| Ca | Số tiền, đồng | Chứng từ | Kết quả kỳ vọng | AC chính |
|---|---:|---|---|---|
| T01 | 0 | Thiếu | Từ chối về số tiền; không chọn cấp | AC1 |
| T02 | -100.000 | Đủ | Từ chối về số tiền; không chọn cấp | AC1 |
| T03 | 12.000.000,5 | Đủ | Từ chối vì không nguyên, không làm tròn; không chọn cấp | AC1 |
| T04 | 12.000.000 | Thiếu | Trả lại bổ sung trước tạo cấp | AC2 |
| T05 | 20.000.000 | Thiếu | Trả lại bổ sung trước tạo cấp | AC2 |
| T06 | 19.999.999 | Đủ | Chọn trưởng bộ phận | AC3 |
| T07 | 20.000.000 | Đủ | Chọn giám đốc | AC4 |
| T08 | 20.000.001 | Đủ | Chọn giám đốc | AC4 |

Một ca dạng “Cho trước – Khi – Thì”:

```text
Cho trước: phiếu có số tiền 20.000.000 đồng, là số nguyên dương,
nhưng thiếu chứng từ theo điều kiện đã xác nhận.
Khi: người gửi gửi phiếu trong kênh và phạm vi của ST-01.
Thì: hệ thống trả lại để bổ sung trước khi chọn hoặc tạo cấp duyệt.
Bằng chứng: đầu vào, mã phiếu/lần gửi, trạng thái trả lại,
phiên bản cấu hình và dấu vết phù hợp để kiểm tra trình tự.
```

Một màn hình trả lại không đủ nếu hệ thống đã chọn giám đốc rồi xóa cấp. Khi đó AC2 không đạt. Nếu chưa có dấu vết để biết, AC2 chưa được chứng minh đầy đủ; không tự ghi đạt vì không thấy cấp hiện tại.

T07 kiểm tra chính ngưỡng. Câu “trên 20 triệu” bỏ sót 20 triệu và không tương đương quy tắc đã cho. Nếu đầu vào bị làm tròn trước khi thử T03, ca đó không còn kiểm chứng được việc từ chối số không nguyên.

AC5 cần ca đổi cấp được phép và tra lại cấp đầu/lịch sử. AC6 cần ca tài khoản xem đúng kết quả của đúng phiếu. Không gắn một dấu kiểm ở T07 rồi dẫn nó như bằng chứng cho toàn bộ story.

Nếu phạm vi có nhiều kênh nhập, cần kiểm tra cách yêu cầu áp dụng cho các kênh đó. Một giao diện đúng không tự chứng minh dữ liệu nhập tệp hoặc dịch vụ đều bị kiểm soát tương đương. Bài chưa đưa các kênh khác vào phạm vi, nên chúng là câu hỏi cần chốt khi mở rộng.

## 8. DoD mẫu dùng chung cho các story trong tình huống

Giả định đội học tập thống nhất DoD **D-v1** áp dụng cho phần sản phẩm mà họ bàn giao. Nội dung sau là mẫu cần điều chỉnh theo sản phẩm thật, không phải một chuẩn bên ngoài đã được cung cấp.

| Mã | Điều kiện chung | Bằng chứng minh họa |
|---|---|---|
| D1 | Thay đổi được xem xét theo cách làm của đội và gắn với yêu cầu/phiên bản đúng | Hiện vật thay đổi, người xem xét và nội dung phát hiện đã xử lý |
| D2 | Các AC cùng phép kiểm tra bắt buộc liên quan đã được thực hiện và đạt; không che ca thất bại hoặc chưa chạy | Bộ ca, đầu vào, kết quả, phiên bản và phần bao phủ rõ |
| D3 | Phần thay đổi đã tích hợp với các thành phần thật cần thiết trong môi trường được xác định cho mức hoàn thành này | Kết quả điểm nối, nguồn dữ liệu, trạng thái và thành phần; phần bị thay thế phải được nêu và không dùng để thay kết luận tích hợp thật |
| D4 | Ảnh hưởng tới quyền và dữ liệu được kiểm tra trong phạm vi thay đổi | Vai trò được phép/không được phép, dữ liệu được đọc hoặc thay, hiện vật kết quả |
| D5 | Lịch sử, sự kiện và phép đối chiếu liên quan giữ đúng ý nghĩa; thay đổi cấu trúc dữ liệu nếu có được kiểm tra | Mã, dữ liệu trước/sau, liên kết và kết quả kiểm tra theo tác động |
| D6 | Các hành vi liên quan có nguy cơ bị ảnh hưởng vẫn đạt sau thay đổi | Phép kiểm tra lại được chọn theo tác động, kết quả và lý do phạm vi |
| D7 | Hướng dẫn, cấu hình và hiện vật bàn giao cần thiết được cập nhật đủ cho phạm vi | Phiên bản hiện hành, người nhận, cách triển khai/duy trì cần thiết và phần đã kiểm chứng |
| D8 | Không còn lỗi thuộc nhóm không được chấp nhận theo quy tắc đã thống nhất; các vấn đề khác được ghi và xử lý theo cơ chế có thẩm quyền | Danh sách lỗi, căn cứ phân loại, kết quả sửa và quyết định liên quan nếu được phép |

D8 không cho phép hạ lỗi quy tắc bắt buộc xuống “rủi ro đã ghi nhận” để cho qua. Nếu T05 tạo cấp trước bổ sung, phần liên quan chưa đạt. Bài không tự định nghĩa một mức nghiêm trọng bằng số thay cho tiêu chí thật của tổ chức.

Không phải mọi story đều thay cơ sở dữ liệu, quyền hoặc hướng dẫn người dùng. DoD có thể có điều kiện theo tác động: đánh giá đúng phần áp dụng, ghi lý do và cách xác nhận theo thỏa thuận, không tự đánh dấu “không áp dụng” để né kiểm tra. Việc một story không thêm bảng mới cũng không loại nhu cầu đối chiếu dữ liệu mà nó đang sử dụng.

D2 trong mẫu này bao gồm yêu cầu AC đạt. Vì vậy, nếu một AC bắt buộc còn thất bại hoặc chưa có đủ bằng chứng, không thể vừa khẳng định D-v1 đầy đủ đã đạt. Câu “checklist kỹ thuật khác đã xanh” chỉ nói một phần kiểm tra chung, không phải DoD hoàn chỉnh của mẫu.

Điểm phân biệt vẫn cần giữ: AC mô tả **điều cụ thể phải đúng**; D2 và các mục còn lại mô tả **điều kiện hoàn thành và bảo đảm chất lượng phải có**. Một bộ ca có kết quả đạt đáp ứng một phần DoD, chưa tự thay D1 hoặc D3–D8.

Một đội có thể tổ chức DoD khác. Nếu DoD của họ không nhắc rõ AC, vẫn không nên nhận story đã đáp ứng nhu cầu khi AC sai. Cần xem chuẩn hiện hành và cách diễn đạt trạng thái, không tạo một kẽ hở thuật ngữ để gọi sản phẩm sai yêu cầu là hoàn thành.

## 9. Bản đồ bằng chứng giúp tránh một dấu kiểm cho mọi điều kiện

Có thể lập hai chiều truy vết:

| Yêu cầu hoặc điều kiện | Bằng chứng cụ thể cần có | Điều chưa được suy ra |
|---|---|---|
| AC1: số nguyên dương | T01–T03 cùng đầu vào và dấu vết | Chưa chứng minh kênh ngoài phạm vi hoặc quyền đọc phiếu |
| AC2: chứng từ trước cấp | T04–T05 với trình tự sự kiện | Một ảnh màn hình cuối chưa đủ |
| AC3–AC4: ngưỡng | T06–T08 với đủ điều kiện | Chưa có quyết định duyệt của người có thẩm quyền |
| AC5: giữ giao đầu | Ca đổi cấp và tra lịch sử | Cấu trúc có cột chưa chứng minh dữ liệu được ghi đúng |
| AC6: kết quả đúng phiếu/quyền | Ca tài khoản và mã phiếu liên quan | Chưa chứng minh mọi quyền duyệt hoặc mọi vai trò sản phẩm |
| D3: tích hợp | Luồng qua các thành phần và nguồn cần thiết | Kết quả dùng bản thay thế chưa tự là kết quả trên nguồn thật |
| D6: không làm hỏng phần liên quan | Bộ kiểm tra lại theo phân tích tác động | Một ca mới đạt chưa bảo đảm các nhánh cũ vẫn đúng |
| D7: bàn giao đủ | Hiện vật đúng phiên bản, có người nhận và phạm vi | Gửi một đường dẫn chưa chứng minh nội dung đủ hoặc đã đúng |

Bằng chứng nên giữ mã, môi trường, phiên bản, người quan sát, dữ liệu đầu, kết quả và giới hạn. Không cần mọi kiểm tra là tự động. Một kiểm tra quan sát có thể phù hợp với hành vi người dùng hoặc thủ tục; cần đủ dấu vết để người khác hiểu cách kết luận. Tự động hóa cũng không tự tạo chất lượng nếu phép kiểm tra dùng kỳ vọng sai.

Có thể một hiện vật hỗ trợ cả AC và DoD, ví dụ dữ liệu T05 cho AC2 và cho D2/D5. Không cần chạy lại cùng một phép chỉ để có hai ô. Nhưng cần biết nó thực sự chứng minh phần nào, không suy toàn bộ chuẩn từ một ca.

Nếu nguồn chỉ có bản tổng hợp không có kết quả từng ca, có thể ghi giới hạn và yêu cầu bổ sung khi quyết định phụ thuộc vào đó. Không tự điền mã hiện vật hoặc tên người kiểm tra như thể đã thực hiện.

## 10. Các tình huống báo trạng thái đúng

Các diễn biến dưới đây là giả lập để luyện cách đọc bằng chứng; chưa có thử nghiệm thật nào được bài thực hiện.

| Tình huống | Điều có thể nói | Trạng thái cần tránh |
|---|---|---|
| T01–T08 đạt trên bản thử, chưa có ca AC5–AC6 và chưa tích hợp | Đã chứng minh các hành vi AC1–AC4 trong phạm vi bộ thử; còn phần cụ thể và chất lượng chưa xác nhận | “ST-01 Done vì tất cả ca đã trình diễn đều đúng” |
| Tất cả AC của ST-01 đạt trong môi trường quy định, nhưng D6 chưa thực hiện | Phạm vi hành vi được chứng minh, còn thiếu kiểm tra ảnh hưởng trước hoàn thành D-v1 | “AC đạt nên không cần phần chung nữa” |
| Build, xem xét mã và một số kiểm tra thành phần đạt, T05 thất bại | Một số điều kiện kỹ thuật đã có, AC2 không đạt; D2 của mẫu cũng không đạt | “DoD đã đạt, chỉ còn một lỗi nghiệp vụ nhỏ” |
| Một mục DoD chưa đủ hiện vật | Chưa có đủ bằng chứng xác nhận mức hoàn thành tương ứng | “Không thấy lỗi nghĩa là đã đạt” |
| AC và D-v1 đều đạt, nhưng quyết định chuyển đổi/dùng thật chưa có | Có bằng chứng hoàn thành theo phạm vi; chờ quyết định vận hành đã được tách rõ | “Tự mở cho mọi người dùng vì story đã Done” |
| Sau dùng phát hiện vấn đề | Cần phân tích phạm vi bằng chứng trước, ảnh hưởng và hành động theo cơ chế tổ chức | “Đã Done thì không còn trách nhiệm xem lại” |

Không cộng số điều kiện đạt để cho qua một điều kiện bắt buộc. “Bảy trong tám mục chất lượng đã xong” không tương đương DoD đạt nếu mục còn lại vẫn thuộc phạm vi bắt buộc.

Nếu chỉ thiếu một thông tin không ảnh hưởng phần sắp tiếp tục, đội có thể làm việc độc lập còn lại theo quyền đã được xác nhận. Nhưng không đổi trạng thái hoàn thành của phần đang thiếu để làm biểu đồ tiến độ đẹp hơn. Báo rõ đã có gì, còn gì, tác động và ai xử lý.

Phần không đạt có thể là lỗi, thiếu bằng chứng hoặc nhu cầu mới. Phải phân loại đúng. T05 sai so với quy tắc đã có là lỗi cần sửa, không tự gọi “yêu cầu mới của người dùng” để bỏ khỏi phạm vi. Một tiện ích thông báo mới chưa từng được yêu cầu có thể là nhu cầu cần phân tích và ưu tiên riêng.

## 11. ST-02: cùng DoD, nhưng AC khác vì kết quả khác

Giả định story tiếp theo:

> ST-02: Người phụ trách quy trình cần đối chiếu được chờ và sai cấp trên tập phiếu được chốt, để không bỏ qua phiếu còn chờ, lỗi đầu vào hoặc dữ liệu thiếu.

ST-02 dùng cùng D-v1 nhưng có AC riêng:

| Mã | AC cụ thể | Dữ liệu hoặc điều kiện |
|---|---|---|
| M1 | Tính sai cấp trên đúng phiếu đủ điều kiện đã giao lần đầu; giữ lỗi sau sửa | Mã phiếu, điều kiện, cấp giao đầu, lịch sử |
| M2 | Tính chờ từ giao lần đầu đến bắt đầu thực tế, không dùng hoàn tất | Mốc giao đầu, bắt đầu và ý nghĩa sự kiện đã được xác nhận |
| M3 | Báo riêng chưa bắt đầu cùng tuổi hàng chờ tại mốc chốt | Trạng thái và mốc chốt, không cho chờ bằng 0 |
| M4 | Báo riêng đã bắt đầu nhưng thiếu mốc, khác với chưa bắt đầu | Bằng chứng trạng thái và mức thiếu dữ liệu |
| M5 | Báo lỗi giao phiếu chưa đủ điều kiện riêng, không trộn vào mẫu số sai cấp | Tình trạng số tiền, chứng từ và lần giao |
| M6 | Công bố tập phiếu, khoảng nhận, mốc chốt, đơn vị và nhóm dùng để tính | Định nghĩa cohort, khóa, phạm vi nguồn và kết quả đối chiếu |

Mốc bắt đầu không tự suy ra từ lần mở màn hình nếu chưa được xác nhận đại diện đúng xử lý thực tế. Một nút hoặc sự kiện cần có hành vi, trách nhiệm và bằng chứng tương ứng. ST-02 không chỉ là “viết phép chia” trên dữ liệu chưa có.

M1–M6 mô tả nội dung cụ thể phải đúng. D1–D8 vẫn yêu cầu xem xét, kiểm tra, tích hợp, quyền, dữ liệu, ảnh hưởng và bàn giao theo tác động. Một story khác có AC khác không được tự dùng một DoD nhẹ hơn chỉ vì tên “báo cáo” nghe ít rủi ro.

Giữ story theo kết quả giúp người dùng kiểm chứng. Các task như thêm cột, ghi sự kiện, truy vấn, hiển thị và kiểm tra có thể nằm dưới ST-02, với phần dữ liệu nền và phụ thuộc rõ. Xong màn hình không tự làm M1–M6 đạt.

## 12. Dữ liệu minh họa để nghiệm thu ST-02

### 12.1. Định nghĩa số đo

**Tỷ lệ sai cấp = số phiếu đủ điều kiện bị giao sai cấp ở lần đầu / số phiếu đủ điều kiện đã được giao lần đầu.**

Đủ điều kiện nghĩa là số tiền nguyên dương và đủ chứng từ. Mỗi mã phiếu tính một lần. Sửa đúng sau đó không xóa lỗi đầu tiên. Giao phiếu không hợp lệ hoặc thiếu chứng từ là lỗi kiểm soát đầu vào, báo riêng và không nằm trong mẫu số trên. Nếu mẫu số bằng 0, tỷ lệ chưa xác định, không ghi 0%.

**Thời gian chờ của phiếu đã bắt đầu = thời điểm bắt đầu xử lý thực tế − thời điểm giao vào hàng duyệt lần đầu.**

Khi sửa cấp, giữ mốc giao đầu để không làm mất phần chờ trước đó. Nếu đo từng chặng, nêu một chỉ số khác. Không dùng thời điểm hoàn tất thay bắt đầu.

Phiếu chưa bắt đầu được báo số lượng và tuổi hàng chờ tại mốc chốt. Phiếu đã bắt đầu nhưng thiếu mốc là dữ liệu thiếu, không phải chưa bắt đầu. Không gán hai trường hợp bằng 0. Thời gian lập hoặc bổ sung chứng từ trước khi đủ điều kiện vào hàng duyệt cần đo riêng khi xét toàn trình.

### 12.2. Bộ MEASURE giả lập

Bảng sau là dữ liệu học tập **độc lập với mọi kết quả thử ST-01 hoặc ST-02**, không phải dữ liệu đã phát hành thật. Cohort gồm sáu mã phiếu duy nhất gửi trong [08:00, 09:00), chốt quan sát 10:00 cùng ngày, dùng phút lịch. Mọi mốc trong bảng cùng ngày; dấu “—” được giải thích bằng trạng thái.

| Phiếu | Số tiền, đồng | Chứng từ | Cấp giao đầu | Giao đầu | Bắt đầu | Trạng thái tại mốc chốt |
|---|---:|---|---|---|---|---|
| E01 | 12.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 | Đã bắt đầu |
| E02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:05 | 09:30 | Sửa giám đốc lúc 09:15 rồi bắt đầu |
| E03 | 25.000.000 | Đủ | Giám đốc | 09:10 | — | Chưa bắt đầu |
| E04 | 18.000.000 | Đủ | Trưởng bộ phận | 09:20 | — | Xác nhận đã bắt đầu nhưng thiếu mốc |
| E05 | 12.000.000 | Thiếu | Giám đốc | 09:25 | — | Chưa bắt đầu; bị giao khi thiếu chứng từ |
| E06 | 0 | Thiếu | — | — | — | Dừng để sửa số tiền; chưa chọn cấp |

Đối chiếu đúng:

- E01–E04 là **bốn phiếu đủ điều kiện đã giao lần đầu**. E02 sai cấp ở lần đầu, nên tỷ lệ **1/4 = 25%**.
- E01 chờ 10 phút, E02 chờ 25 phút từ 09:05. Trung bình **hai phiếu đủ điều kiện có đủ mốc** là **17,5 phút**.
- E03 là một phiếu đủ điều kiện chưa bắt đầu, tuổi hàng chờ **50 phút** tại 10:00.
- E04 là một phiếu đủ điều kiện đã bắt đầu nhưng thiếu mốc; không gán 0 và không xếp chưa bắt đầu.
- E05 là một lỗi kiểm soát đầu vào, báo riêng. E06 chưa hợp lệ và chưa được giao, không thuộc mẫu số sai cấp.

Một báo cáo chỉ ghi 17,5 phút chưa đáp ứng đầy đủ các AC của ST-02. Trung bình không mô tả nhóm còn chờ hoặc thiếu dữ liệu. Nếu cấp đầu bị ghi đè bằng giám đốc sau sửa, báo cáo có thể cho 0% sai cấp và làm sai M1.

Có thể kiểm tra thêm một tập không có phiếu đủ điều kiện đã giao: kết quả tỷ lệ phải là chưa xác định, không phải 0%. Đây là tình huống biên cần bộ dữ liệu riêng, không tự thêm vào sáu dòng trên rồi giữ nguyên các phép tính.

Không dùng mẫu MEASURE để tuyên bố giảm chờ, hiệu quả đầu tư hoặc số giờ lao động tiết kiệm. Nó chỉ cho kết quả kỳ vọng của phép đối chiếu. Thời gian chờ của hồ sơ khác thời gian người làm việc. Nếu đối soát bằng SQL trong dự án thật, cần lược đồ, nguồn và mã thực tế; bài không cung cấp để tuyên bố đã chạy một truy vấn thật.

### 12.3. Bằng chứng đạt AC và DoD của ST-02 khác nhau thế nào?

Nếu một phép đối chiếu cho các kết quả đúng trên MEASURE, đó là bằng chứng về công thức và trạng thái trong bộ mẫu. Để kết luận trên phạm vi cần bàn giao còn phải có nguồn, quyền, tích hợp và các kiểm tra chung theo DoD.

Một câu truy vấn đúng trên dữ liệu mẫu chưa chứng minh nguồn vận hành có mốc bắt đầu thật. Một biểu đồ đúng màu chưa chứng minh dữ liệu xuất không lộ ngoài quyền. Một bộ lọc đã được kiểm tra riêng chưa chứng minh nó không bỏ phiếu đang chờ lâu.

D5 và D6 nhắc đội kiểm tra ý nghĩa dữ liệu cùng tác động, nhưng M1–M6 vẫn cho biết chính xác kết quả nào cần đúng. Nếu DoD chỉ có câu “báo cáo đã được kiểm tra” còn không có nguồn và tiêu chí rõ, dấu kiểm đó không đủ cho quyết định.

## 13. Khi AC còn thiếu hoặc thay đổi trong lúc thực hiện

Trước khi bắt đầu phần sắp làm, các bên cần đủ rõ về nhu cầu, quy tắc, dữ liệu và tiêu chí. Trong khi thực hiện vẫn có thể phát hiện điều chưa được nói rõ. Phản ứng thích ứng là làm rõ và đánh giá tác động, không giả vờ mọi thứ đã biết từ đầu.

Có thể phân biệt:

| Phát hiện | Bản chất cần xem xét | Cách xử lý |
|---|---|---|
| Thiếu chứng từ vẫn tạo cấp dù quy tắc đã rõ | Không đáp ứng yêu cầu hiện có | Giữ lỗi, sửa và kiểm tra lại; không tự gọi là nhu cầu mới |
| Hai bên chưa thống nhất sự kiện bắt đầu | Mơ hồ về định nghĩa hoặc khoảng trống yêu cầu | Quan sát, xác nhận, cập nhật AC, nguồn và phép thử |
| Người dùng muốn thêm biểu đồ hoặc thông báo chưa có trong phạm vi | Nhu cầu hoặc cách hỗ trợ mới | Phân tích giá trị, phụ thuộc, công sức và ưu tiên theo thẩm quyền |
| Tổ chức đổi ngưỡng theo quyết định được phép | Thay quy tắc nghiệp vụ | Ghi phiên bản, thời điểm áp dụng, xử lý hồ sơ đang đi và kiểm tra lại phần liên quan |
| DoD chung cần thêm kiểm tra ảnh hưởng sau một phát hiện | Thay cách bảo đảm chất lượng | Thống nhất phạm vi, thẩm quyền và cách xử lý phần sản phẩm bị ảnh hưởng |

Không nên thêm tùy tiện AC vào cuối để thay phạm vi mà không trao đổi tác động. Cũng không nên từ chối làm rõ một quy tắc bắt buộc đã có chỉ vì một dòng AC ban đầu viết thiếu. Cần đưa tới người có trách nhiệm xác nhận, lưu lý do và xem kế hoạch/phạm vi cần thay đổi gì.

Khi AC thay, kiểm tra các hiện vật liên quan: mô hình quy trình, bảng quyết định, dữ liệu, quyền, ca thử, cấu hình và hướng dẫn. Không chỉ sửa một câu trong story rồi để kiểm tra vẫn dùng kỳ vọng cũ.

Việc người quyết định đồng ý một tính năng mới không tự tạo bằng chứng nó đã chạy. Giữ riêng quyết định về phạm vi với kết quả kiểm chứng. Sau sửa, chỉ cập nhật trạng thái của những điều kiện đã có bằng chứng phù hợp trong phiên bản mới.

## 14. Khi DoD thay đổi hoặc có áp lực kết thúc công việc

DoD cần được xem lại khi sản phẩm, rủi ro, yêu cầu chất lượng hoặc cách thực hiện thay đổi. Cách thay phải có phạm vi và quản lý phiên bản; không giảm chuẩn riêng cho story khó chỉ để báo xong.

Một bản thay đổi DoD nên nêu:

1. Điều kiện cũ và mới, lý do thay.
2. Nguồn chuẩn hoặc thẩm quyền liên quan.
3. Từ khi nào và cho phần nào áp dụng.
4. Các phần đã có trước đây có thể bị ảnh hưởng ra sao.
5. Việc cần bổ sung, dữ liệu cần kiểm tra và người xử lý.
6. Cách báo trạng thái trong giai đoạn chuyển tiếp.

Không tự ghi mọi phần đã hoàn thành trước đây đều trở thành chưa hoàn thành theo một câu chung; cần xem phạm vi và tác động thực. Nhưng cũng không giữ nhãn cũ như lý do bỏ qua một vấn đề mới được chứng minh có ảnh hưởng nghiêm trọng. Cần người chịu trách nhiệm xem bằng chứng và quyết định xử lý theo cơ chế tổ chức.

Khi cuối một đợt còn thiếu một mục bắt buộc, báo phần chưa hoàn thành và việc còn lại. Không chuyển kiểm tra tích hợp sang một story “chất lượng” sau đó để nhận phần hiện tại đã Done, nếu chuẩn hiện hành yêu cầu chính nó.

Một phương án xử lý có thể là giảm tiện ích chưa cần, đổi thứ tự, điều chỉnh thời gian hoặc thêm nguồn lực được cho phép. Không tự giảm quy tắc số tiền, chứng từ hoặc quyền để đổi tốc độ.

Với D-v1, thiếu D2 hoặc D3 không có nghĩa “hoàn thành 95% theo DoD” theo một thước đo khách quan. Có thể báo công việc đang ở đâu, nhưng trạng thái đạt cần đúng điều kiện. Một phần chưa đạt vẫn có hiện vật và hiểu biết có ích; không cần gọi sai trạng thái để công nhận công sức.

## 15. Ai xác nhận gì và cách báo trong buổi xem kết quả

Cách tổ chức thực tế có thể khác, nhưng cần phân biệt trách nhiệm:

| Vai trò | Đóng góp và giới hạn |
|---|---|
| Chủ quy trình hoặc chủ quy tắc | Xác nhận đúng nghiệp vụ và phần thay đổi thuộc thẩm quyền; không tự tạo bằng chứng kỹ thuật chưa có |
| Người dùng đại diện | Thử công việc và phản hồi; ý kiến một người không tự thay chính sách hoặc mọi vai trò |
| BA | Làm rõ AC, mô hình, ví dụ, tác động và truy vết bằng chứng; không tự phê duyệt ngoại lệ vượt quyền |
| Đội thực hiện và kiểm tra | Bảo đảm phần sản phẩm đạt chuẩn chất lượng và có bằng chứng; không tự đổi quy tắc để dễ xây |
| Người quyết định sản phẩm/phạm vi theo phân công | Xem ưu tiên, phạm vi và chấp nhận theo quyền; không bỏ điều kiện bắt buộc chỉ bằng một câu “đồng ý” |
| Vận hành, chủ dữ liệu và các bên liên quan | Xác nhận nguồn, môi trường, hỗ trợ và điều kiện tương ứng |

Không nhất thiết mỗi vai trò là một người riêng. Không mặc định một chức danh cụ thể trong một framework luôn có quyền bỏ mọi điều kiện. Điều cần biết là ai được giao xác nhận nội dung nào trong tổ chức đang làm việc.

Một báo cáo ngắn có thể gồm:

- Phạm vi story và phiên bản được xem.
- AC nào đã có bằng chứng, AC nào không đạt hoặc chưa đủ.
- DoD hiện hành và phần chất lượng còn thiếu.
- Dữ liệu, môi trường và phần dùng thay thế nếu có.
- Việc sửa, kiểm tra lại, người xử lý và quyết định còn cần.
- Trạng thái phát hành riêng nếu chưa được cho phép.

Mẫu báo trung thực cho một bản thử:

> T01–T08 đã đạt trên bộ mẫu của bản thử, chứng minh AC1–AC4 trong phạm vi đó. Chưa có ca AC5–AC6 đầy đủ và chưa hoàn thành kiểm tra tích hợp/ảnh hưởng theo D-v1. ST-01 chưa được xác nhận Done. Cần bổ sung các bằng chứng còn lại trước chấp nhận mức hoàn thành; quyết định dùng thật vẫn theo điều kiện được tổ chức xác nhận.

Không nên chỉ trình màn hình thuận lợi rồi hỏi “mọi người có đồng ý không?” mà không nêu phần thiếu. Một sự đồng ý dựa trên thông tin không đủ không làm dữ liệu hoặc chất lượng trở thành đúng.

## 16. Bài tập thực hành

Phần này chỉ nêu đề. Hãy hoàn thành trước khi xem phần tự đối chiếu ở mục 17. Mọi kết quả và trạng thái là giả lập.

### Bài tập 1 — Phân loại điều kiện

Với từng mục, xác định nó chủ yếu là AC cụ thể, DoD chung, điều kiện chuẩn bị, quyết định phát hành hoặc lợi ích sau dùng. Nếu thiếu ngữ cảnh, nêu điều cần hỏi:

1. Đúng 20.000.000 đồng và đủ chứng từ thì chọn giám đốc.
2. Các thay đổi liên quan đã được kiểm tra tích hợp và không còn ca bắt buộc thất bại.
3. Đã thống nhất dữ liệu mẫu đủ để bắt đầu xây phần sắp làm.
4. Đầu mối vận hành cho phép mở phạm vi thật vào một mốc được xác nhận.
5. Thời gian chờ thực tế giảm trong một kỳ có cách đo phù hợp.
6. Phiếu chưa bắt đầu được báo riêng cùng tuổi hàng chờ, không gán 0.

### Bài tập 2 — Sửa AC mơ hồ

Viết lại “hệ thống duyệt đúng và có báo cáo nhanh” thành:

- Những AC cụ thể cho số tiền, chứng từ và ngưỡng cấp của ST-01.
- Một AC của ST-02 về dữ liệu chờ.
- Những câu hỏi còn cần xác nhận, thay vì tự đặt SLA hoặc thời gian phản hồi.

Phân biệt chọn cấp với ghi quyết định duyệt, không dùng chúng như cùng một hành vi.

### Bài tập 3 — Đọc trạng thái theo D-v1

Xét riêng ba tình huống:

1. T01–T08 đạt trong bản thử; chưa có AC5–AC6 hoặc tích hợp thật.
2. Tất cả AC của ST-01 đạt trong phạm vi, D6 chưa thực hiện.
3. Build và xem xét mã đạt, nhưng T05 tạo cấp trước khi trả lại.

Với mỗi tình huống, viết trạng thái đúng và phần cần bổ sung. Có tình huống nào được khẳng định D-v1 đạt đầy đủ không?

### Bài tập 4 — Tiêu chí và ca thử

AC2 yêu cầu trả lại thiếu chứng từ trước tạo cấp. Một người chỉ chụp màn hình cuối đang trống cấp rồi đánh dấu đạt.

Nêu vì sao bằng chứng chưa đủ, cách phân biệt chưa chứng minh với đã quan sát không đáp ứng, và bộ hiện vật cần giữ. Nếu nhật ký cho thấy đã tạo giám đốc rồi xóa thì kết luận thay đổi ra sao?

### Bài tập 5 — Nghiệm thu ST-02

Dùng MEASURE ở mục 12. Tính sai cấp, trung bình chờ đúng nhóm, số và tuổi phiếu đủ điều kiện chưa bắt đầu, số thiếu mốc và lỗi đầu vào.

Một màn hình hiển thị đúng 17,5 phút có đủ chứng minh mọi AC và D-v1 của ST-02 không? Nêu ít nhất ba phần chưa được suy ra từ con số đó.

### Bài tập 6 — Áp lực cuối đợt

Nhóm muốn gọi story Done rồi làm kiểm tra tích hợp ở đợt sau, trong khi D-v1 yêu cầu D3. Một người dùng nói chấp nhận vì giao diện đúng và dự án cần kịp lịch.

Hãy nêu trạng thái, trách nhiệm, lựa chọn xử lý và cách báo phần đã có. Có được tự đổi DoD riêng cho story này hoặc cho lời đồng ý thay phép kiểm tra không?

### Bài tập 7 — Thay đổi tiêu chí

Phạm vi mới bổ sung nhập tệp, nhưng bằng chứng cũ chỉ kiểm tra giao diện. Lập bản ghi ảnh hưởng tới AC, DoD, kiểm tra và quyết định chấp nhận. Không tự tuyên bố kênh mới đạt từ kênh cũ.

Sau đó xét độc lập việc chủ quy tắc xác nhận một thay đổi chính sách có hiệu lực ở một mốc. Nêu cách giữ phiên bản và dữ liệu lịch sử; không tự bịa ngưỡng thay thế hoặc thời điểm chưa có.

### Bài tập 8 — Bản tóm tắt cho người quyết định

Viết đoạn tối đa 150 từ cho tình huống: các AC đã có bằng chứng đạt trong môi trường quy định, D1–D8 đều đạt theo hiện vật, nhưng quyết định chuyển đổi và mở người dùng thật còn đang chờ theo cơ chế đã tách rõ. Nêu điều có thể kết luận, điều chưa được kết luận và bước tiếp theo.

Không gọi lợi ích kinh doanh đã hiện thực hóa chỉ từ trạng thái hoàn thành story.

## 17. Gợi ý tự đối chiếu

### Bài tập 1

1. AC cụ thể theo quy tắc của ST-01.
2. Điều kiện chất lượng chung kiểu DoD; cần định nghĩa phạm vi liên quan, môi trường và bằng chứng.
3. Điều kiện chuẩn bị đủ rõ để bắt đầu, không phải bằng chứng sản phẩm đã đạt.
4. Quyết định hoặc điều kiện phát hành theo thẩm quyền, cần xem có điều kiện liên quan đã nằm trong DoD không.
5. Kết quả sau dùng hoặc lợi ích vận hành cần đo; chưa tự có từ story Done.
6. AC cụ thể của ST-02. Một DoD chung có thể yêu cầu kiểm tra ý nghĩa dữ liệu, nhưng không thay công thức/trạng thái cụ thể này.

Cần thêm ngữ cảnh nếu một tổ chức đã đặt một điều kiện vận hành cụ thể vào DoD chung. Phân loại theo nguồn và vai trò của điều kiện, không chỉ một từ trong câu.

### Bài tập 2

Số tiền phải nguyên dương trước phân cấp; không hợp lệ thì dừng, không làm tròn và không chọn cấp. Hợp lệ nhưng thiếu chứng từ trả lại trước chọn/tạo cấp. Chỉ đủ điều kiện mới chọn trưởng bộ phận dưới 20 triệu hoặc giám đốc từ 20 triệu.

ST-02 cần tính chờ từ giao đầu tới bắt đầu thực tế, báo riêng chưa bắt đầu và dữ liệu thiếu, không dùng hoàn tất thay mốc. Các câu hỏi cần chốt gồm kênh, vai trò, sự kiện thực tế, phạm vi dữ liệu, yêu cầu hiệu năng và nguồn; không tự đặt ngưỡng “nhanh”. Ghi quyết định duyệt là một hành vi theo quyền khác với chọn cấp, cần yêu cầu và ca riêng nếu trong phạm vi.

### Bài tập 3

1. AC1–AC4 được chứng minh trong bộ mẫu, AC5–AC6 chưa đủ và D3 chưa đạt bằng chứng. ST-01 chưa Done theo D-v1.
2. Hành vi cụ thể đạt trong phạm vi, còn D6, nên chưa đủ DoD. Cần kiểm tra ảnh hưởng theo tác động, không chỉ ký nhận story.
3. Có một số bằng chứng kỹ thuật nhưng AC2 thất bại; D2 của mẫu cũng không đạt. Giữ lỗi, sửa, chạy lại và xem phần liên quan.

Không tình huống nào chứng minh D-v1 đầy đủ đạt. Không đặt nhãn “DoD đạt nhưng AC2 sai” khi chính D2 yêu cầu AC bắt buộc đạt; phải nói checklist kỹ thuật khác đã có, còn toàn chuẩn chưa đạt.

### Bài tập 4

Ảnh cuối không cho biết đã từng tạo cấp rồi xóa hay chưa, nên chưa đủ chứng minh thứ tự. Cần đầu vào, mã phiếu/lần gửi, phiên bản và dấu vết hoặc dữ liệu phù hợp để đọc trình tự.

Nếu chưa có dấu vết, giữ chưa chứng minh. Nếu có sự kiện tạo trước trả lại, đã quan sát không đáp ứng AC2. Cần giữ bằng chứng, sửa và kiểm tra lại. Không biến trạng thái cuối đúng thành việc thứ tự cũng đúng.

### Bài tập 5

E01–E04 là bốn phiếu đủ điều kiện đã giao. E02 sai lần đầu: **1/4 = 25%**. E01 chờ 10 phút, E02 25 từ 09:05; trung bình hai phiếu có đủ mốc **17,5 phút**.

E03 là một phiếu đủ điều kiện chưa bắt đầu, tuổi chờ **50 phút**. E04 là một phiếu đã bắt đầu nhưng thiếu mốc. E05 là một lỗi giao thiếu chứng từ, báo riêng; E06 chưa hợp lệ và chưa giao. Không xóa lỗi sau sửa, không gán 0, không đưa E05 vào mẫu số.

17,5 chưa chứng minh báo đầy đủ nhóm còn chờ/thiếu mốc, công thức sai cấp, quyền đọc dữ liệu, tích hợp nguồn thật, kiểm tra ảnh hưởng hoặc bàn giao. Nó không tự đủ mọi AC hay DoD, cũng không chứng minh lợi ích vận hành của một sản phẩm thật.

### Bài tập 6

D3 thuộc DoD hiện hành nên còn thiếu thì chưa được khẳng định Done. Lời đồng ý của người dùng với giao diện không tạo bằng chứng tích hợp. Cần báo rõ giao diện hoặc hành vi đã thử, phần chưa ghép và rủi ro, cùng người xử lý.

Có thể đổi phạm vi tiện ích chưa cần, thời gian, thứ tự hoặc nguồn lực theo thẩm quyền. Không tự hạ DoD riêng cho story để gọi hoàn thành, không đẩy điều kiện chất lượng sang một mục sau nhưng giữ nhãn cũ. Thay DoD nếu có căn cứ phải có phạm vi, người có quyền, phiên bản và đánh giá tác động nhất quán; không được dùng để cho qua quy tắc bắt buộc.

### Bài tập 7

Nhập tệp mở một đường dữ liệu mới trong phạm vi. Cần AC áp dụng đúng điều kiện, hành vi trả lỗi và dữ liệu; thử ca không hợp lệ, thiếu chứng từ, biên và quyền/nguồn liên quan. D3–D6 của mẫu cần xem điểm nối, dữ liệu và ảnh hưởng, giữ phiên bản cùng bằng chứng. Giao diện đạt không tự chứng minh kênh tệp đạt.

Với thay đổi chính sách, cần quyết định có thẩm quyền, nội dung, thời điểm hiệu lực và cách xử lý hồ sơ đang đi. Cập nhật mô hình quy trình, bảng quyết định, AC, cấu hình, dữ liệu, ca thử và hướng dẫn bị ảnh hưởng. Giữ lịch sử theo phiên bản và điều kiện khi đó; không xóa cấp đầu để làm quá khứ khớp chính sách mới.

### Bài tập 8

Một đoạn phù hợp:

> Story có bằng chứng đạt các AC trong phạm vi, môi trường và phiên bản đã xác định; D1–D8 đã được xác nhận theo hiện vật, nên đủ mức hoàn thành của D-v1. Việc chuyển đổi và mở dùng thật còn chờ quyết định theo cơ chế đã tách rõ. Cần hoàn thành các điều kiện vận hành tương ứng và xin quyết định đúng thẩm quyền trước mở phạm vi. Chưa có bằng chứng lợi ích kinh doanh đã hiện thực hóa; kết quả sử dụng sẽ được đo theo kế hoạch riêng.

## 18. Mẫu hồ sơ để giữ AC, DoD và quyết định nhất quán

| Thành phần | Nội dung cần lưu |
|---|---|
| Story và phạm vi | Mã, người dùng, nhu cầu, kết quả, kênh, dữ liệu và phần ngoài phạm vi |
| AC | Điều kiện cụ thể, ví dụ, nguồn quy tắc và phần còn cần xác nhận |
| DoD áp dụng | Phiên bản, phạm vi, điều kiện theo tác động, nguồn chuẩn và thẩm quyền |
| Truy vết bằng chứng | Mã ca, đầu vào, kỳ vọng, quan sát, môi trường, phiên bản và giới hạn |
| Trạng thái | Đạt, không đạt hoặc chưa đủ bằng chứng ở từng điều kiện; không chỉ một dấu xong |
| Gap và việc sửa | Yêu cầu liên quan, tác động, người xử lý và ca kiểm tra lại |
| Chấp nhận và phát hành | Ai xác nhận phần nào, quyết định còn chờ và điều kiện trước dùng |
| Thay đổi | Nội dung, lý do, phiên bản, tác động và lịch sử quyết định |
| Đánh giá sau dùng | Chỉ số, nguồn, tập đối tượng, mốc chốt và giới hạn suy luận |

Một bộ hồ sơ ngắn vẫn đủ tốt nếu người khác tra được vì sao một điều kiện đạt và phần nào còn thiếu. Không cần lặp mọi quy tắc ở mỗi checklist; cần liên kết rõ và một cách hiểu hiện tại nhất quán.

AC làm rõ kết quả cụ thể của story. DoD giữ chuẩn hoàn thành chung để kết quả đó không chỉ đúng trong một màn trình diễn rời rạc. Khi cả hai gắn với bằng chứng và thẩm quyền rõ, BA có thể giúp đội thích ứng cách thực hiện mà vẫn giữ đúng nghiệp vụ, chất lượng và trách nhiệm trước khi đưa vào sử dụng.
