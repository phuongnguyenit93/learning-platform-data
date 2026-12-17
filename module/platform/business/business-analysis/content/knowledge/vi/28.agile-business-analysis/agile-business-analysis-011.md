# Quản lý yêu cầu phi chức năng, quy tắc và dữ liệu xuyên nhiều story

Một story nhận phiếu có thể đúng trên màn hình nhưng sai qua API vì đơn vị tiền khác nhau. Story tra cứu có thể giữ cấp hiện tại nhưng xóa lần giao đầu, làm story báo cáo không còn đo đúng sai cấp. Mỗi phần riêng trông có vẻ hoàn thành, trong khi kết quả chung đã đổi nghĩa.

Quản lý yêu cầu xuyên nhiều story là giữ những nghĩa vụ dùng chung có nguồn, phiên bản, phạm vi áp dụng và bằng chứng. BA cần làm rõ phần nào là yêu cầu chất lượng, phần nào là quy tắc nghiệp vụ và phần nào là hợp đồng dữ liệu; sau đó nối chúng với những story có liên quan. Không chỉ thêm một câu “tuân thủ yêu cầu chung” vào mọi thẻ rồi coi việc đã được giải quyết.

Bài dùng tình huống duyệt phiếu giả lập làm ví dụ chính. Mã yêu cầu, story, trường dữ liệu, kiến trúc và diễn biến thực hành là thiết kế học tập. Chưa có SLA, ngưỡng hiệu năng, danh sách chứng từ, thời hạn lưu dữ liệu hoặc quyền hạn mới được cung cấp; không tự bổ sung chúng như chính sách của một tổ chức thật.

## 1. Phân biệt các loại nghĩa vụ trước khi tổ chức tài liệu

Một nội dung ảnh hưởng nhiều story không mặc nhiên là yêu cầu phi chức năng. Quy tắc chọn cấp có thể được dùng ở nhiều kênh nhưng vẫn mô tả cách xử lý nghiệp vụ.

Trong thuật ngữ của IREB, yêu cầu phi chức năng bao gồm yêu cầu chất lượng hoặc ràng buộc; hiệu năng được xếp trong nhóm yêu cầu chất lượng. Cách gọi cần được nhóm thống nhất để tránh dùng “phi chức năng” như một ngăn chứa mọi thứ không biết đặt ở đâu. [IREB — CPRE Glossary](https://cpre.ireb.org/en/downloads-and-resources/glossary?exam-relevant=true&first-letter=N&tag=cpre-glossary)

| Loại | Câu hỏi | Ví dụ trong phạm vi bài |
|---|---|---|
| Hành vi/chức năng | Hệ thống cần tạo kết quả gì? | Nhận phiếu, trả lại hoặc tạo công việc |
| Quy tắc nghiệp vụ | Với dữ kiện nào thì xử lý ra sao? | Tiền nguyên dương trước; đủ điều kiện rồi mới chọn cấp |
| Yêu cầu chất lượng | Kết quả phải có thuộc tính nào và trong điều kiện nào? | Cần làm rõ khả năng đáp ứng tải, độ tin cậy hoặc khả năng sử dụng nếu liên quan |
| Ràng buộc | Giới hạn nào thu hẹp cách đáp ứng? | Nền tảng hoặc tiêu chuẩn bắt buộc nếu đã được xác nhận |
| Hợp đồng dữ liệu | Giá trị có nghĩa gì, từ đâu, được nhận/giữ thế nào? | Số tiền theo đồng, cấp giao đầu, mốc bắt đầu |
| Cách kiểm chứng | Bằng chứng nào đủ để kết luận? | Ca biên, dấu vết thứ tự, đối soát công việc |

Một nhu cầu như “truy lại được quyết định” có thể kéo theo cả chức năng tra cứu, dữ liệu lịch sử và thuộc tính chất lượng. Có thể liên kết các phần, không cần ép toàn bộ vào một nhãn duy nhất.

Phân loại để làm rõ trách nhiệm và bằng chứng, không phải để làm khó người viết story. Điều quan trọng là không bỏ sót hoặc đánh giá sai phần việc vì một nhãn.

## 2. Chốt bộ quy tắc và dữ kiện đã được cung cấp

| Mã dùng trong bài | Quy tắc đã xác nhận |
|---|---|
| BR-01 | Trước tiên kiểm tra số tiền phải là số nguyên dương |
| BR-02 | Nếu tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung trước khi chọn cấp duyệt |
| BR-03 | Phiếu hợp lệ, đủ chứng từ, dưới 20.000.000 đồng do trưởng bộ phận duyệt |
| BR-04 | Phiếu hợp lệ, đủ chứng từ, từ 20.000.000 đồng do giám đốc duyệt |

Cần đo thời gian chờ và tỷ lệ sai cấp. Các mã BR là cách tổ chức học tập, không phải mã chính sách thực tế.

Các quy tắc có quan hệ thứ tự:

```text
Kiểm tra tiền
    -> nếu không nguyên dương: dừng, chưa chọn cấp
    -> nếu hợp lệ: kiểm tra chứng từ
        -> thiếu: trả bổ sung trước chọn cấp
        -> đủ: chọn trưởng bộ phận dưới 20 triệu,
                giám đốc từ 20 triệu.
```

Không đánh giá từng dòng như bốn tính năng độc lập. BR-03/BR-04 chỉ áp dụng sau khi điều kiện tiền và chứng từ đã đạt. Một story gọi đúng ngưỡng nhưng bỏ điều kiện vẫn chưa đáp ứng.

“Chưa xác minh được chứng từ” khác “đã xác nhận thiếu”. Chưa có hợp đồng xử lý trạng thái chưa biết thì ghi câu hỏi cần làm rõ. Không tự chọn cấp theo số tiền hoặc đổi trạng thái thành thiếu để có một kết quả.

### Tách điều bắt buộc khỏi phần cần xác nhận

Đã biết phải giữ đúng quy tắc và đo hai chỉ số. Chưa biết:

- Nguồn xác nhận đủ/thiếu chứng từ và danh sách chứng từ thực tế.
- Các kênh, định dạng và kiến trúc đang sử dụng.
- Quyền tra cứu, sửa tác động và phân công vận hành.
- Tải, thời gian đáp ứng, mức sẵn có hoặc thời hạn lưu dữ liệu.
- Cách xử lý một phiếu đang mở khi quy tắc đổi hợp lệ.

Không dùng bảng yêu cầu chung để tự tạo đáp án cho những chỗ này. Nêu phần chưa rõ, hệ quả và bước cần xác nhận trước khi áp dụng tương ứng.

## 3. Giữ một nguồn tham chiếu, nhiều liên kết áp dụng

Sao chép toàn bộ quy tắc vào từng story có thể tạo nhiều bản khác nhau: story màn hình viết “dưới”, story API viết “dưới hoặc bằng”, story báo cáo dùng ngưỡng khác. Chỉ đặt trong một tài liệu chung mà không ai biết story nào phải kiểm tra cũng có thể làm mất nghĩa vụ.

Cần cả hai:

1. Một nguồn tham chiếu được quản lý cho nghĩa vụ dùng chung.
2. Liên kết cụ thể từ mỗi story đến phần áp dụng, phiên bản và bằng chứng.

Nguồn chung có thể nằm trong một công cụ hoặc cấu trúc tài liệu phù hợp. Bài không yêu cầu sản phẩm hay thư mục riêng.

### Bản ghi nghĩa vụ dùng chung

```text
Mã, tên và loại:
Phát biểu, đơn vị và phạm vi:
Nguồn/vai trò xác nhận:
Trạng thái: đã xác nhận, đề xuất hoặc chưa rõ.
Phiên bản, hiệu lực và lý do thay đổi:
Story/quy trình/thành phần chịu tác động:
Dữ liệu và nghĩa vụ khác phụ thuộc:
Ca hoặc cách quan sát:
Bằng chứng theo phiên bản:
Điểm còn mở và bước cần giải quyết:
```

Không bịa người xác nhận hoặc ngày hiệu lực. Có thể ghi vai trò cần được tổ chức chỉ định và quyết định đang bị chặn.

Trong story, thay vì sao chép nhiều trang, có thể ghi:

> Áp dụng BR-01–BR-04 theo phiên bản được chọn cho phạm vi này; kiểm tra qua kênh K1 đến công việc thực tế. Dữ liệu theo hợp đồng DD-01–DD-04. Bằng chứng gồm ca tiền, chứng từ, ngưỡng và đối soát tác động. Còn câu hỏi về trạng thái chứng từ chưa xác minh.

K1 và các mã DD là giả định thiết kế sẽ được mô tả tiếp, không phải hệ thống đã tồn tại.

### Liên kết không thay thế việc làm rõ

Một dòng “xem tài liệu chung” không nói story có thay đổi dữ liệu, bỏ qua kiểm soát hay tạo tác động mới không. Khi refinement, cần xác định phần áp dụng và cách kiểm chứng ở đúng đường xử lý.

Các story có thể cùng dùng một thành phần thực thi. Điều đó giúp giảm lặp triển khai, nhưng không tự chứng minh từng bộ chuyển đổi đưa vào dữ liệu đúng. Cần phân biệt tái sử dụng quy tắc với bằng chứng tích hợp của từng kênh.


## 4. Làm yêu cầu chất lượng đủ rõ để kiểm chứng

“Chạy nhanh”, “an toàn”, “ổn định” hoặc “dễ dùng” chưa có điều kiện quan sát. Cần biết ai hoặc sự kiện nào kích hoạt, trong môi trường nào, kết quả cần thấy và thước đo là gì.

Một mẫu trao đổi:

```text
Ai/sự kiện nào tạo tình huống:
Thao tác và phạm vi:
Điều kiện môi trường/dữ liệu:
Hành vi hoặc thuộc tính cần có:
Điểm đo và đơn vị:
Ngưỡng/điều kiện chấp nhận đã được xác nhận:
Nguồn dữ liệu kiểm tra:
Story/thành phần liên quan:
Phần chưa rõ:
```

Không phải mẫu bắt buộc của một khung Agile. Nó giúp biến lời mong muốn thành câu hỏi có thể trả lời.

### Ví dụ hiệu năng chưa đủ căn cứ

Phát biểu nháp: “Mọi thao tác phải nhanh”.

Cần làm rõ:

- Đang đo nhận phiếu, đánh giá quy tắc, tạo công việc hay mở báo cáo?
- Tính từ điểm nào đến điểm nào, có gồm chờ nguồn chứng từ không?
- Với kích thước dữ liệu, mức đồng thời và điều kiện vận hành nào?
- Đánh giá phân bố thời gian hay một giá trị trung bình?
- Ngưỡng và nguồn xác nhận là gì?
- Khi lỗi hoặc chậm nguồn, kết quả được thể hiện thế nào theo hợp đồng?

Đề không có các giá trị đó. Có thể chuẩn bị phép đo để thu bằng chứng, nhưng chưa được đánh “đạt yêu cầu phản hồi” hoặc tự đặt hai giây làm SLA.

Một story nhanh trên dữ liệu mẫu nhỏ không chứng minh báo cáo lớn hoặc luồng tích hợp có cùng kết quả.

### Ví dụ quyền truy cập

Phát biểu nháp: “Chỉ người có quyền được xem”.

Cần xác định vai trò, dữ liệu, thao tác và đường truy cập: tra cứu một phiếu, tìm kiếm, xuất báo cáo, đọc lịch sử hoặc thay đổi dữ liệu có thể là các quyền khác nhau.

Đề chưa cung cấp quyền cụ thể. Không tự cho người gửi xem mọi phiếu, cũng không coi việc giấu một nút là bằng chứng mọi đường truy cập đã được kiểm soát.

Mỗi story thêm đường truy cập cần biết chính sách đã được xác nhận áp dụng ở đâu và phải thử những trường hợp được/không được phép nào. Nếu chính sách chưa có, ghi điều kiện cần làm rõ trước áp dụng.

### Ví dụ khả năng truy nguyên

Nhu cầu đo sai cấp lần đầu đòi hỏi giữ được cấp đầu, không chỉ cấp hiện tại. Có thể đề xuất cụ thể hóa:

> Với mỗi lần giao thuộc phạm vi theo dõi, có thể đối soát dữ kiện đã dùng, kết quả quyết định, cấp thực tế giao đầu và các lần sửa theo định danh cùng phiên bản.

Đây là thiết kế để đáp ứng nhu cầu đã có, không tự đặt thời hạn lưu, công nghệ nhật ký hoặc quyền xem. Các chi tiết đó cần được xác nhận theo mục đích và điều kiện thực tế.

Có dữ liệu được ghi không tự chứng minh có thể tra cứu đúng hoặc đủ. Cần một nhiệm vụ đối soát trên các trường hợp bình thường, từng sửa và chưa xác minh.

## 5. Quản lý hợp đồng dữ liệu như một phần của kết quả

Các story có thể dùng cùng tên trường nhưng khác nghĩa. Một từ điển cần gắn đơn vị, thời điểm, nguồn và trạng thái, không chỉ kiểu kỹ thuật.

Bộ DD minh họa:

| Mã | Nội dung cần thống nhất | Ý nghĩa cho các story |
|---|---|---|
| DD-01 | Số tiền theo đồng, giá trị đã dùng khi đánh giá, không tự làm tròn | Mọi kênh phải đưa đúng giá trị vào BR-01 |
| DD-02 | Trạng thái chứng từ phân biệt đủ, thiếu, chưa xác minh | Định tuyến không tự biến chưa biết thành đủ/thiếu |
| DD-03 | Mã phiếu, mã lần đánh giá và mã công việc có quan hệ rõ | Nối dữ kiện, kết quả và tác động; không đếm lẫn các đối tượng |
| DD-04 | Cấp giao lần đầu khác cấp hiện tại; giữ lịch sử sửa | Tra cứu và chỉ số lần đầu không xóa sai lệch cũ |
| DD-05 | Mốc giao/bắt đầu có nguồn, ngày và múi giờ; thiếu mốc khác chưa bắt đầu | Báo cáo chờ có tập quan sát và trạng thái đúng |
| DD-06 | Phiên bản quy tắc, cấu hình và ánh xạ liên quan | Dựng lại quyết định theo bối cảnh đã dùng |

Đây là hợp đồng đề xuất để trao đổi, chưa phải schema thật. Có thể dùng một cách biểu diễn khác nếu giữ được nghĩa vụ và bằng chứng.

### Kiểu dữ liệu không giải quyết hết ý nghĩa

Các giá trị sau cần hợp đồng rõ:

```text
20000000
"20000000"
"20.000.000"
null
thiếu trường số tiền
true
```

Một số có thể là giá trị đã chuẩn hóa, một số là chuỗi hiển thị hoặc dữ liệu sai kiểu. Không tự chuyển boolean thành tiền, chuỗi trống thành 0 hoặc số phần lẻ thành số nguyên.

Trong JSON, số phần lẻ dùng dấu chấm, ví dụ `20000000.5`; không có dấu phân cách hàng nghìn trong giá trị số. Cách người dùng nhìn số trên màn hình khác payload mà bộ quyết định nhận.

Một thành phần chuẩn hóa có thể nằm trước quyết định. Cần giữ đủ bằng chứng đầu vào thô và sau chuyển đổi để biết lỗi đến từ dữ liệu hay quy tắc.

### Dữ kiện hiện tại khác dữ kiện tại thời điểm quyết định

Nếu phiếu được sửa tiền sau khi đã giao, không dùng tiền mới để tự kết luận lần giao cũ đúng hoặc sai. Cần dữ kiện và phiên bản của lần đánh giá tương ứng.

Nếu chỉ lưu một cấp hiện tại, một lần sửa có thể xóa bằng chứng sai cấp đầu. Story sửa cấp có trách nhiệm bảo toàn lịch sử cần thiết nếu đó là phạm vi đã xác nhận; story báo cáo không thể tự dựng điều chưa được giữ.

Cần làm rõ chính sách sửa/gửi lại/đánh giá lại khi có tình huống tương ứng. Bài không tự quy định mọi thay đổi tiền đều tạo một lần duyệt mới hoặc quyền nào được sửa.

### Thay đổi hợp đồng phải có ánh xạ và phạm vi

Khi một kênh đề nghị gửi theo triệu đồng thay vì đồng, đó là thay đổi ý nghĩa dữ liệu cần kiểm soát. Không chỉ đổi nhãn mà giữ nguyên giá trị số, hoặc để story khác tự đoán.

Cần xác định bên cung cấp/nhận, phiên bản, cách phân biệt, dữ liệu cũ, những consumer chịu ảnh hưởng và phép đối soát. Nếu không có căn cứ dùng hai phiên bản song song, chưa được coi là tương thích.

## 6. Lập ma trận áp dụng xuyên story

Giả định bài có bốn story:

- S-K1: nhận phiếu qua K1 đến công việc đúng cấp.
- S-K2: thực hiện cùng nhiệm vụ qua K2.
- S-TRACE: tra căn cứ và lịch sử của một phiếu theo quyền.
- S-METRIC: xem chỉ số và các nhóm dữ liệu của một tập phiếu.

K1, K2 và các khả năng nguồn là giả định để thiết kế. Chưa có kết quả thực thi hoặc xác nhận sizing.

| Nghĩa vụ | S-K1 | S-K2 | S-TRACE | S-METRIC |
|---|---|---|---|---|
| BR-01–BR-04 | Thực thi và kiểm tra tác động qua K1 | Thực thi và kiểm tra tác động qua K2 | Trình bày căn cứ đúng phiên bản; không tự đánh giá lại như quyết định mới | Dùng căn cứ tương ứng để đối chiếu, giữ phạm vi chỉ số |
| DD-01–DD-03 | Đưa vào đúng nghĩa, liên kết kết quả/công việc | Đối soát ánh xạ riêng của K2 | Dùng liên kết để lấy đúng phiếu/lần | Chọn và đếm đúng đối tượng |
| DD-04 | Ghi hoặc liên kết được cấp đầu | Giữ cùng nghĩa dù kênh khác | Thấy cấp đầu và lịch sử sửa | Không dùng cấp hiện tại thay cấp đầu |
| DD-05 | Thu/đối soát mốc thuộc phạm vi | Tương tự, kiểm tra nguồn riêng | Hiển thị mốc và trạng thái đúng | Phân biệt hoàn tất, đang mở, chưa rõ |
| DD-06 | Ghi phiên bản liên quan | Giữ phiên bản/ánh xạ | Truy lại bối cảnh | Không so lịch sử bằng quy tắc hiện tại một cách mặc định |
| Quyền truy cập đã xác nhận | Quyền gửi/tạo theo phạm vi | Quyền tương ứng kênh | Quyền đọc dữ kiện/lịch sử | Quyền xem/xuất tập dữ liệu |
| Hiệu năng cần làm rõ | Đo luồng K1 đúng điểm | Không suy từ K1 | Nhiệm vụ tra một phiếu | Khối lượng và nhiệm vụ báo cáo riêng |

“Áp dụng cùng nghĩa vụ” không có nghĩa sao chép cùng ca nguyên xi cho mọi story. S-TRACE cần phản ánh đúng một lịch sử từng sai, trong khi S-K1/S-K2 phải tạo quyết định mới đúng. S-METRIC cần tính đúng sai lệch từ nguồn, không tự sửa nguồn để tỷ lệ đẹp.

### Ghi được nơi tạo và nơi dùng dữ liệu

Mỗi dữ kiện quan trọng cần một quan hệ rõ: nguồn nào xác nhận, thành phần nào tạo, thành phần nào giữ lịch sử, story nào sử dụng và ai đối soát khi thiếu.

Không để cả hai story đều nói “story kia sẽ ghi cấp đầu”. Cũng không để mỗi kênh tự chọn một ý nghĩa riêng cho mốc bắt đầu.

Nếu còn một khả năng nền chưa có, ghi công việc mở đường hoặc tính đủ vào phạm vi. Ma trận liên kết không tự làm phụ thuộc biến mất hay story trở nên nghiệm thu độc lập.


## 7. Phân bố thông tin giữa nguồn chung, tiêu chí story và Definition of Done

Không có một nơi duy nhất phù hợp cho mọi nội dung. Cần biết mỗi nơi đang trả lời câu hỏi nào.

| Nơi giữ | Nội dung phù hợp | Điều không nên suy ra |
|---|---|---|
| Danh mục quy tắc | Điều kiện nghiệp vụ, thứ tự, nguồn và phiên bản | Có tài liệu là đã thực thi |
| Từ điển/hợp đồng dữ liệu | Nghĩa trường, đơn vị, nguồn, lịch sử, trạng thái và ánh xạ | Có schema là dữ liệu đầy đủ/đúng |
| Danh mục chất lượng/ràng buộc | Phạm vi, điều kiện, thước đo, ngưỡng có căn cứ | Một từ “an toàn/nhanh” đã đủ để nghiệm thu |
| Hạng mục/story | Nghĩa vụ áp dụng, phần thay đổi, ví dụ, bằng chứng và khoảng trống | Liên kết chung thay được tiêu chí cụ thể |
| Căn cứ chất lượng chung | Cách hiểu chung về mức hoàn thành của kết quả sản phẩm | Chất lượng chung thay mọi hành vi nghiệp vụ |
| Hồ sơ bằng chứng | Điều đã quan sát, cấu hình, nguồn, dữ liệu và kết luận | Ca ở một phiên bản áp dụng vĩnh viễn cho mọi phiên bản |

Trong Scrum, Definition of Done mô tả trạng thái Increment đáp ứng các thước đo chất lượng cần thiết. Chuẩn của tổ chức nếu có là mức tối thiểu; nếu không có chuẩn như vậy, Scrum Team tạo Definition of Done phù hợp. Các Scrum Team cùng làm một sản phẩm phải dùng chung Definition of Done. [Scrum Guide 2020 — Definition of Done](https://scrumguides.org/scrum-guide.html#definition-of-done)

Bài không tự tạo Definition of Done cho một nhóm thật. Có thể đề xuất cách phối hợp như sau:

- Căn cứ chất lượng chung yêu cầu kiểm chứng phần thay đổi và những nghĩa vụ liên quan theo phạm vi.
- Story ghi rõ quy tắc/dữ liệu nào liên quan và ví dụ cần kiểm tra.
- Hồ sơ bằng chứng giữ phiên bản và kết quả thực tế.
- Những thông số chất lượng chưa có nguồn vẫn là câu hỏi cần xác nhận.

Không đưa toàn bộ BR-01–BR-04 vào Definition of Done rồi xóa khỏi nơi quản lý nghiệp vụ. Không để chúng chỉ nằm trong một story cũ đã đóng, khiến story mới không biết phải áp dụng.

### Yêu cầu sản phẩm khác với công việc cải thiện năng lực

“Ghi được cấp giao lần đầu” là một khả năng cần có để đo đúng. “Thêm trường lưu cấp đầu” là một cách thực hiện có thể được đề xuất. Căn cứ chất lượng chung có thể yêu cầu lịch sử không bị mất khi phần liên quan thay đổi, nhưng câu đó chưa tự triển khai khả năng đang thiếu.

Nếu nền chưa hỗ trợ, cần công việc và bằng chứng để xây/điều chỉnh. Đừng biến một yêu cầu chưa có thành một ô đã được đáp ứng trong mẫu chuẩn.

Tương tự, một story “cải thiện hiệu năng” cần tình huống, điểm đo và kết quả riêng. Nó không làm những story khác được miễn yêu cầu hiệu năng đã xác nhận trong khi chờ.

### Phải xem cả từng story và kết quả tích hợp

Một story thay schema có thể không thay giao diện nhưng ảnh hưởng báo cáo. Một story thêm kênh có thể không sửa quy tắc chung nhưng đưa sai kiểu hoặc đơn vị vào nó.

Vì vậy, cần kiểm tra phần thay đổi của story và những tương tác mà nó làm ảnh hưởng. Không đợi một “story tích hợp cuối” mới xem dữ liệu chung có cùng nghĩa, nếu các phần trước đã nhận trách nhiệm tạo tác động.

## 8. Quản lý thay đổi theo phiên bản và phạm vi ảnh hưởng

Một thay đổi dùng chung cần được lần qua chuỗi:

```text
Nguồn quy tắc/chất lượng/dữ liệu
    -> story và thành phần liên quan
    -> producer/consumer, dữ liệu cũ và công việc mở
    -> ca kiểm chứng cùng bằng chứng
    -> cách áp dụng và theo dõi.
```

Một quy trình trao đổi đề xuất:

1. Ghi nội dung thay đổi và phân biệt nó với việc làm rõ hoặc sửa lỗi.
2. Xác định nguồn có quyền xác nhận phần nghiệp vụ/chất lượng/dữ liệu tương ứng.
3. Tìm story, thành phần và dữ liệu chịu ảnh hưởng qua liên kết.
4. Cập nhật cùng bộ thông tin cần thiết, tránh giữ bản cũ ở một story khác.
5. Chọn ca cần chạy và môi trường đủ quan sát tác động.
6. Giữ bằng chứng theo phiên bản, phần chưa xác minh và điều kiện áp dụng.
7. Đối soát kết quả sau áp dụng trong phạm vi được xác nhận.

Đây là cách tổ chức học tập, không phải một chuỗi ký duyệt bắt buộc do Agile quy định.

### Phân biệt thay đổi quy tắc với sửa lỗi thực hiện

Nếu một kênh chọn trưởng bộ phận tại đúng 20 triệu, trong khi BR-04 đã rõ, cần sửa thực hiện và giữ lỗi phiên bản cũ. Không tạo phiên bản quy tắc nói 20 triệu thuộc giám đốc như thể trước đó nghiệp vụ chưa có quy định.

Nếu tổ chức thật xác nhận một ngưỡng mới, cần phiên bản, hiệu lực và cách xử lý lịch sử/phiếu đang mở. Bài không cung cấp thay đổi đó, nên không tự đặt ngưỡng hoặc cơ chế hồi tố.

Giữ dữ kiện và phiên bản đã dùng để giải thích lịch sử. Một lần đối chiếu hiện tại có thể phát hiện lỗi, nhưng không được âm thầm viết lại đầu ra quá khứ hoặc xóa lần giao sai.

### Phân biệt thay đổi schema với thay đổi nghĩa

Thêm một trường tùy chọn không phải lúc nào cũng tương đương đổi đơn vị tiền. Đổi mã trạng thái hoặc cách biểu diễn mốc trống có thể phá cách hiểu của báo cáo dù tên API không đổi.

Cần thử các consumer liên quan. “Kết nối vẫn thành công” không đủ nếu dữ liệu được diễn giải khác.

Nếu vận hành hai phiên bản cùng lúc, phải xác định cách phân biệt, chuyển đổi, giữ lịch sử và trách nhiệm. Chưa có cơ chế đó thì ghi phụ thuộc, không tự coi mọi phiên bản tương thích.

### Không bỏ quên công việc đang mở

Một phiếu có thể đã được giao trước thay đổi rồi bắt đầu sau thay đổi. Cần biết nguồn nào giữ mốc và phiên bản nào chi phối lần đánh giá, nếu có đánh giá lại.

Không dùng thời điểm nạp lại làm mốc giao lần đầu. Không để hai nơi cùng tạo công việc cho một lần xử lý vì mỗi story đều cho rằng mình có trách nhiệm.

Cách giải quyết cần quy tắc vòng đời và quyền tác nghiệp được xác nhận. Bài không tự cho phép hủy, chuyển hoặc tạo lại công việc thật.

## 9. Thiết kế bằng chứng có hai mức bao phủ

| Mức | Câu hỏi | Bằng chứng minh họa |
|---|---|---|
| Trong story | Đường xử lý mà story nhận có đúng nghĩa vụ không? | Ca theo kênh, dữ liệu sau ánh xạ, kết quả và tác động |
| Xuyên story | Dữ liệu/quy tắc vẫn cùng nghĩa khi được dùng tiếp không? | Phiếu tạo từ kênh, tra lại sau sửa, dựng chỉ số từ lịch sử và đối soát |

Một ví dụ xuyên story:

```text
Nhận phiếu
    -> đánh giá và tạo công việc
    -> ghi mốc giao/cấp đầu
    -> sau một lần sửa vẫn giữ lịch sử
    -> tra lại đúng căn cứ
    -> báo cáo vẫn tính lần giao đầu.
```

Có thể dùng môi trường và dữ liệu giả lập để kiểm tra. Không tạo một lần giao sai thật chỉ để làm dữ liệu báo cáo; có thể chuẩn bị lịch sử thử có lỗi đã biết hoặc mô phỏng tác động.

### Bộ ca chung của quy tắc

| Tiền, đồng | Chứng từ | Kết quả mong đợi |
|---:|---|---|
| -1 | Thiếu | Dừng ở tiền, chưa chọn cấp |
| 0 | Đủ | Dừng ở tiền, chưa chọn cấp |
| 1 | Đủ | Trưởng bộ phận |
| 19.999.999 | Đủ | Trưởng bộ phận |
| 20.000.000 | Đủ | Giám đốc |
| 20.000.001 | Đủ | Giám đốc |
| 20.000.000,5 | Đủ | Dừng vì tiền không nguyên, chưa chọn cấp |
| 19.000.000 | Thiếu | Trả bổ sung trước chọn cấp/công việc |
| 25.000.000 | Thiếu | Trả bổ sung trước chọn cấp/công việc |

Đây là ca dự kiến, không phải kết quả đã chạy trên engine. Bộ ca cần được thực hiện qua đường xử lý thuộc phạm vi, không chỉ đưa thẳng dữ liệu chuẩn vào bảng quyết định.

Với số không hợp lệ đồng thời thiếu chứng từ, BR-01 đứng trước. Với thiếu chứng từ, cần dấu vết hoặc bằng chứng tương đương cùng công việc thực tế, không chỉ mã phản hồi cuối.

Một engine trả đúng mã giám đốc nhưng công việc giao trưởng bộ phận là sai kết quả đầu-cuối. Một kênh nhận sai đơn vị có thể tạo đầu ra đúng theo giá trị sai; cần xem cả dữ kiện nguồn.

### Ma trận bằng chứng theo phiên bản

```text
Mã nghĩa vụ:
Phiên bản quy tắc/hợp đồng/chất lượng:
Story và phiên bản thành phần:
Ca, dữ liệu và môi trường:
Kết quả gốc, ánh xạ, tác động:
Giới hạn:
Trạng thái: phù hợp, không phù hợp hoặc chưa đủ căn cứ:
Thay đổi nào khiến bằng chứng phải được xem lại:
```

Không đánh toàn bộ ma trận là đạt vì một ca chung đã chạy. Có thể tái sử dụng bằng chứng của thành phần không đổi khi có căn cứ, nhưng phải kiểm tra phần ánh xạ/tích hợp bị tác động.

Nếu còn ca chưa chạy hoặc chưa đủ đáp án, giữ trạng thái đó. Không biến ô trống thành “không có lỗi”.

## 10. Định nghĩa chỉ số một lần và giữ cùng nghĩa ở nơi sử dụng

### Sai cấp lần đầu

Định nghĩa học tập:

```text
Mẫu số:
  phiếu có tiền nguyên dương, đủ chứng từ,
  cấp thực tế giao lần đầu đã xác minh.

Tử số:
  phiếu trong mẫu số có cấp đầu khác BR-03/BR-04.

Tỷ lệ sai cấp lần đầu = tử số / mẫu số × 100%.
```

Một lần sửa không xóa lỗi đầu. Phiếu đủ điều kiện chưa rõ cấp được báo riêng. Phiếu tiền sai hoặc thiếu chứng từ mà đã được chọn cấp là vi phạm điều kiện/thứ tự cần báo riêng, không tùy tiện đưa vào mẫu số hoặc bỏ qua.

Không có mẫu số đủ điều kiện thì ghi chưa tính được theo tập quan sát, không báo 0% như bằng chứng không có lỗi.

### Thời gian chờ

```text
Khoảng chờ hoàn tất của lần giao đầu
  = lúc người nhận lần đầu bắt đầu - lúc giao lần đầu.
```

Tách ba nhóm:

1. Có đủ hai mốc: khoảng chờ đã hoàn tất.
2. Xác nhận chưa bắt đầu tại mốc chốt: tuổi chờ đang mở, báo riêng.
3. Chưa xác minh được mốc/trạng thái bắt đầu: dữ liệu chưa rõ.

Thiếu mốc không tự là 0 hoặc đang chờ. Mốc chốt không phải lúc đã bắt đầu. Nếu thời gian mâu thuẫn, đối soát thay vì lấy trị tuyệt đối.

Chờ của người nhận sai cấp khác thời gian đến khi người có đúng thẩm quyền bắt đầu sau sửa. Cần thêm dữ liệu cho chỉ số sau. Chưa có SLA thì không kết luận tuân thủ; phút chờ không tự là giờ công hoặc tiền.

S-TRACE và S-METRIC có thể hiển thị khác cách nhưng không được tự đổi nghĩa. Nếu một màn hình dùng cấp đầu còn báo cáo xuất dùng cấp hiện tại, nguồn chung đã không được áp dụng nhất quán.


## 11. Thực hành: phát hiện khoảng trống giữa các story

### 11.1. Hồ sơ giả lập đang được đề nghị hoàn thành

Nhóm đang xem S-K1, S-K2, S-TRACE và S-METRIC. Một nguồn ghi quy tắc chung đã có BR-01–BR-04. Chưa có ngưỡng hiệu năng, chính sách quyền tra cứu, thời hạn lưu hoặc cơ chế áp dụng thật được xác nhận.

Các kết quả dưới đây là **bằng chứng mô phỏng học tập**, không phải kết quả chạy engine hoặc hệ thống thật:

| Mục | Điều quan sát được | Kết luận đang được đề nghị |
|---|---|---|
| E01 — S-K1 | Bộ ca đầu vào chuẩn đúng ở thành phần quyết định; chưa đối soát công việc từ kênh | Đánh toàn bộ story đầu-cuối là đạt |
| E02 — S-K2 | Một phiếu nguồn 20.000.000 đồng được bộ ánh xạ đưa thành số 20 trong trường có nghĩa theo đồng; đầu ra trưởng bộ phận | Cho rằng mô hình không lỗi nên story đạt |
| E03 — S-TRACE | Sau sửa cấp, giao diện chỉ hiển thị cấp hiện tại; chưa truy được cấp đầu từ nơi khác | Cho rằng lịch sử không còn cần vì phiếu đã đúng |
| E04 — S-METRIC | Dùng cấp hiện tại; mốc bắt đầu trống được gán 0 để tính trung bình | Cho rằng báo cáo đủ dữ liệu |
| E05 — Chất lượng chung | Có một phép đo với dữ liệu mẫu và một người dùng; chưa chốt điểm đo, tải hoặc ngưỡng | Ghi yêu cầu “nhanh” đã đạt cho mọi story |
| E06 — Quyền | Tra được tất cả phiếu bằng tài khoản thử có quyền rộng; chưa có ma trận quyền sử dụng | Ghi đã kiểm tra phân quyền cho mọi người dùng |
| E07 — Thiếu chứng từ | Phản hồi cuối cần bổ sung, nhưng dấu vết cho thấy đã chọn giám đốc/tạo công việc trước trả lại | Chỉ xét phản hồi cuối để đánh đạt |

Tên trường, tài khoản và cách triển khai là giả định của bài. Không có căn cứ coi đề nghị hoàn thành trong cột cuối là một quyết định đã được chấp thuận.

### 11.2. Bộ dữ liệu lịch sử dùng chung

Các phiếu độc lập, cùng ngày 15/12/2026, múi giờ `+07:00`; mốc chốt 10:00.

| Phiếu | Tiền nguồn, đồng | Chứng từ | Cấp/hành vi lần đầu đã xác minh | Giao lần đầu | Người nhận lần đầu bắt đầu |
|---|---:|---|---|---|---|
| X01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:06 |
| X02 | 20.000.000 | Đủ | Trưởng bộ phận; sau đó sửa sang giám đốc | 09:05 | 09:23 |
| X03 | 25.000.000 | Đủ | Giám đốc | 09:10 | 09:40 |
| X04 | 18.000.000 | Đủ | Trưởng bộ phận; xác nhận chưa bắt đầu tại 10:00 | 09:20 | Chưa bắt đầu |
| X05 | 19.000.000 | Đủ | Trưởng bộ phận; nguồn bắt đầu chưa xác minh | 09:30 | Chưa biết |
| X06 | 25.000.000 | Thiếu | Chọn giám đốc và tạo công việc trước trả lại | — | — |
| X07 | 20.000.000,5 | Đủ | Chọn giám đốc và tạo công việc | — | — |

Bằng chứng bổ sung:

- Số tiền nguồn, tình trạng chứng từ và cấp đầu đã xác minh như bảng.
- X02 chính là trường hợp ánh xạ sai ở E02. Giá trị nguồn là căn cứ nghiệp vụ; số 20 đưa vào quyết định là sai nghĩa đơn vị, không phải số tiền thật của phiếu.
- X06 là tình huống E07; có vi phạm thứ tự đã xác nhận.
- X07 đã tạo công việc từ tiền không nguyên; đây là vi phạm điều kiện, không chỉ lỗi hiển thị.
- X05 có đủ bằng chứng cấp đầu dù nguồn bắt đầu chưa rõ.
- Chưa có mốc người nhận đúng cấp bắt đầu sau sửa X02 hoặc phê duyệt cuối.
- Dấu gạch không phải thời gian chờ bằng 0. Không có SLA hoặc dữ liệu công sức/tiền.
- Bộ dữ liệu có lỗi lịch sử đã biết để kiểm tra báo cáo; nó không phải đáp án mà luồng định tuyến mới phải tái tạo.

### 11.3. Nhiệm vụ

1. Phân loại nội dung BR, DD, yêu cầu chất lượng và cách kiểm chứng, không coi mọi phần dùng chung đều là phi chức năng.
2. Lập ma trận áp dụng cho S-K1, S-K2, S-TRACE và S-METRIC.
3. Đánh giá E01–E07: sai lệch nào đã xác nhận, nội dung nào chỉ chưa được chứng minh?
4. Xác định dữ liệu nào phải có ở nơi tạo tác động, không thể đợi story báo cáo tự dựng.
5. Tính chỉ số đúng của X01–X07; mô tả kết quả sai mà E03/E04 có thể tạo ra.
6. Lập kế hoạch sửa/kiểm chứng theo phiên bản; nêu story khác chịu ảnh hưởng.
7. Viết kết luận có giới hạn, không dùng một câu “đạt Definition of Done” để bỏ câu hỏi còn mở.

## 12. Tự đối chiếu: quản lý nghĩa vụ và bằng chứng

### 12.1. Phân loại và nguồn áp dụng

BR-01–BR-04 là quy tắc nghiệp vụ. Chúng cùng áp dụng ở kênh nhận nhưng không vì thế biến thành yêu cầu phi chức năng.

Đơn vị tiền, trạng thái chứng từ, cấp đầu, định danh và mốc là hợp đồng dữ liệu. Chúng hỗ trợ cả chức năng và cách kiểm chứng.

“Nhanh” là phát biểu chất lượng chưa đủ rõ. Cần tình huống, tải, điểm đo, thước đo và ngưỡng được xác nhận trước khi có thể kết luận đạt.

Quyền cần làm rõ chính sách và từng thao tác. Một tài khoản thử có quyền rộng không chứng minh các tài khoản khác bị giới hạn đúng. Chưa có chính sách thì không thể tự điền các vai trò/giới hạn rồi tuyên bố đã nghiệm thu.

Ma trận áp dụng có thể theo phần 6. Nội dung quan trọng là xác định nơi tạo dữ liệu, nơi dùng và cách đối soát; không chỉ đặt một dấu tích cho mọi ô.

### 12.2. Đánh giá kết luận đang được đề nghị

| Mục | Kết luận đúng phạm vi | Việc cần tiếp |
|---|---|---|
| E01 | Có bằng chứng về quy tắc trên đầu vào chuẩn, chưa đủ cho toàn story | Thử qua kênh, đối soát ánh xạ và công việc |
| E02 | Có sai lệch dữ liệu và cấp đầu-cuối đã xác nhận | Sửa ánh xạ, kiểm tra đơn vị ở nguồn/đích và ca ngưỡng |
| E03 | Chưa cung cấp được lịch sử cần cho nhiệm vụ | Xác minh nguồn còn giữ cấp đầu không; bổ sung khả năng nếu thiếu |
| E04 | Sai định nghĩa chỉ số và cách xử lý dữ liệu thiếu | Sửa dữ liệu đầu vào/phép tính, giữ nhóm chưa rõ |
| E05 | Chưa chứng minh yêu cầu chất lượng | Làm rõ tình huống/ngưỡng; phép đo mẫu chỉ là quan sát hẹp |
| E06 | Chưa chứng minh kiểm soát quyền theo phạm vi người dùng | Xác nhận chính sách rồi thử trường hợp được/không được phép |
| E07 | Có vi phạm BR-02 đã xác nhận | Sửa thứ tự và đối soát tác động, không chỉ trường cuối |

Không kết luận E05 đã vi phạm một SLA chưa tồn tại. Cũng không đánh đạt vì không có ngưỡng. Cách ghi đúng là yêu cầu chất lượng còn thiếu cơ sở nghiệm thu.

Không gọi E02 là mô hình quy tắc chắc chắn sai: số 20 theo đồng có thể được mô hình chọn đúng nhánh của nó. Toàn chuỗi vẫn sai vì dữ kiện tiền bị đổi nghĩa. Sửa mô hình để bù riêng bộ ánh xạ sai sẽ làm các kênh khác khó nhất quán.

E07 khác một trường hợp thiếu nhật ký. Ở đây đã có dấu vết chọn cấp/tạo công việc trước trả lại, nên không ghi “chưa biết” để né sai lệch.

### 12.3. Dữ liệu cần giữ từ khi xử lý

Tối thiểu theo mục đích bài:

- Số tiền và tình trạng chứng từ thực sự dùng, cùng nguồn/nghĩa đã xác minh.
- Định danh phiếu, lượt đánh giá, kết quả và công việc để liên kết.
- Phiên bản quy tắc/ánh xạ liên quan.
- Cấp thực tế giao đầu và những lần sửa.
- Mốc giao/bắt đầu, nguồn xác nhận và cách phân biệt chưa rõ/đang mở.
- Bằng chứng cần thiết để kiểm tra thứ tự.

Đây không phải yêu cầu lưu mọi payload hoặc dữ liệu cá nhân vô hạn. Phạm vi, quyền, cách giữ và thời hạn cần được xác nhận theo điều kiện thực tế. Phần phải giữ được chọn từ mục đích truy nguyên và đo đã có.

Nếu nguồn vẫn giữ lịch sử mà giao diện chưa đọc được, cần sửa đường truy xuất và xác minh quyền. Nếu lịch sử đã bị mất, không thể chỉ đổi giao diện để có bằng chứng thật; cần tìm nguồn tương ứng hoặc ghi phần chưa dựng lại được.

### 12.4. Chỉ số đúng và sai

Tập mẫu số sai cấp là X01–X05: năm phiếu tiền nguyên dương, chứng từ đủ và cấp đầu đã xác minh. X02 sai theo số tiền thật 20 triệu.

```text
Tỷ lệ sai cấp lần đầu = 1/5 × 100% = 20%.

Chờ hoàn tất:
  X01 = 6 phút.
  X02 = 18 phút.
  X03 = 30 phút.
Trung bình = (6 + 18 + 30)/3 = 18 phút.
```

X04 có tuổi chờ mở được xác nhận 40 phút tại 10:00. X05 chưa rõ nguồn bắt đầu, không gán 0 hoặc tự coi đang mở 30 phút. X05 vẫn thuộc mẫu số sai cấp vì cấp đầu đã rõ.

X06 và X07 không thuộc mẫu số đủ điều kiện. Phải báo riêng X06 vi phạm thứ tự chứng từ, X07 vi phạm điều kiện tiền nguyên. Không lấy ba lỗi trên tổng bảy phiếu làm tỷ lệ sai cấp đã định nghĩa.

Nếu dùng cấp hiện tại, lỗi X02 có thể biến mất và báo cáo sai thành 0/5 = 0%. Nếu dùng số 20 đã ánh xạ sai làm “tiền nghiệp vụ”, báo cáo cũng có thể che lỗi bằng cách so với dữ kiện sai. Cần giữ nguồn và đối soát nghĩa.

Nếu gán cả X04 và X05 bằng chờ 0 rồi chia cho năm phiếu:

```text
Trung bình sai = (6 + 18 + 30 + 0 + 0)/5
              = 10,8 phút.
```

10,8 thấp hơn 18 không chứng minh quy trình nhanh hơn. Nó được tạo ra bởi đổi tập tính và cách xử lý thiếu dữ liệu.

Khoảng 18 phút của X02 thuộc người nhận lần đầu, không phải thời gian đến khi giám đốc bắt đầu sau sửa. Chưa có căn cứ tính chỉ số sau, phê duyệt cuối, SLA hoặc tiền lợi ích.

Story báo cáo có thể đạt khi phản ánh đúng lỗi lịch sử và giới hạn dữ liệu. Nó không cần biến các quyết định sai trong nguồn thành đúng để có tỷ lệ đẹp. Story tạo quyết định mới thì phải được thử theo kết quả đúng, không sao chép lỗi nguồn.

### 12.5. Phạm vi sửa và kiểm chứng

| Thay đổi đề nghị | Story/nghĩa vụ bị ảnh hưởng | Bằng chứng cần có |
|---|---|---|
| Sửa ánh xạ tiền K2 | S-K2, DD-01, BR-01/BR-03/BR-04; rà consumer dùng tiền | Giá trị nguồn/sau ánh xạ cùng các ca âm, 0, phần lẻ và ngưỡng |
| Sửa thứ tự thiếu chứng từ | Các kênh gọi đường xử lý đó, BR-02 | Không chọn cấp/tạo công việc trước trả ở ca dưới/trên ngưỡng |
| Bảo toàn/truy xuất cấp đầu | Nơi tạo/sửa công việc, S-TRACE, S-METRIC, DD-04 | Tra lại một phiếu đã sửa và dựng lại chỉ số |
| Sửa nhóm dữ liệu chờ | Nguồn mốc và S-TRACE/S-METRIC, DD-05 | Ba nhóm hoàn tất/mở/chưa rõ không bị gộp |
| Làm rõ chất lượng | Story/thao tác thuộc phạm vi yêu cầu | Tình huống, thước đo, ngưỡng có nguồn và kết quả thử phù hợp |
| Làm rõ quyền | Mọi đường truy cập dữ liệu tương ứng | Chính sách được xác nhận và thử quyền theo vai trò/thao tác |

Không phải mọi thay đổi đều buộc chạy lại mọi ca của cả sản phẩm. Cần lựa chọn theo phạm vi ảnh hưởng và căn cứ, nhưng không bỏ kiểm tra consumer chỉ vì story của nó đã đóng.

Giữ phiên bản bằng chứng trước/sau. Nếu phần dùng chung thay đổi, cập nhật liên kết thay vì chỉ sửa riêng một bản sao tiêu chí.

Một kết luận phù hợp:

> Chưa đủ căn cứ coi các story đầu-cuối hoàn thành từ các kết quả riêng đang có. Đã xác nhận lỗi ánh xạ, thứ tự và phép tính; còn thiếu bằng chứng công việc, lịch sử, chất lượng và quyền tương ứng. Cần sửa đúng nguồn nghĩa vụ, xác định story/consumer chịu ảnh hưởng và kiểm chứng xuyên luồng. Chưa có SLA hoặc quyền áp dụng để tự bổ sung vào kết luận.

Không có một cuộc họp hoặc quyết định triển khai thật được mô tả, nên kết luận này là đề xuất phân tích của bài.


## 13. Hai ví dụ độc lập về dữ kiện xuyên story

### Hoàn tiền có yêu cầu gửi trùng

Dữ kiện độc lập: đơn hàng 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng.

Nếu hai yêu cầu được thực hiện thành công đúng một lần, tổng hoàn là 500.000 đồng và giá trị còn lại là 400.000 đồng. Không coi bản gửi lại là yêu cầu mới để ra 700.000 đồng.

Story gửi, story thực hiện và story báo cáo cần cùng hiểu định danh yêu cầu nghiệp vụ khác mã mỗi lần truyền. Nơi tạo bút toán cần giữ cơ chế tránh lặp theo hợp đồng; nơi tra trạng thái cần đối soát đúng tác động; nơi báo cáo không cộng số lần nhận thành số khoản hoàn.

Không dùng riêng số tiền làm khóa vì hai yêu cầu độc lập có thể cùng số tiền. Hợp đồng khóa, phạm vi và cách xử lý cùng khóa khác nội dung cần xác nhận; bài không đặt chính sách hoàn hoặc quyền hủy/bù.

Một phản hồi “đã nhận trước đó” chưa chứng minh không có bút toán lặp. Bằng chứng phải đi qua nơi tạo tác động. Không để kiểm soát lặp sang story sau trong khi story trước đã nhận trách nhiệm tạo khoản hoàn.

### API giao hàng sai thứ tự, trùng hoặc thất lạc

Dữ kiện độc lập: đối soát theo mã vận đơn và mã sự kiện. Story nhận thông điệp, cập nhật trạng thái và thông báo phải giữ cùng nghĩa cặp khóa, thời điểm và quy tắc thứ tự.

Cùng mã sự kiện ở vận đơn khác không tự là bản trùng. Bản nhận sau cùng không tự là sự kiện nghiệp vụ mới nhất. Thiếu bản ghi chưa chứng minh hoạt động chưa xảy ra.

Nếu nơi nhận đã nhận diện trùng nhưng nơi thông báo vẫn tạo tác động hai lần, kết quả xuyên story chưa đúng. Cần quan sát dữ liệu/tác động ở đúng điểm kết thúc.

Chưa có hợp đồng trạng thái, nguồn đối soát hoặc thời hạn chờ thì ghi câu hỏi cần làm rõ, không tự đặt SLA. Nhận diện khóa đúng là một phần bằng chứng, chưa thay cho quy tắc cập nhật và đối soát thiếu.

Hai ví dụ độc lập không cộng vào tập X01–X07 hoặc chỉ số duyệt phiếu. Chúng cho thấy nghĩa dữ liệu và nghĩa vụ kiểm soát phải đi theo kết quả, không dừng ở ranh giới thẻ story.

## 14. Giữ quản lý chung đủ gọn để dùng được

Có thể rà định kỳ hoặc khi thay đổi liên quan bằng những câu hỏi:

- Mỗi nghĩa vụ có nguồn, trạng thái và phạm vi rõ không?
- Story liên quan đã biết áp dụng phiên bản nào và bằng chứng gì chưa?
- Producer/consumer có cùng nghĩa về tiền, trạng thái, định danh và mốc không?
- Dữ kiện cần để truy lịch sử có được giữ từ lúc tạo tác động không?
- Chuẩn chất lượng chung có bị dùng thay cho yêu cầu sản phẩm chưa triển khai không?
- Có kết luận “đạt” nào dựa trên ngưỡng/quyền chưa được xác nhận không?
- Khi thành phần dùng chung đổi, các ca và bằng chứng bị ảnh hưởng có được xem lại không?
- Lỗi lịch sử, dữ liệu chưa rõ và giới hạn môi trường có còn nhìn thấy được không?

Không cần một bộ tài liệu lớn tách khỏi công việc. Cần một nguồn nghĩa vụ được quản lý, liên kết áp dụng đủ cụ thể và bằng chứng có thể truy lại. Khi đó, chia nhỏ story vẫn giữ được độ đúng, chất lượng và nghĩa dữ liệu của kết quả chung.
