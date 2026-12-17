# Tiếp nhận đề nghị thay đổi và làm rõ nhu cầu đứng sau

## 1. Mục tiêu của bước tiếp nhận

Một người gửi yêu cầu: “Cho phiếu từ 20 triệu đi thẳng giám đốc, đừng trả bổ sung nữa vì đang chờ quá lâu.” Đây vừa là một tín hiệu có vấn đề cần tìm hiểu, vừa là một phương án cụ thể có thể trái quy tắc. Nếu ghi ngay thành task “bỏ kiểm tra chứng từ”, nhóm đã chấp nhận lời giải trước khi biết người dùng đang bị vướng ở đâu.

Tiếp nhận tốt giúp người gửi được lắng nghe, giữ được nội dung gốc và tạo đủ thông tin để chọn bước tiếp theo. Đầu ra có thể là một đề nghị đủ rõ để phân tích tác động, một vấn đề cần dữ liệu, một lỗi cần xử lý theo luồng phù hợp hoặc một đề nghị trùng được liên kết. Chưa cần kết luận chắc giải pháp, công sức hoặc lịch triển khai.

Sau bài này, bạn có thể:

- ghi nhận đề nghị mà không biến việc tiếp nhận thành cam kết thực hiện;
- tách lời đề nghị, vấn đề, nhu cầu, giả thuyết và giải pháp;
- hỏi về tình huống cụ thể, tác nhân, kết quả, mức ảnh hưởng và tính cấp bách;
- phân biệt sơ bộ lỗi, làm rõ, cải tiến, thay đổi chính sách và sự cố;
- giữ ràng buộc đã có căn cứ trong lúc khám phá lựa chọn;
- lập một phiếu đề nghị có thông tin, trạng thái và người nhận rõ;
- chuyển tiếp công việc đúng nơi, với bằng chứng và câu hỏi còn mở.

**Quy ước:** lời thoại, mã, đơn vị, số liệu, trạng thái và phương án bổ sung trong bài đều là **giả lập hoặc đề xuất học tập**. Bài không ghi nhận đã phỏng vấn, xác minh hệ thống hoặc xử lý thay đổi thật. Các dữ kiện bắt buộc về phiếu nằm ở mục 4. Các ca hoàn tiền, CRM, nhà cung cấp và API là độc lập; không ghép số liệu hoặc hồ sơ với nhau.

## 2. Điều gì nằm bên trong một lời đề nghị?

### 2.1. Năm lớp cần tách

| Lớp | Ý nghĩa | Ví dụ giả lập |
|---|---|---|
| Lời đề nghị gốc | điều người gửi thực sự nói/viết | “Bỏ trả bổ sung, cho phiếu lớn đi ngay.” |
| Vấn đề | điều đang xảy ra, với ai và hệ quả gì | người nộp chưa biết cần bổ sung gì; chưa có bằng chứng đó là nguyên nhân chính gây chờ |
| Nhu cầu/kết quả | người chịu tác động cần làm được gì và vì sao | hiểu việc cần làm tiếp và đưa phiếu đủ điều kiện tới đúng người xử lý |
| Giả thuyết | cách giải thích hoặc dự đoán chưa được chứng minh đủ | thông báo không rõ làm tăng số lần gửi lại |
| Giải pháp đề xuất | cách người gửi hoặc nhóm nghĩ sẽ đáp ứng nhu cầu | đổi thông báo, hiển thị trạng thái, nhắc bổ sung, bố trí người xác minh hoặc đổi quy trình |

Không phải mọi lời đề nghị đều che giấu một nhu cầu hoàn toàn khác. Người gửi có thể hiểu vấn đề và đề xuất đúng. BA vẫn cần căn cứ, phạm vi và điều kiện để người xây/kiểm tra hiểu đúng. Không đổi lời người gửi thành ý của BA rồi gọi đó là nhu cầu đã xác nhận.

### 2.2. Giữ lời gốc và phần diễn giải cạnh nhau

Đề xuất giữ hai trường:

```text
Nội dung người gửi: giữ nguyên hoặc tóm tắt trung thực, có nguồn/thời điểm.
Diễn giải đang làm rõ: vấn đề, kết quả, phạm vi và phần cần xác nhận.
```

Nếu tổng hợp nhiều tin nhắn, giữ liên kết tới các nguồn và phân biệt ai nói gì. Khi có cách hiểu mâu thuẫn, ghi mâu thuẫn; không hợp nhất thành một câu tưởng như mọi người đã đồng ý.

Một lời diễn đạt nhu cầu tạm thời có thể là:

> “Người nộp phiếu cần biết phiếu đang thiếu điều gì và ai đang xử lý bước tiếp theo để hoàn tất tiếp nhận và theo dõi công việc, trong khi phiếu chỉ được chọn cấp sau khi đủ điều kiện.”

Đây là **giả thuyết về nhu cầu** cho ví dụ, cần đối chiếu với người làm việc và bằng chứng. Chưa có căn cứ nói mọi người nộp đều cần cùng một màn hình hoặc rằng một tính năng sẽ giảm chờ.

GOV.UK khuyến nghị tìm hiểu người dùng, công việc hiện tại, khó khăn và kết quả họ cần; nhu cầu nên dựa trên bằng chứng và được diễn đạt theo vấn đề thay vì khóa vào một phương án. Bài tham khảo cách làm rõ nhu cầu, không áp quy trình dịch vụ chính phủ Anh cho mọi tổ chức. Xem [GOV.UK — Learning about users and their needs](https://www.gov.uk/service-manual/user-research/start-by-learning-user-needs).

### 2.3. Tiếp nhận, làm rõ và quyết định là các việc khác nhau

- **Tiếp nhận:** đã có hồ sơ và người theo dõi.
- **Làm rõ:** hiểu đủ vấn đề/phạm vi để biết câu hỏi hoặc bước tiếp theo.
- **Phân tích tác động/lựa chọn:** xem kết quả, rủi ro, phụ thuộc, công sức và phương án.
- **Quyết định:** chọn, không chọn, hoãn, thử thêm hoặc chuyển luồng trong quyền tương ứng.
- **Thực hiện và kiểm chứng:** tạo thay đổi, kiểm tra và đánh giá kết quả trong phạm vi.

Có thể làm các việc trên nhanh hoặc lặp lại, không buộc thành chuỗi cổng giấy tờ lớn. Nhưng một mã CR vừa được tạo không phải bằng chứng thay đổi đã được chọn. Người có quyền đề nghị không tự có quyền đổi chính sách hoặc mở phạm vi triển khai.

## 3. Thông tin tối thiểu khi nhận đề nghị

### 3.1. Nhận qua nhiều kênh, giữ một đầu mối có thể truy

Đề nghị có thể xuất hiện trong cuộc họp, phản hồi người dùng, hỗ trợ, kiểm thử, phân tích dữ liệu hoặc tin nhắn. Không bắt người phát hiện vấn đề điền toàn bộ biểu mẫu trước khi được lắng nghe. Người nhận có thể tạo bản ghi tối thiểu rồi cùng bổ sung.

Thông tin cần có sớm **đề xuất**:

| Nhóm | Nội dung |
|---|---|
| Nhận diện | mã đề nghị, thời điểm, kênh và người gửi/đầu mối liên hệ |
| Nội dung gốc | họ đề nghị gì; liên kết hoặc tóm tắt trung thực |
| Bối cảnh | quy trình/hệ thống, người chịu tác động, phiên bản/phạm vi nếu biết |
| Tình huống cụ thể | điều xảy ra, điều họ mong đợi, hệ quả và ví dụ có thể kiểm tra |
| Tính cấp bách | hạn, nguồn của hạn, tác động nếu chậm; tách lời đánh giá khỏi căn cứ |
| Tình trạng hiện tại | đang có tác động không, có cách xử lý tạm được cho phép không |
| Nguồn/bằng chứng | mã hồ sơ, mốc, phản hồi, log hoặc tài liệu liên quan, với quyền truy cập phù hợp |
| Theo dõi | người nhận trách nhiệm, trạng thái, câu hỏi và bước tiếp theo |

“Chưa biết” là một giá trị có ích khi đi cùng câu hỏi và người theo dõi. Không tự điền số lượng ảnh hưởng, doanh thu mất, hạn hoàn thành hoặc người phê duyệt thiếu dữ kiện chỉ để biểu mẫu đủ ô.

### 3.2. Xác nhận đã nhận bằng thông tin cụ thể

Mẫu phản hồi **giả lập**, không phải tin nhắn đã gửi:

> “Đã ghi đề nghị CR-01 về thời gian chờ và cách tiếp nhận phiếu. Phần đang làm rõ là phiếu chờ ở bước nào, nhóm hồ sơ chịu tác động và kết quả cần đạt. Đề xuất bỏ trả bổ sung đã được giữ trong nội dung gốc; quy tắc hiện tại vẫn yêu cầu đủ chứng từ trước chọn cấp. Đầu mối tiếp theo là người được giao kiểm tra các hồ sơ mẫu và nguồn mốc, rồi cập nhật bước xử lý.”

Khi dùng thật, điền người nhận và mốc phản hồi có căn cứ nếu đã thống nhất. Không hứa ngày triển khai khi chưa phân tích. Cũng không chỉ đáp “đã nhận” rồi để người gửi không biết vấn đề đang ở đâu.

### 3.3. Trạng thái tiếp nhận cần phản ánh đúng công việc

Các trạng thái **đề xuất** có thể là:

```text
Đã nhận → Đang làm rõ → Đủ rõ để phân tích tiếp
                    → Chờ thông tin cụ thể
                    → Chuyển luồng phù hợp
                    → Liên kết với đề nghị đã có
                    → Rút/đóng theo lý do được ghi
```

Trạng thái “đủ rõ” chỉ nói về khả năng chuyển bước, không phải đã chọn thay đổi. Một đề nghị được liên kết như trùng vẫn cần giữ thông tin mới/người chịu tác động và cách phản hồi. “Chờ thông tin” cần rõ chờ gì, từ ai và khi nào xem lại theo cơ chế đã chọn, tránh thành nơi bỏ quên công việc.

## 4. Tình huống xuyên suốt: đề nghị bỏ trả bổ sung để giảm chờ

### 4.1. Dữ kiện quy tắc đã có

Dùng đúng dữ kiện giả lập được giao:

1. Trước tiên kiểm tra số tiền là số nguyên dương theo đơn vị đồng.
2. Tiền hợp lệ nhưng thiếu chứng từ thì trả lại bổ sung trước khi chọn cấp.
3. Với phiếu hợp lệ và đủ chứng từ: trưởng bộ phận duyệt dưới `20000000` đồng; giám đốc duyệt từ `20000000` đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Đúng 20 triệu thuộc giám đốc. Không làm tròn tiền lẻ để đi tiếp. Chọn cấp không đồng nghĩa chọn cá nhân, phê duyệt xong hoặc thanh toán.

Trong bài, `FULL` nghĩa đã xác minh đủ theo danh mục áp dụng, không chỉ có tệp. `MISSING` nghĩa thiếu. Với trạng thái chưa rõ/rỗng/lỗi nguồn, bài **đề xuất** giữ để xác minh và chưa chọn cấp; cách cụ thể cần người sở hữu xác nhận khi áp dụng vì dữ kiện gốc chưa quy định đầy đủ nhánh đó.

### 4.2. Lời đề nghị và các điều chưa biết

Lời đề nghị **giả lập**:

> “Cho mọi phiếu từ 20 triệu đi thẳng giám đốc. Hệ thống cứ trả bổ sung nên chúng tôi chờ lâu. Cần sửa ngay.”

Những phần cần tách:

| Nội dung | Tình trạng tri thức |
|---|---|
| Người gửi nói đang chờ lâu | một báo cáo cần được làm rõ bằng tình huống/mốc; chưa là số đo toàn tập |
| Việc trả bổ sung là nguyên nhân | giả thuyết cần kiểm tra, có thể chỉ là một phần |
| Mọi phiếu từ 20 triệu bị ảnh hưởng | chưa có phạm vi/tập dữ liệu chứng minh |
| Bỏ trả bổ sung giải quyết được | giải pháp đề xuất, trái điều kiện hiện tại nếu phiếu thiếu chứng từ |
| “Ngay” là hạn bắt buộc | chưa biết nguồn hạn và hệ quả cụ thể |
| Cần giám đốc nhận sớm hơn | có thể là nhu cầu quan sát/phối hợp hoặc muốn thay quyền duyệt; cần phân biệt |

Không bác toàn bộ vấn đề vì giải pháp đề xuất trái quy tắc. Cũng không chấp nhận giải pháp để thể hiện đã lắng nghe. Giữ đề nghị, làm rõ nhu cầu và xem lựa chọn trong điều kiện áp dụng. Nếu thật sự muốn đổi chính sách, cần nguồn/quyền và phân tích tương ứng; trong bài không có dữ kiện cho phép đổi quy tắc.

### 4.3. Dùng ca cụ thể để giữ nghĩa

| Ca | Kết quả theo dữ kiện bài hoặc đề xuất đã gắn nhãn | Câu hỏi giúp làm rõ |
|---|---|---|
| 20000000/MISSING | bổ sung, chưa chọn cấp/tạo việc duyệt | người nộp cần biết thiếu gì, ai xác minh, hay đang đề nghị bỏ điều kiện? |
| 20000000/FULL | giám đốc | có chờ ở hàng đợi đúng cấp, chưa có người nhận hay log chưa rõ? |
| 19999999/FULL | trưởng bộ phận | khó khăn có thật chỉ ở nhóm từ 20 triệu không? |
| -100/MISSING | sai tiền trước, chưa có cấp | thông báo/vòng sửa tiền có bị lẫn với bổ sung chứng từ không? |
| 12500000.50/FULL | tiền không nguyên đồng, chưa cấp, không làm tròn | đầu vào/đơn vị/kiểu dữ liệu có gây lần nộp lại không? |
| 12000000/UNKNOWN | theo đề xuất cần xác minh, chưa cấp | trạng thái chưa kiểm tra có bị hiển thị thành thiếu hoặc đủ không? |

Các ca là chuẩn để trao đổi, chưa là kết quả kiểm thử. Cần quan sát hành động phía sau nếu đánh giá toàn luồng: màn hình báo bổ sung chưa chứng minh không có tác vụ duyệt. Một bảng quyết định đúng riêng lẻ cũng chưa chứng minh nguồn dữ kiện và các kênh đều đúng.
## 5. Hỏi để hiểu công việc và kết quả

### 5.1. Bắt đầu từ một lần xảy ra cụ thể

Một bộ câu hỏi **đề xuất**:

| Mục đích | Câu hỏi có thể dùng | Điều cần ghi |
|---|---|---|
| Tình huống | “Anh/chị có thể mô tả lần gần nhất gặp việc này, từ lúc gửi tới lúc biết phải làm gì tiếp không?” | các bước, mốc, kênh, trạng thái và điều người dùng thấy |
| Kỳ vọng | “Lúc đó anh/chị mong hoàn thành việc gì hoặc nhận thông tin gì?” | kết quả mong muốn, chưa khóa vào nút/màn hình |
| Chỗ vướng | “Ở bước nào công việc không tiếp tục được? Anh/chị biết điều đó bằng cách nào?” | ranh giới chờ, dữ kiện, người hoặc hệ thống |
| Hệ quả | “Việc đó làm ai phải chờ/làm lại, ảnh hưởng công việc nào?” | người chịu tác động và bằng chứng hệ quả |
| Phạm vi | “Điều này xảy ra với loại phiếu/kênh/đơn vị nào? Có trường hợp tương tự vẫn làm được không?” | nhóm chịu ảnh hưởng, ngoại lệ và ca phản ví dụ |
| Cách đang xử lý | “Hiện anh/chị và các bên làm gì để hoàn tất? Có bước nào ngoài hệ thống?” | công sức, rủi ro, trách nhiệm và cách tạm được cho phép |
| Nguồn hạn | “Mốc cần xong gắn với sự kiện/quy định nào? Nếu chậm thì điều gì xảy ra?” | căn cứ thời gian, không chỉ nhãn khẩn |
| Kết quả tốt hơn | “Nếu giải quyết được, anh/chị sẽ làm được gì khác và nhận ra bằng dấu hiệu nào?” | tiêu chí quan sát/đo, điều kiện phải giữ |

Không cần đọc tuần tự mọi câu hoặc hỏi lại điều đã có bằng chứng. Theo tình huống, chọn câu phân biệt được các cách hiểu. Hỏi trung lập, dùng từ người làm việc hiểu và nhắc lại để kiểm tra nghĩa.

### 5.2. Tránh câu hỏi dẫn dắt

| Câu dễ khóa lời giải | Cách hỏi mở hơn |
|---|---|
| “Anh/chị cần thêm email nhắc đúng không?” | “Khi cần hành động tiếp, anh/chị hiện biết bằng cách nào? Điều gì bị bỏ lỡ?” |
| “Chứng từ làm chậm nên bỏ đi chứ?” | “Khoảng chờ nào liên quan tới chứng từ, điều kiện nào đã đạt/chưa đạt?” |
| “Có dashboard sẽ xử lý được hết?” | “Quyết định nào hiện thiếu thông tin? Ai sẽ dùng thông tin để làm gì?” |
| “Mọi người đều bị lỗi này phải không?” | “Những nhóm/trường hợp nào đã thấy và nhóm nào chưa có dữ liệu?” |
| “Tại sao anh/chị không dùng đúng?” | “Anh/chị đã thử các bước nào, hệ thống phản hồi gì và có gì khó hiểu?” |

Có thể dùng câu hỏi “vì sao” để hiểu mục đích, nhưng không ép lặp một số lần cố định hoặc xem câu trả lời đầu là nguyên nhân gốc. Người gửi biết trải nghiệm của họ; nguyên nhân qua nhiều hệ thống có thể cần quan sát, dữ liệu hoặc chuyên môn khác.

### 5.3. Lời thoại giả lập có giữ câu hỏi mở

> **Người gửi:** Phiếu lớn bị chậm, nên bỏ trả bổ sung cho đi giám đốc ngay.
>
> **BA:** Anh/chị có thể chỉ một hồ sơ gần nhất và việc đang cần hoàn tất không?
>
> **Người gửi:** Tôi không biết còn thiếu giấy gì, phải hỏi người tiếp nhận. Tôi cũng không biết phiếu đã tới người duyệt chưa.
>
> **BA:** Tôi ghi hai điểm cần xác minh: thông tin cần bổ sung và khả năng theo dõi bước/người đang xử lý. Với phiếu thiếu chứng từ, quy tắc vẫn là bổ sung trước chọn cấp. Với phiếu đủ, mình sẽ kiểm tra mốc vào hàng đợi và người nhận. Có hồ sơ đủ chứng từ nhưng vẫn chờ tương tự không?
>
> **Người gửi:** Có thể có, tôi chưa tách được các nhóm.
>
> **BA:** Vậy chưa kết luận mọi khoảng chờ do trả bổ sung. Cần đối chiếu các hồ sơ mẫu với trạng thái xác minh và mốc thực; sau đó mô tả kết quả cần đạt và các lựa chọn phù hợp.

Đây không là kết quả phỏng vấn thật. Nó minh họa cách chuyển từ một giải pháp sang các vấn đề có thể kiểm tra, mà vẫn giữ lời đề nghị và điều chưa biết.

### 5.4. Không chỉ hỏi người đề nghị

Tùy câu hỏi, có thể cần:

- người nộp để hiểu nhiệm vụ, thông báo, thao tác và công việc ngoài hệ thống;
- người tiếp nhận/xác minh để hiểu danh mục, trạng thái và điểm bàn giao;
- người xử lý ở các cấp để hiểu hàng đợi, bắt đầu xử lý và trách nhiệm;
- chủ sở hữu nghiệp vụ để xác nhận quy tắc/thuật ngữ và quyền quyết định;
- kỹ thuật/QA để kiểm tra thực thi, phiên bản, kênh, lỗi và bằng chứng;
- dữ liệu/vận hành/bên nguồn để đối soát mốc, số lượng và tình trạng hiện tại.

Không biến danh sách thành yêu cầu mọi người dự mọi buổi. Chọn người theo thông tin/quyền cần cho câu hỏi. Người đề nghị, người dùng chịu tác động, người giữ quy tắc và người quyết định thay đổi có thể khác nhau. Giám đốc là cấp duyệt phiếu từ 20 triệu trong bài không tự có nghĩa là người quyết định mọi thay đổi sản phẩm.

## 6. Chọn bằng chứng và giữ mức chắc chắn

### 6.1. Dữ liệu nào trả lời câu hỏi nào?

| Điều cần biết | Nguồn/cách kiểm tra đề xuất | Giới hạn |
|---|---|---|
| Người dùng vướng gì | tình huống cụ thể, quan sát thao tác, lịch sử hỗ trợ | lời kể là trải nghiệm, chưa luôn giải thích nguyên nhân kỹ thuật |
| Quy tắc phải giữ | nguồn nghiệp vụ, hợp đồng, quyết định có hiệu lực | mức thích một phương án không tự đổi quy tắc |
| Có bao nhiêu trường hợp | danh sách/tập dữ liệu theo tiêu chí và thời kỳ rõ | mẫu thuận tiện không đại diện toàn bộ; cần số bị loại/chưa rõ |
| Chờ ở đâu | mốc có nghĩa và trạng thái, đối soát hồ sơ | thiếu mốc không tự là chờ 0 hoặc chắc còn mở |
| Sai cấp/tiếp nhận | dữ kiện áp dụng, cấp lần đầu, tác vụ và phiên bản | cấp hiện tại đúng không xóa sai đầu; log thiếu không tự là đúng |
| Cách làm khác có hữu ích không | prototype, thử nhiệm vụ, thử kỹ thuật hoặc pilot đúng mục tiêu | mỗi phương pháp chỉ hỗ trợ loại kết luận tương ứng |

Không cần đủ mọi dữ liệu trước khi ghi nhận đề nghị. Cần biết điều gì đủ cho bước tiếp theo, phần nào còn phải học và tác động nào cần xử lý ngay. Nếu người gửi không có log, hướng dẫn nguồn/đầu mối hỗ trợ thu thập phù hợp; không đóng đề nghị chỉ vì họ không biết trích xuất dữ liệu.

### 6.2. Ghi rõ quan sát, diễn giải và giả thuyết

Mẫu **đề xuất**:

```text
Quan sát/báo cáo: ai nói hoặc nguồn ghi gì, trong trường hợp nào?
Đã xác minh: đối chiếu được điều gì, bằng chứng/phạm vi nào?
Giả thuyết: điều có thể giải thích, còn cần kiểm tra gì?
Chưa rõ/mâu thuẫn: dữ kiện nào thiếu hoặc các nguồn khác nhau?
Bước tiếp theo: ai theo dõi, cần bằng chứng nào, cho quyết định gì?
```

Ví dụ “người nộp nói không rõ giấy cần bổ sung” khác “thông báo hiện không có danh mục” và khác “thêm email sẽ giảm chờ”. Mệnh đề thứ hai cần xem thiết kế/hồ sơ cụ thể; mệnh đề thứ ba là giả thuyết về giải pháp cần kiểm tra. Không viết cả ba thành sự thật chỉ từ một lời kể.

### 6.3. Làm rõ thời gian chờ bằng hai ca

Định nghĩa **đề xuất** cho hàng đợi cấp duyệt:

```text
Chờ đã kết thúc = bắt đầu xử lý tại cấp duyệt − vào hàng đợi cấp duyệt
Tuổi mở tại báo cáo = mốc báo cáo − vào hàng đợi cấp duyệt
```

Mốc vào hàng đợi cấp duyệt nằm sau tiền/chứng từ đạt. Bắt đầu xử lý khác phê duyệt xong. Chờ tiếp nhận/xác minh/bổ sung là các đoạn khác cần mốc riêng nếu muốn đo; đừng gọi mọi thời gian từ nộp tới cuối là chờ cấp duyệt.

Ví dụ độc lập **giả lập**, cùng ngày/múi giờ:

- W1 vào hàng đợi 08:00, bắt đầu xử lý 08:30: chờ đã kết thúc 30 phút.
- W2 vào 08:10, được xác nhận vẫn chờ tại 11:00: tuổi mở 170 phút, chưa có chờ đã kết thúc.
- Nếu chỉ thiếu mốc bắt đầu và trạng thái cũng chưa rõ, cần xác minh, chưa tự coi còn mở.

Không điền W2 bằng 0 trong trung bình chờ đã kết thúc hoặc trộn 170 với 30 như cùng một đại lượng. Những ca này giúp hỏi “đang nói về đoạn chờ nào?”, chưa chứng minh nguyên nhân hay mức cải thiện cần cam kết.

### 6.4. Làm rõ sai cấp và mẫu số

Định nghĩa **đề xuất**:

```text
Sai cấp lần đầu = phiếu hợp lệ/đủ chứng từ chọn sai cấp ngay lần đầu
                 / phiếu hợp lệ/đủ chứng từ đã định tuyến lần đầu
```

Cần nhân 100% nếu biểu diễn tỷ lệ phần trăm. Phiếu sai tiền/thiếu chứng từ vẫn được chọn cấp là vi phạm tiếp nhận riêng, không nằm trong mẫu số đủ điều kiện nhưng phải ghi nếu có. Sửa sau không xóa lần đầu; đổi dữ kiện hợp lệ phải có lịch sử để phân biệt với lỗi.

Ví dụ tập **hoàn toàn giả lập** có 60 phiếu duy nhất tại lần tiếp nhận đang xét: 8 sai tiền được chặn, 16 tiền hợp lệ thiếu chứng từ trả bổ sung, 36 hợp lệ đủ chứng từ. Trong 36 có 35 log cấp lần đầu: 33 đúng, 2 sai; 1 thiếu log chưa biết cấp thực.

```text
Sai cấp quan sát được = 2/35 × 100% ≈ 5.71%
Bao phủ log cấp lần đầu = 35/36 × 100% ≈ 97.22%
Tỷ lệ sai cấp toàn 36 = chưa xác định từ dữ liệu này
```

Không dùng 2/36 như phiếu thiếu log chắc đúng, không chia lỗi này cho 60. Mẫu số 0 là chưa có dữ liệu phù hợp, không tự là 0%. Các tỷ lệ trên là phép tính từ tập giả lập, không phải ngưỡng chấp nhận.

Ở bước tiếp nhận, số liệu này tạo câu hỏi về hai ca sai, log thiếu, phần ảnh hưởng và cơ chế hiện tại. Không kết luận giải pháp “bỏ chứng từ” sẽ sửa sai cấp hoặc cho phép sai vì tỷ lệ nhỏ. Nếu đã phát hiện vi phạm đang gây tác động, cần chuyển người có trách nhiệm xử lý theo cơ chế phù hợp, không chờ hoàn tất mọi phân tích đề nghị.

## 7. Phân loại sơ bộ để chuyển đúng nơi

### 7.1. Các hướng xử lý có thể cùng tồn tại

| Loại sơ bộ | Dấu hiệu | Bước tiếp theo đề xuất |
|---|---|---|
| Làm rõ/hướng dẫn | hành vi đúng chuẩn nhưng người dùng chưa hiểu hoặc tài liệu mơ hồ | xác minh cách truyền đạt, nhu cầu sử dụng; có thể phát sinh cải tiến thật |
| Lỗi so với chuẩn | cùng dữ kiện mà hành vi trái quy tắc đã rõ | ghi expected/actual, phiên bản và phần ảnh hưởng; chuyển xử lý lỗi phù hợp |
| Cải tiến | cần khả năng/kết quả mới trong quy tắc hiện có | làm rõ nhu cầu, phạm vi, bằng chứng và chuyển phân tích lựa chọn |
| Thay đổi chính sách | muốn đổi ngưỡng, điều kiện, thẩm quyền | xác nhận nguồn/quyền, giữ quy tắc hiện tại trong lúc đề nghị chưa được quyết định |
| Sự cố/tác động đang diễn ra | công việc/tiền/dữ liệu đang bị ảnh hưởng và cần phản ứng | chuyển đầu mối vận hành theo cơ chế đã có, đồng thời giữ liên kết tới đề nghị/lỗi |
| Trùng hoặc liên quan | có đề nghị/vấn đề đã ghi | liên kết, giữ người gửi/bằng chứng mới và phạm vi khác biệt |
| Ngoài phạm vi đang quản lý | thuộc hệ thống/nhóm khác | bàn giao có đầu mối và ghi trạng thái, tránh để người dùng tự tìm lại từ đầu |

Phân loại có thể đổi khi có bằng chứng. Một lời đề nghị vừa chứa lỗi thiếu log, vừa muốn màn hình mới; có thể tách các hạng mục nhưng giữ quan hệ. Không ép tất cả vào một nhãn để tránh trách nhiệm hoặc làm đẹp báo cáo.

### 7.2. Đừng dùng nhãn “thay đổi” để che lỗi hoặc nhu cầu

Nếu phiếu đủ chứng từ đúng 20 triệu đang tới trưởng bộ phận, chuẩn đã rõ là giám đốc. Không cần người dùng viết yêu cầu mới để “được quyền” có hành vi đúng. Cần ghi lỗi và xử lý phần ảnh hưởng, trong quyền/cơ chế phù hợp.

Nếu chưa biết FULL có nghĩa gì, đó là khoảng trống cần làm rõ; chưa có căn cứ chỉ dựa vào giao diện để gọi lỗi ngưỡng. Nếu người dùng cần biết tiến độ nhưng hiện chưa có khả năng đó, có thể là cải tiến. Tách các phần để công việc tiếp theo có expected và người nhận rõ.

“Khẩn” cần đi với tác động, thời hạn và căn cứ. Có thể vừa phản ứng đối với tác động đang xảy ra theo cơ chế vận hành, vừa bổ sung thông tin thay đổi; không dùng biểu mẫu để trì hoãn việc cần thiết. Nhưng cũng không lấy chữ khẩn làm quyền bỏ tiền/chứng từ/thẩm quyền hoặc tự triển khai ngoài phạm vi được giao.

### 7.3. Trùng không có nghĩa mọi thông tin đều giống

Hai người đề nghị “thêm thông báo” có thể nói về hai nhu cầu: người nộp biết cần bổ sung, người duyệt biết có việc mới. Ngược lại, hai lời giải khác nhau có thể cùng xuất phát từ một vấn đề. So vấn đề, tác nhân, tình huống, kết quả, nguồn và phạm vi trước khi gộp.

Nếu gộp, giữ mã/liên kết để biết nguồn thông tin và người cần nhận cập nhật. Nếu tách, ghi quan hệ để không giải quyết cùng một vấn đề bằng hai thay đổi mâu thuẫn. Không xóa một báo cáo chỉ vì tên giống đề nghị khác.

## 8. Viết lại đề nghị đủ rõ để đi tiếp

### 8.1. Cấu trúc phiếu đề nghị

Mẫu **đề xuất**, có thể rút gọn trong công cụ hiện có:

```text
changeId / tiêu đề trung thực với vấn đề:
Người gửi, nguồn, thời điểm và người theo dõi:
Lời đề nghị gốc / giải pháp người gửi nêu:
Người chịu tác động, bối cảnh và phạm vi:
Tình huống hiện tại, ví dụ và bằng chứng:
Kết quả mong muốn và lý do:
Điều đã xác minh / giả thuyết / phần chưa rõ:
Quy tắc, ràng buộc và nguồn phải giữ:
Tính cấp bách: hạn, căn cứ và tác động nếu chậm:
Cách xử lý hiện tại/tạm thời nếu có và quyền áp dụng:
Phân loại sơ bộ, liên kết đề nghị/lỗi liên quan:
Các hướng có thể phân tích, chưa là cam kết:
Người cần tham gia, thông tin còn thiếu và bước tiếp theo:
Trạng thái và điều kiện xem lại:
```

Không cần chọn giải pháp thắng ở bước này. Có thể nêu các hướng để cho thấy nhu cầu không bị khóa vào lời đề nghị đầu: cải thiện thông tin, trách nhiệm, bàn giao, dữ kiện hoặc một phần tự động hóa. Mỗi hướng vẫn cần phân tích tác động/khả thi và bằng chứng tương ứng.

### 8.2. Phiếu CR-01 giả lập sau bước làm rõ ban đầu

| Mục | Nội dung minh họa, chưa là kết luận từ phỏng vấn thật |
|---|---|
| Tiêu đề | Làm rõ khó khăn khi bổ sung và theo dõi phiếu trước/sau đủ điều kiện |
| Lời gốc | cho phiếu từ 20 triệu đi thẳng giám đốc, bỏ trả bổ sung vì chờ lâu |
| Nhóm/bối cảnh | người nộp và người tiếp nhận/xử lý; đơn vị, loại, kênh và số lượng còn cần xác minh |
| Vấn đề đang được báo cáo | chưa rõ giấy cần bổ sung và bước/người đang xử lý; mức phổ biến/nguyên nhân chưa xác định |
| Kết quả cần xác minh | người nộp biết việc tiếp theo, phiếu đủ điều kiện đến đúng người/cấp, có dữ liệu phân biệt các đoạn chờ |
| Điều phải giữ | tiền nguyên dương trước; thiếu chứng từ bổ sung trước cấp; dưới/từ 20 triệu khi đủ; đo chờ/sai cấp |
| Phân loại | nhu cầu cải thiện thông tin/quy trình đang làm rõ; nếu có actual trái chuẩn thì tách lỗi; phần bỏ điều kiện là đề xuất chính sách chưa được cho phép |
| Bằng chứng cần | hồ sơ mẫu đủ/thiếu, trạng thái xác minh, thông báo, mốc, cấp lần đầu/tác vụ và luồng hỗ trợ |
| Tính cấp bách | người gửi nói “ngay”; chưa có nguồn hạn/hệ quả cụ thể, cần bổ sung |
| Bước tiếp | đối chiếu cùng người nộp/tiếp nhận/dữ liệu, xác nhận phạm vi và nhu cầu, chuyển phân tích lựa chọn khi đủ rõ |
| Trạng thái | đang làm rõ; chưa cam kết thay quy tắc, ngày hoặc giải pháp |

Tiêu đề không xóa lời gốc. Mô tả nhu cầu chưa tự trở thành sự thật; nó giữ nhãn cần xác minh. Nếu bằng chứng sau cho thấy chủ yếu là không có người nhận ở hàng đợi, cần cập nhật diễn giải và phạm vi, không cố giữ câu chuyện thông báo vì đã viết trước.

### 8.3. Đủ rõ để chuyển phân tích là như thế nào?

Một bộ điều kiện **đề xuất**:

- biết người/nhóm và công việc chịu tác động, ít nhất trong phạm vi cần xét tiếp;
- có tình huống và khoảng trống giữa hiện tại với kết quả mong muốn;
- giữ lời đề nghị/giải pháp gốc riêng, nhận diện giả thuyết và câu hỏi;
- có nguồn/quy tắc/ràng buộc liên quan hoặc biết rõ phần cần xác nhận;
- tính cấp bách và tác động được diễn đạt theo căn cứ hiện có;
- biết bước tiếp, người nhận và thông tin cần bổ sung;
- không còn hiểu nhầm rằng tiếp nhận là phê duyệt hoặc đã cam kết thực hiện.

Không cần mọi câu hỏi triển khai đều hết mới chuyển. Có thể chuyển một việc học có mục tiêu khi bất định chính đã được nêu. Nếu vẫn không biết ai gặp vấn đề, hoàn thành việc gì hay bằng chứng ở đâu, tên tính năng đẹp chưa đủ làm đầu vào cho ước lượng/triển khai chắc chắn.

NASA lưu ý thay đổi có thể phát sinh suốt vòng đời, cần đánh giá tác động và giữ truy vết tới yêu cầu/nguồn liên quan. Ở bài này, bước tiếp nhận chuẩn bị đầu vào cho công việc đó; không tự áp cơ chế hội đồng hay phê duyệt riêng của NASA. Xem [NASA — Requirements Management](https://www.nasa.gov/reference/6-2-requirements-management/).

### 8.4. Bàn giao mà vẫn giữ người dùng theo được tiến độ

Khi chuyển đề nghị, ghi người/nhóm nhận, nội dung đủ dùng, link bằng chứng và câu hỏi; có cách biết bên nhận đã nhận trách nhiệm. Thông tin cho người gửi cần nói đang ở bước nào và họ cần làm gì tiếp nếu có. Không chỉ đổi trạng thái “đã chuyển” khi chưa có đầu mối.

Khi không chọn/hoãn/đóng một đề nghị theo quyền, giữ lý do, căn cứ, vấn đề nào còn tồn tại và có đường xử lý nào khác. Không ghi “không làm” thay cho giải thích nhu cầu đã được xử lý ra sao. Nếu chưa có quyền kết luận, ghi trạng thái đang chờ quyết định với người có trách nhiệm, không tạo kết quả giả.
## 9. Làm rõ nhu cầu trong các ca độc lập

Các lời đề nghị ở mục này là bổ sung **giả lập** để luyện tiếp nhận. Dữ kiện tiền/CRM/hồ sơ/sự kiện giữ đúng SPECIAL_NOTE; chưa có cuộc trao đổi hoặc kiểm thử thật. Mỗi ca cần phiếu và bằng chứng riêng, không gộp thành một vấn đề chung.

### 9.1. Hoàn tiền: “Cho gửi lại để khách không phải chờ”

Dữ kiện: đơn hàng `900000` đồng có hai lần hoàn `300000` và `200000`, yêu cầu thứ hai gửi trùng. Kết quả mong đợi là tổng hoàn `500000`, còn `400000`; gửi trùng không tạo lần hoàn thứ ba.

Khi nhận đề nghị “cho gửi lại”, cần hỏi người gửi muốn nhận lại kết quả của cùng ý định sau mất phản hồi hay muốn tạo một lần hoàn mới. Nhu cầu có thể là biết kết quả đáng tin và hoàn tất đúng khoản hợp lệ. Chưa được biến mỗi lần nhận thành giao dịch mới.

Câu hỏi tiếp nhận đề xuất:

- cùng yêu cầu được nhận diện bằng gì, phạm vi mã/nội dung là gì;
- đã có kết quả ghi tiền hay chỉ mất phản hồi;
- actual là phản hồi lặp hay đã ghi tiền hai lần, có nguồn đối soát nào;
- ai gặp việc này, kênh/phiên bản nào, có tác động đang diễn ra không;
- cùng mã khác nội dung được xử lý/kiểm tra bởi ai theo hợp đồng.

Cùng số tiền chưa đủ chứng minh trùng. Số lần nhận khác số ý định và số lần ghi tiền. Nếu actual ghi thêm ngoài ý định đã được xác minh, cần xử lý lỗi/tác động theo trách nhiệm; không chỉ thêm nút gửi lại. Đây là phân tích học tập, không thực hiện giao dịch hoàn tiền thật.

### 9.2. Fit-Gap: “Đổi CRM vì thiếu chức năng”

Bài Fit-Gap so sánh **hai phương án CRM**, đặt tên giả lập CRM-A/CRM-B. Lời “thiếu chức năng” cần tình huống công việc, kết quả, người dùng và bằng chứng cùng chuẩn ở hai phương án.

Hỏi chức năng được nêu giúp ai làm việc gì, hiện họ làm thế nào, phần nào thật sự chưa đáp ứng, là cấu hình/quyền/thiết kế hay khoảng trống đã được kiểm chứng. Có thể có nhu cầu rõ dù chưa chọn cách đáp ứng; cũng có thể sản phẩm có khả năng nhưng chưa có cấu hình/đào tạo phù hợp. Chưa có bằng chứng thì giữ câu hỏi, không kết luận sớm.

Đề nghị đổi toàn bộ CRM có thể lớn hơn phạm vi vấn đề đang báo. Ghi phương án gốc, nhu cầu và ràng buộc, rồi chuyển phân tích Fit-Gap với cùng nhu cầu/tiêu chí. Chưa có dữ liệu đáp ứng/chi phí thì chưa chọn bên thắng hoặc hứa thay toàn bộ. Hai phương án này độc lập với ba hồ sơ nhà cung cấp bên dưới.

### 9.3. Nhà cung cấp: “Cứ chấm điểm cả ba cho nhanh”

Có **ba hồ sơ độc lập với Fit-Gap**. Phải loại bên chưa chứng minh đủ điều kiện trước khi chấm. Giả lập NCC-1/NCC-3 đã chứng minh đủ, NCC-2 chưa chứng minh một điều kiện.

Đề nghị “chấm cả ba” có thể xuất phát từ muốn ra quyết định sớm hoặc chưa thấy trạng thái bằng chứng rõ. Cần hỏi hạn/căn cứ, điều kiện nào, bằng chứng thiếu ở đâu, cơ chế bổ sung/xét lại và người xác nhận. Không chấp nhận giải pháp cho điểm 0 ở điều kiện bắt buộc rồi để giá/điểm khác bù.

Ở trạng thái giả lập này, chỉ NCC-1/NCC-3 vào chấm; chưa có điểm/trọng số nên chưa xếp hai bên đó. Trạng thái chưa chứng minh một lần không có nghĩa mãi mãi không thể đáp ứng. Nếu cần bổ sung, ghi lần xét và đường xử lý được cho phép, không sửa im lặng kết luận cũ.

### 9.4. API giao hàng: “Bỏ các sự kiện trùng và báo mất ngay”

Dữ kiện: sự kiện có thể sai thứ tự, trùng hoặc thất lạc; đối soát theo mã vận đơn và mã sự kiện. Giả lập nguồn xác nhận thứ tự nghiệp vụ `E1 → E2 → E3` cho `WB001`, đích nhận `E1, E3, E3, E2`.

Có bốn lần nhận, ba khóa duy nhất `(mã vận đơn, mã sự kiện)`; E3 trùng, E2 muộn. Khi nhận đề nghị “bỏ trùng”, hỏi muốn ngăn tác động lặp hay xóa lịch sử nhận; hai điều khác nhau. Có thể giữ lịch sử bốn lần để đối soát trong khi cùng sự kiện chỉ tạo một tác động theo thiết kế được xác nhận.

Khi người gửi nói “mất E2” tại thời điểm chỉ có E1/E3/E3, cần hỏi tập kỳ vọng, căn cứ thứ tự, thời hạn chờ/đối soát và nguồn kiểm tra. Chưa thấy ngay chưa đủ gọi mất; sau toàn chuỗi E2 đã đến. Mã rỗng trong một bản nhận là lỗi dữ liệu khác với sự kiện không đến.

Không suy thứ tự nghiệp vụ từ tên mã hoặc mạng nhận, không tự cập nhật lùi vì E2 cũ đến sau E3. Cùng khóa khác nội dung cần xử lý xung đột theo hợp đồng. Nhu cầu đứng sau có thể là biết trạng thái đáng tin và xử lý chênh lệch có trách nhiệm; chưa có căn cứ chọn một giải pháp xóa/báo mất ngay cho mọi nguồn.

## 10. Bài tập thực hành

Làm các đề dưới đây trước khi đọc mục 11. Các lời thoại và dữ liệu bổ sung là giả lập. Không có yêu cầu sửa hệ thống, gửi thông báo hay xử lý giao dịch thật.

### Bài 1 — Tách lời đề nghị và nhu cầu

Người gửi nói:

> “Cho mọi phiếu từ 20 triệu đi giám đốc ngay, bỏ bổ sung. Chúng tôi chờ quá lâu, phải sửa trong tuần này.”

Dùng quy tắc tại mục 4.1, hãy:

1. Giữ nội dung gốc và tách vấn đề đang được báo, giải pháp, giả thuyết, phạm vi và hạn chưa có căn cứ.
2. Viết một mô tả nhu cầu tạm thời có nhãn cần xác minh, không khóa vào bỏ chứng từ.
3. Soạn ít nhất năm câu hỏi trung lập, gồm tình huống gần nhất, kết quả, phạm vi, đoạn chờ và nguồn hạn.
4. Nêu một ca phản ví dụ làm rõ vì sao từ 20 triệu chưa đủ để chọn giám đốc.
5. Nêu các vai trò cần tham gia theo thông tin/quyền, không mặc định giám đốc duyệt phiếu là người quyết định thay đổi.

### Bài 2 — Phân loại sơ bộ và chuyển luồng

Giải từng phát hiện **độc lập** giả lập:

| Phát hiện | Dữ kiện hiện có |
|---|---|
| A | phiếu đủ chứng từ đúng 20000000 đang chọn trưởng bộ phận, có dữ kiện/phiên bản và nguồn chuẩn như bài |
| B | người nộp nói không hiểu thiếu giấy gì, chưa đối chiếu thông báo/hồ sơ |
| C | một người muốn đổi ngưỡng vì thấy bất tiện, chưa có nguồn/quyền đổi |
| D | phiếu mới đề nghị cùng tên với phiếu trước, nhưng nhóm người dùng/kết quả chưa được so |
| E | thông báo báo bổ sung nhưng chưa xem tác vụ phía sau, cơ chế bất đồng bộ |

Với mỗi phát hiện, ghi điều đã biết/chưa biết, phân loại sơ bộ, người nhận và bước tiếp. Nêu kết luận nào chưa được đưa ra. Đừng ép mọi thứ thành lỗi hoặc cải tiến duy nhất.

### Bài 3 — Viết phiếu tiếp nhận và phản hồi

Dùng CR-01 ở mục 4, chưa có tên người giữ vai trò hay số lượng ảnh hưởng thật. Lập phiếu có nội dung gốc, nhu cầu/vấn đề, phạm vi, bằng chứng, quy tắc phải giữ, tính cấp bách, phân loại, câu hỏi và người theo dõi theo vai trò.

Viết một phản hồi ngắn xác nhận đã nhận và bước tiếp, không hứa lịch/giải pháp. Nêu điều kiện để phiếu đủ rõ chuyển phân tích tác động. Nếu sau đó biết có lỗi log, đề xuất tách/liên kết thế nào để không làm mất vấn đề về thông tin bổ sung.

### Bài 4 — Không dùng số đo thiếu để kết luận nhu cầu/giải pháp

Một tập giả lập có 60 phiếu: 8 sai tiền chặn, 16 tiền hợp lệ thiếu chứng từ trả bổ sung, 36 hợp lệ đủ chứng từ. Trong 36 có 35 log cấp lần đầu, 33 đúng và 2 sai; 1 thiếu log chưa xác định cấp thực.

Ví dụ chờ riêng cùng ngày/múi giờ: W1 vào hàng đợi 08:00, bắt đầu 08:30; W2 vào 08:10, xác nhận còn chờ lúc 11:00. Một hồ sơ khác thiếu cả mốc bắt đầu lẫn trạng thái.

Hãy:

1. Tính sai cấp quan sát được và bao phủ log, nêu mẫu số; tỷ lệ toàn 36 đã biết chưa?
2. Tính đại lượng chờ phù hợp và nêu phần chưa rõ; phản bác cách điền 0 cho ca thiếu mốc.
3. Nêu câu hỏi/bằng chứng còn cần để biết người gửi đang nói về đoạn chờ nào và có tác động gì.
4. Giải thích vì sao các số này chưa chứng minh bỏ bổ sung hoặc thêm dashboard sẽ giải quyết vấn đề.
5. Nêu hướng xử lý khi đã xác minh có actual trái chuẩn đang gây tác động, trong khi đề nghị cải tiến vẫn đang làm rõ.

### Bài 5 — Làm rõ lời đề nghị ở bốn ca độc lập

| Ca | Dữ kiện | Lời đề nghị giả lập |
|---|---|---|
| Hoàn tiền | đơn 900000, hoàn 300000 và 200000, yêu cầu thứ hai gửi trùng | “Tạo lần hoàn mới cho mỗi lần nhận để khỏi mất yêu cầu.” |
| Fit-Gap | hai CRM, chưa có kết quả đáp ứng/chi phí | “Đổi hẳn CRM vì thiếu chức năng.” |
| Nhà cung cấp | ba hồ sơ riêng, giả lập hai đủ bằng chứng và một chưa chứng minh | “Cứ chấm cả ba, giá tốt bù lại.” |
| API giao hàng | WB001 nhận E1, E3, E3, E2; nguồn giả lập xác nhận E1 → E2 → E3 | “Xóa trùng, không thấy E2 ngay thì báo mất.” |

Với mỗi ca, ghi lời gốc, nhu cầu giả thuyết, hai câu hỏi phân biệt cách hiểu, điều kiện phải giữ, bằng chứng và bước tiếp. Nêu một kết luận vượt dữ kiện không được đưa ra. Không ghép hai CRM với ba hồ sơ nhà cung cấp.

## 11. Tự đối chiếu

### Bài 1

Lời gốc chứa giải pháp bỏ bổ sung/chọn giám đốc ngay, báo cáo chờ lâu, khái quát “mọi phiếu từ 20 triệu” và hạn “trong tuần này”. Chưa có dữ liệu về nhóm phiếu, đoạn chờ, nguyên nhân hoặc nguồn hạn. Giữ tất cả phần đó nhưng đánh dấu đúng mức chắc chắn.

Nhu cầu tạm thời có thể là người nộp cần biết việc tiếp theo và trạng thái/người chịu trách nhiệm để hoàn tất tiếp nhận, đồng thời phiếu đủ điều kiện tới đúng cấp. Cần xác minh cùng người làm việc/bằng chứng, chưa có căn cứ rằng mọi người cần cùng tính năng.

Các câu hỏi phù hợp có thể hỏi lần gần nhất/mã hồ sơ, thao tác và mốc, kết quả mong muốn, ai bị ảnh hưởng, nhóm nào tương tự vẫn làm được, cách xử lý hiện tại và nguồn/hệ quả của hạn. Hỏi điều cần biết, không dẫn người gửi tới email/dashboard hoặc ép kết luận chứng từ là nguyên nhân.

Ca `20000000/MISSING` phải bổ sung, cấp rỗng, chưa tạo việc duyệt. Nó phản bác câu bỏ điều kiện “từ 20 triệu là giám đốc ngay”. Đủ chứng từ/tiền hợp lệ đúng 20 triệu mới thuộc giám đốc; số nguyên dương vẫn phải được kiểm tra trước.

Cần người nộp/tiếp nhận/duyệt, chủ sở hữu quy tắc, dữ liệu/vận hành và kỹ thuật/QA theo câu hỏi. Người quyết định thay đổi phải có quyền tương ứng, không suy từ cấp duyệt giao dịch.

### Bài 2

| Phát hiện | Tự đối chiếu |
|---|---|
| A | có actual trái chuẩn rõ tại biên, phân loại lỗi để xử lý cùng bằng chứng/phiên bản/phần ảnh hưởng. Không cần đổi expected thành trưởng bộ phận hoặc yêu cầu người dùng xin khả năng đúng mới. Chưa tự suy nguyên nhân nằm ở bảng quyết định hay nguồn. |
| B | báo cáo khó hiểu cần đối chiếu tình huống/thông báo/quy trình; có thể làm rõ/hướng dẫn hoặc cải tiến. Chưa kết luận do người dùng, giao diện hay chính sách. |
| C | đề nghị đổi chính sách, cần nguồn/quyền và lý do; quy tắc bài vẫn giữ. Không tự áp vì người nói thấy bất tiện. |
| D | có khả năng trùng/liên quan nhưng cần so vấn đề/tác nhân/kết quả/phạm vi. Nếu gộp giữ nguồn/thông tin mới, nếu tách giữ liên kết. Tên giống chưa chứng minh trùng. |
| E | đã quan sát thông báo, chưa có bằng chứng tác vụ. Cần khóa hồ sơ/lần nhận, nơi/điều kiện/thời hạn đối soát theo hợp đồng để kết luận; chưa PASS toàn luồng hoặc khẳng định đã có lỗi tác vụ. |

Vai trò nhận theo nguồn thông tin/quyền: BA theo dõi làm rõ/liên kết, nghiệp vụ xác nhận chuẩn, kỹ thuật/QA kiểm tra actual/phạm vi, vận hành xử lý tác động hiện tại theo cơ chế. Không tự đặt hạn hoặc quyền không có dữ kiện.

### Bài 3

Phiếu nên gần cấu trúc mục 8: nội dung gốc còn nguyên nghĩa, mô tả nhu cầu/vấn đề có nhãn đang xác minh, phạm vi còn thiếu được ghi rõ, nguồn quy tắc được giữ, hạn chưa có căn cứ không trở thành cam kết. Có người theo dõi theo vai trò và thông tin cần cho bước tiếp.

Phản hồi phù hợp nói đã nhận, phần đang làm rõ, đầu mối/bước kế tiếp và giới hạn hiện tại. Không hứa bỏ chứng từ, đổi ngưỡng hoặc triển khai trong tuần nếu chưa có căn cứ. Khi dùng thật, điền trách nhiệm/mốc phản hồi đã được thỏa thuận; không tạo tên giả như dữ kiện.

Đủ rõ để chuyển khi biết ai cần hoàn thành công việc gì, khoảng trống/tình huống, kết quả mong muốn, ràng buộc và các bất định chính; biết người nhận bước tiếp. Chưa cần mọi chi tiết triển khai hết, nhưng phải phân biệt việc học còn cần với yêu cầu đã được xác nhận.

Nếu phát hiện lỗi log, có thể tách item xử lý lỗi/dữ liệu liên kết CR-01, giữ mối liên hệ tới câu hỏi đo chờ/sai cấp. Vấn đề thông tin bổ sung vẫn được làm rõ; không gom/xóa nó vì đã có một lỗi kỹ thuật. Actual sai đang có tác động được xử lý qua đầu mối phù hợp trong quyền, song song với phần cải tiến chưa quyết định.

### Bài 4

Sai cấp quan sát được là `2/35×100%≈5.71%`; bao phủ log `35/36×100%≈97.22%`. Tỷ lệ toàn 36 chưa xác định vì một phiếu thiếu log. Không chia cho 60 hoặc coi phiếu thiếu là đúng. Các nhóm 8/16 là kết quả tiếp nhận riêng; nếu vẫn bị chọn cấp phải báo vi phạm riêng.

W1 có chờ đã kết thúc 30 phút. W2 có tuổi mở 170 phút tại 11:00, chờ đã kết thúc chưa có. Hồ sơ thiếu cả mốc/trạng thái là chưa rõ. Không gán 0, không trộn tuổi mở với chờ đã kết thúc; báo số ca/trạng thái/định nghĩa/mốc báo cáo.

Cần làm rõ người gửi nói về chờ tiếp nhận, xác minh, bổ sung, hàng đợi duyệt hay toàn hành trình; có mốc/nguồn nào, việc ngoài hệ thống, người nhận, cơ cấu/lượng hồ sơ và hệ quả. Đối soát hai ca sai/một log thiếu, xác định phần ảnh hưởng và nguyên nhân theo bằng chứng.

Số liệu chưa chứng minh nguyên nhân là bổ sung hoặc giải pháp dashboard; cần cơ chế tác động và phép kiểm chứng phù hợp. Bỏ chứng từ còn trái quy tắc bài. Nếu actual sai đã được xác minh đang gây tác động, chuyển xử lý lỗi/sự cố có trách nhiệm và giữ bằng chứng, không chờ hoàn tất phân tích cải tiến; cũng không tự tắt hoặc sửa mọi phần ngoài quyền.

### Bài 5

| Ca | Tự đối chiếu |
|---|---|
| Hoàn tiền | nhu cầu giả thuyết là biết kết quả và không mất ý định hợp lệ. Hỏi cùng ý định nhận diện thế nào, mất phản hồi hay chưa ghi; xem nguồn tiền/kết quả/giao dịch. Tổng hai lần hợp lệ 500000, còn 400000, replay không ghi lần ba. Không tạo giao dịch mới cho mọi lần nhận hoặc dùng cùng số tiền làm khóa. Chưa có đối soát thì chưa kết luận chỉ từ giao diện. |
| Fit-Gap | nhu cầu phải gắn người dùng, tình huống/kết quả. Hỏi việc nào chưa hoàn thành, bằng chứng với cùng tiêu chí trên hai CRM và có cấu hình/quyền/cách dùng liên quan không. Chưa có dữ liệu đáp ứng/chi phí thì chưa chọn bên thắng hay hứa thay toàn bộ; giữ lời đề nghị và chuyển Fit-Gap phù hợp. |
| Nhà cung cấp | nhu cầu giả thuyết là ra quyết định sớm/đủ bằng chứng. Hỏi nguồn hạn, điều kiện/bằng chứng thiếu và cơ chế bổ sung/xét lại. Bên chưa chứng minh bị loại trước chấm; điểm/giá không bù. Chỉ hai bên đủ vào chấm của lần xét giả lập, chưa có điểm/trọng số nên chưa xếp. |
| API giao hàng | nhu cầu giả thuyết là trạng thái đáng tin/đối soát có trách nhiệm. Hỏi khóa/ngữ nghĩa, muốn ngăn tác động hay xóa lịch sử, tập kỳ vọng/thời hạn và nguồn kiểm tra. Có 4 lần nhận, 3 khóa duy nhất; E3 trùng, E2 muộn. Chưa thấy E2 ngay chưa đủ gọi mất; sau chuỗi E2 đã đến. Không suy thứ tự từ mạng, cập nhật lùi hoặc coi mã rỗng là sự kiện thất lạc. |

## 12. Những lỗi làm đề nghị bị hiểu sai ngay từ đầu

| Lỗi | Cách điều chỉnh |
|---|---|
| Ghi tên giải pháp thành nhu cầu đã xác nhận | giữ lời gốc riêng, làm rõ người/công việc/kết quả và bằng chứng |
| Bác vấn đề vì phương án đề xuất trái quy tắc | ghi nhận khó khăn, giữ điều kiện và khám phá lựa chọn phù hợp |
| Tiếp nhận được hiểu là đã chọn/đã hứa ngày | nói rõ trạng thái, trách nhiệm và bước tiếp |
| Biểu mẫu thiếu được dùng để không lắng nghe | tạo bản ghi tối thiểu, cùng bổ sung thông tin quan trọng |
| Câu hỏi dẫn người gửi tới giải pháp ưa thích | hỏi tình huống, mục đích, chỗ vướng, ngoại lệ và cách hiện tại |
| Một lời kể được coi là số liệu/nguồn nguyên nhân toàn tập | phân biệt báo cáo, xác minh, giả thuyết và điều chưa rõ |
| Mọi đề nghị đều gọi là thay đổi tùy chọn | nhận diện actual trái chuẩn/sự cố và chuyển xử lý phù hợp |
| Chữ “khẩn” thay cho căn cứ hoặc quyền | hỏi tác động/nguồn hạn, xử lý trong cơ chế/quyền đã có |
| Tên giống được gộp/xóa ngay | so vấn đề, tác nhân, kết quả và phạm vi; giữ nguồn/liên kết |
| Có tệp được coi đủ, thiếu log được coi đúng | giữ nghĩa dữ kiện, đối soát và báo phần chưa rõ |
| Chỉ ghi “chờ thông tin/đã chuyển” | ghi chờ gì, từ ai, người nhận và điều kiện xem lại |
| Chọn giải pháp trước khi hiểu đoạn chờ | xác định mốc/tập, cơ chế vấn đề và kết quả cần kiểm chứng |

Tiếp nhận đề nghị thay đổi tạo một điểm xuất phát có thể kiểm tra: lời người gửi được giữ trung thực, nhu cầu được làm rõ với bằng chứng, ràng buộc được nhìn thấy và bước tiếp có người nhận. Chất lượng của bước này giúp quyết định sau dựa trên vấn đề thực thay vì chỉ chuyển một lời đề nghị thành task.
