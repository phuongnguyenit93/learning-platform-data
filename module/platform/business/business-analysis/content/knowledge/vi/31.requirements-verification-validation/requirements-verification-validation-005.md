# Thẩm định bằng ví dụ, prototype và kịch bản đầu cuối

Một yêu cầu có thể được viết rõ mà vẫn chưa mô tả đúng điều người dùng cần. Một màn hình có thể được khen đẹp trong khi luồng xử lý phía sau tạo thêm công việc. Để thẩm định, BA cần đưa yêu cầu về những tình huống cụ thể, quan sát cách các bên sử dụng và kiểm tra xem kết quả có giải quyết được nhu cầu hay không.

Ba phương tiện trong bài hỗ trợ các câu hỏi khác nhau:

- **Ví dụ cụ thể:** trong điều kiện này, kết quả nào đúng và có phù hợp nhu cầu không?
- **Prototype — bản mẫu:** cách tổ chức thông tin, tương tác hoặc hành vi dự kiến có giúp người dùng thực hiện công việc không?
- **Kịch bản đầu cuối:** khi các vai trò, dữ liệu và hệ thống nối với nhau trong phạm vi đã chọn, nhu cầu có được đáp ứng xuyên suốt không?

Chúng tạo bằng chứng để làm rõ hoặc điều chỉnh yêu cầu. Một phiên trình diễn thành công không tự chứng minh giải pháp đã sẵn sàng vận hành, đáp ứng mọi tình huống hay chắc chắn tạo lợi ích như kỳ vọng.

## 1. Kết quả học tập

Sau bài học, người học có thể:

- Chọn ví dụ theo điều kiện, ranh giới và rủi ro thay vì chỉ dùng luồng thuận lợi.
- Chọn mức chi tiết của bản mẫu theo câu hỏi cần thẩm định.
- Nêu rõ phần mô phỏng, giả định và phần chưa được chứng minh.
- Xây dựng kịch bản có điểm bắt đầu, điểm kết thúc, vai trò, dữ liệu và bằng chứng.
- Điều phối phiên thẩm định để người tham gia tự diễn giải và thử thực hiện công việc.
- Phân biệt quan sát, ý kiến, kết luận về yêu cầu và quyết định có thẩm quyền.
- Chuyển phát hiện thành cập nhật yêu cầu, tiêu chí nghiệm thu hoặc câu hỏi cần làm rõ.

IIBA mô tả việc xác nhận yêu cầu và thiết kế là kiểm tra sự phù hợp với yêu cầu nghiệp vụ và giá trị cần tạo ra. Vì vậy, mục tiêu thẩm định không chỉ là xác nhận tài liệu dễ đọc, mà còn là xem nội dung có phục vụ đúng nhu cầu trong bối cảnh sử dụng hay không. [IIBA — Validate Requirements and Designs](https://www.iiba.org/globalassets/business-analysis-resources/the-business-analysis-standard/files/the-business-analysis-standard.pdf#page=48)

Các bảng, bản mẫu dạng chữ và tình huống dưới đây là giả lập phục vụ học tập. Không coi chúng là giao diện đã được chọn, quyết định đã ban hành hay quy trình thực tế của một tổ chức.

## 2. Xác định điều cần học trước khi dựng bản mẫu

### 2.1. Bắt đầu bằng câu hỏi thẩm định

Một câu hỏi hữu ích liên kết **nhu cầu → điều đang chưa chắc → bằng chứng muốn quan sát**.

| Nhu cầu hoặc vấn đề | Điều chưa chắc | Câu hỏi thẩm định |
|---|---|---|
| Người nộp biết bước tiếp theo của phiếu | Thông tin trạng thái có đủ nghĩa không? | Sau khi xem, họ có giải thích đúng việc cần làm tiếp không? |
| Hồ sơ được chuyển đúng cấp | Các bên có giữ điều kiện tiên quyết không? | Họ có chọn cấp khi phiếu thiếu chứng từ không? |
| Không tính một khoản hoàn nhiều lần | Truyền lặp có bị hiểu như nghiệp vụ mới không? | Kết quả còn đúng khi yêu cầu thứ hai gửi lại không? |
| Đối soát giao hàng đáng tin cậy | Có nhầm thứ tự nhận với thứ tự nghiệp vụ không? | Người tham gia xử lý dữ kiện đến muộn và thiếu thế nào? |
| Quy trình nối được giữa các bên | Mỗi bên có đủ dữ liệu từ bên trước không? | Có đoạn bàn giao nào không ai chịu trách nhiệm hoặc thiếu đầu vào không? |

Không cần bắt đầu bằng một bộ màn hình đầy đủ. Nếu câu hỏi chỉ liên quan ngưỡng tiền, một bảng ví dụ có thể phù hợp hơn một prototype có nhiều trang.

### 2.2. Nêu nhu cầu cần xác nhận, không chỉ quy tắc cần kiểm tra

Có hai câu hỏi liên quan nhưng khác nhau:

1. Theo căn cứ đã cho, kết quả có đúng không?
2. Kết quả và cách làm này có giúp giải quyết nhu cầu thực tế không?

Ví dụ, người tham gia có thể chọn đúng cấp nhưng không biết phiếu đang ở đâu hoặc ai cần bổ sung. Điều đó gợi ra câu hỏi về thông tin hỗ trợ công việc. Tuy nhiên, chưa được tự biến một đề nghị hiển thị thành yêu cầu đã được chấp thuận.

Ngược lại, một người thích cách chọn cấp sớm không làm phương án đó phù hợp với quy tắc trả bổ sung trước chọn cấp. Nhu cầu, sở thích và ràng buộc phải cùng được nhìn thấy.

### 2.3. Phiếu chuẩn bị thẩm định

Có thể ghi ngắn:

- **Phạm vi:** yêu cầu, quy trình, phiên bản và nhóm sử dụng.
- **Câu hỏi:** điều gì cần được xác nhận hoặc làm rõ.
- **Căn cứ:** dữ kiện, quy tắc và nguồn đã biết.
- **Giả định:** điều đang mô phỏng để có thể trao đổi.
- **Phương tiện:** ví dụ, bản mẫu, đi thử kịch bản hoặc kết hợp.
- **Người tham gia:** vai trò thực tế cần có kiến thức hoặc chịu tác động.
- **Nhiệm vụ:** việc họ cần thử, không tiết lộ sẵn cách giải.
- **Bằng chứng:** quan sát hoặc kết quả cần ghi.
- **Giới hạn:** điều phiên này không thể chứng minh.
- **Theo dõi:** cách xử lý phát hiện và câu hỏi còn mở.

Đây là mẫu làm việc, không đặt thời lượng phiên, số người hay tiêu chuẩn đạt chung cho mọi tổ chức.

## 3. Dùng ví dụ để kiểm tra ý nghĩa và giá trị của yêu cầu

### 3.1. Ví dụ phải có đủ dữ kiện để người khác tự giải

Một ví dụ nên thể hiện:

1. Bối cảnh và đối tượng.
2. Điều kiện đầu vào cần thiết.
3. Sự kiện hoặc hành động.
4. Kết quả mong đợi và lý do theo nguồn.
5. Câu hỏi về nhu cầu hoặc cách làm còn phải xác nhận.

Nếu chỉ ghi “phiếu 20 triệu”, người đọc chưa biết chứng từ có đủ không và tiền có thuộc phạm vi hợp lệ không. Không nên dùng kết quả của một ví dụ thiếu điều kiện để kết luận các bên hiểu khác quy tắc.

### 3.2. Chọn theo sự khác biệt có ý nghĩa

Dùng các nhóm:

- Luồng đủ điều kiện.
- Trường hợp thiếu hoặc đầu vào không hợp lệ.
- Ranh giới làm đổi quyết định.
- Truyền lặp, đến muộn hoặc thiếu dữ kiện khi liên quan.
- Bàn giao giữa vai trò hoặc hệ thống.
- Trường hợp chưa biết đủ để kết luận.

Không cần nhiều ví dụ giống nhau. Mười số tiền cùng dưới ngưỡng chưa thay thế được một trường hợp đúng ngưỡng hoặc thiếu chứng từ.

### 3.3. Dạng Given–When–Then có thể hỗ trợ trao đổi

Có thể diễn đạt:

> **Cho trước** dữ kiện và điều kiện.  
> **Khi** xảy ra hành động hoặc sự kiện.  
> **Thì** quan sát kết quả mong đợi.

Dạng này không tự bảo đảm ví dụ đúng hoặc đầy đủ. Quan trọng là dữ kiện, kết quả và nguồn xác nhận, không phải việc dùng ba nhãn.

Ví dụ giả lập:

> Cho trước một phiếu có số tiền nguyên dương 20.000.000 đồng và chứng từ đã được xác nhận đầy đủ; khi thực hiện chọn cấp; thì cấp được chọn là giám đốc.

Câu này nói về chọn cấp, không nói giám đốc đã bắt đầu hoặc phê duyệt xong.

### 3.4. Hỏi thêm về công việc mà ví dụ đại diện

Sau khi có kết quả, có thể hỏi:

- Kết quả này có đủ để anh/chị thực hiện bước tiếp theo không?
- Có dữ kiện quan trọng nào ngoài ví dụ mà công việc thực tế cần không?
- Ai cần biết kết quả và họ dùng nó để làm gì?
- Nếu không thể kết luận, nên báo điều gì thay vì tự đoán?
- Quy tắc đang dùng lấy từ đâu và phạm vi nào được xác nhận?

Các câu hỏi giúp thẩm định nhu cầu và phụ thuộc. Không nên chỉ hỏi “đúng chưa?” rồi xem mọi cái gật đầu là toàn bộ yêu cầu đã được xác nhận.

## 4. Dùng prototype theo mục đích

### 4.1. Bản mẫu là phương tiện học, không tự là sản phẩm

Prototype có thể là phác thảo giấy, chuỗi màn hình có liên kết, mô phỏng hành vi hoặc phần thực thi có giới hạn. IREB phân biệt bản mẫu khám phá dùng để làm rõ hoặc xác nhận yêu cầu với các dạng bản mẫu có thể phát triển tiếp. Vì vậy, cần nói rõ bản mẫu dùng để học điều gì và có dự kiến được dùng làm nền triển khai hay không. [IREB — CPRE Glossary, Prototype và Exploratory prototype](https://cpre.ireb.org/en/downloads-and-resources/glossary)

Không suy từ vẻ ngoài hoàn thiện rằng tích hợp, dữ liệu, quyền, hiệu năng và xử lý lỗi đã có. Một bản mẫu có thể cho phép bấm qua nhưng chỉ hiển thị kết quả được chuẩn bị sẵn.

### 4.2. Chọn mức chi tiết theo câu hỏi

| Phương tiện | Phù hợp để học | Chưa tự chứng minh |
|---|---|---|
| Phác thảo hoặc bản mẫu dạng chữ | Thuật ngữ, thông tin, bước và phản hồi dự kiến | Hệ thống thực thi, quyền và dữ liệu thật |
| Chuỗi màn hình có tương tác mô phỏng | Người dùng tìm thông tin và đi qua nhiệm vụ thế nào | Quy tắc phía sau đã được xây dựng đúng |
| Mô phỏng quy trình hoặc quyết định | Điều kiện, bàn giao và nhánh ngoại lệ | Tích hợp thật và khả năng vận hành ở quy mô thực |
| Phần thực thi có giới hạn | Một giả thuyết kỹ thuật/hành vi cụ thể | Toàn bộ giải pháp sản xuất đã sẵn sàng |

Mức chi tiết cao hơn không luôn tốt hơn. Nó có thể làm người tham gia tập trung vào màu sắc hoặc tưởng quyết định thiết kế đã hoàn tất.

### 4.3. Gắn nhãn phần thật và phần mô phỏng

Trước phiên cần làm rõ:

- Dữ liệu là giả lập hay lấy từ nguồn đã được phép dùng.
- Quy tắc nào đã được cho, quy tắc nào đang đề xuất.
- Bước nào chạy thật, bước nào do người điều phối chuyển.
- Kết quả nào được chuẩn bị sẵn.
- Tình huống nào chưa được bản mẫu bao phủ.
- Phiên bản nào được dùng để ghi kết quả.

Không lấy thời gian bấm qua màn hình được chuẩn bị sẵn làm thời gian chờ nghiệp vụ. Không lấy một kết quả mô phỏng làm bằng chứng API hoặc cơ sở dữ liệu đã thực hiện hành vi đó.

## 5. Ví dụ chính: thẩm định quy trình phê duyệt chi phí

### 5.1. Dữ kiện nghiệp vụ được cho

Tình huống giả lập dùng các quy tắc:

1. Trước tiên kiểm tra số tiền là **số nguyên dương**.
2. Nếu tiền hợp lệ nhưng phiếu thiếu chứng từ, **trả lại để bổ sung trước khi chọn cấp duyệt**.
3. Với phiếu hợp lệ và đủ chứng từ:
   - Dưới **20.000.000 đồng:** **trưởng bộ phận** duyệt.
   - Từ **20.000.000 đồng**, bao gồm đúng ngưỡng: **giám đốc** duyệt.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

Dữ kiện chưa cung cấp danh mục chứng từ, nguồn xác nhận đầy đủ, chi tiết phê duyệt cuối, SLA, mục tiêu, lịch hiệu lực hay người có quyền đổi quy tắc. Những nội dung đó không được tự thêm như quy tắc đã xác nhận.

### 5.2. Mục tiêu của phiên minh họa

**Giả định bổ sung để luyện tập:** nhóm muốn xem cách trình bày trạng thái có giúp người nộp và vận hành hiểu bước tiếp theo không, đồng thời kiểm tra các bên có giữ đúng điều kiện chọn cấp.

Đây là câu hỏi cần thẩm định, không phải kết quả quan sát thật. Bài không có dữ liệu người dùng để kết luận thiết kế nào dễ dùng hơn.

Câu hỏi chính:

- Người nộp có nhận ra phiếu cần bổ sung trước khi được chọn cấp không?
- Vận hành có giữ kiểm tra tiền trước chứng từ không?
- Các bên có hiểu đúng trường hợp 20 triệu đồng không?
- Thông tin nào còn thiếu để vai trò tiếp theo thực hiện công việc?
- Những bằng chứng nào cần có để đo và đối soát?

### 5.3. Bộ ví dụ để trao đổi

| Mã giả lập | Tiền | Chứng từ | Kết quả theo dữ kiện | Câu hỏi thẩm định thêm |
|---|---:|---|---|---|
| EX01 | 19.999.999 đồng | Đầy đủ | Trưởng bộ phận | Người nhận có biết mình được giao việc nào không? |
| EX02 | 20.000.000 đồng | Đầy đủ | Giám đốc | Có ai hiểu “từ” thành “trên” không? |
| EX03 | 20.000.001 đồng | Đầy đủ | Giám đốc | Biểu diễn có giữ cùng đơn vị và ranh giới không? |
| EX04 | 20.000.000 đồng | Thiếu | Trả bổ sung trước chọn cấp | Người nộp có hiểu cần làm gì, còn thông tin nào cần nguồn xác nhận? |
| EX05 | 0 đồng | Đầy đủ | Không đạt kiểm tra tiền đầu tiên | Cách phản hồi cần được làm rõ thế nào? |
| EX06 | 1,5 đồng | Đầy đủ | Không phải số nguyên dương | Người tham gia có phân biệt dương với nguyên dương không? |

Với EX05/06, bài chỉ xác định không đạt điều kiện tiền. Thông báo cụ thể, cách lưu nháp hoặc thao tác sửa là nội dung thiết kế cần xác nhận, không phải kết quả đã cho.

### 5.4. Bản mẫu dạng chữ

**Bản mẫu P1 — giả lập để trao đổi, chưa phải giao diện được chấp thuận.**

```text
PHIẾU CHI PHÍ — DỮ LIỆU MÔ PHỎNG

Số tiền: 20.000.000 đồng

Kết quả kiểm tra trong tình huống:
- Tiền là số nguyên dương.
- Chứng từ: chưa đầy đủ theo dữ kiện của ví dụ.

Bước tiếp theo theo quy tắc:
Trả lại để bổ sung.

Cấp duyệt:
Chưa chọn.

Nguồn xác định chứng từ đầy đủ:
Chưa được cung cấp trong bài; cần làm rõ khi triển khai.
```

Bản mẫu cố ý tách “bước tiếp theo” và “cấp duyệt”. Người tham gia có thể góp ý cách trình bày; sự tách trường chỉ là phương án minh họa, không phải bắt buộc sản phẩm phải có hai vùng như vậy.

Câu hỏi trung lập:

- Anh/chị hiểu phiếu hiện ở tình trạng nào?
- Anh/chị sẽ làm gì tiếp theo và dựa vào thông tin nào?
- Thông tin nào còn thiếu để thực hiện công việc?
- Có nội dung nào khiến anh/chị tưởng phiếu đã tới cấp duyệt không?

Không hỏi “Anh/chị thấy ghi chưa chọn như vậy là rõ rồi đúng không?” vì câu hỏi dẫn người nhận tới nhận xét mong muốn.

### 5.5. Một bản mẫu gây hiểu sai

**Bản mẫu P0 — cố ý có lỗi để học cách phát hiện:**

```text
Số tiền: 20.000.000 đồng
Chứng từ: thiếu
Cấp xử lý: Giám đốc
Thông báo: Vui lòng bổ sung sau.
```

P0 đã chọn giám đốc khi thiếu chứng từ, trái trình tự được cho. Vẻ ngoài dễ hiểu không làm hành vi này phù hợp. Nếu người tham gia thích P0 vì “biết trước cấp”, cần làm rõ họ muốn thông tin tham khảo hay một phân công thực tế; đó là hai điều khác nhau.

Một đề nghị hiển thị dự kiến có thể được ghi để phân tích tiếp. Không tự đổi quy tắc hoặc thêm tính năng dự đoán vào yêu cầu đã chốt chỉ vì một người nêu ý tưởng.

### 5.6. Phiên bản đầy đủ chứng từ

Khi đổi dữ kiện sang “chứng từ đầy đủ”, P1 có thể mô phỏng:

```text
PHIẾU CHI PHÍ — DỮ LIỆU MÔ PHỎNG

Số tiền: 20.000.000 đồng
Tiền: số nguyên dương
Chứng từ: đã xác nhận đầy đủ trong dữ kiện ví dụ

Kết quả chọn cấp theo quy tắc:
Giám đốc.

Giới hạn:
Chọn cấp không đồng nghĩa đã phân công thực tế,
đã bắt đầu xử lý hoặc đã phê duyệt xong.
```

Những nhãn giới hạn dùng cho giảng dạy để tránh suy diễn. Sản phẩm thực tế cần cách trình bày phù hợp nhu cầu người dùng, không nhất thiết hiển thị toàn bộ giải thích phân tích.

Để kiểm tra quy tắc thay vì ghi nhớ màn hình, đổi tiếp sang 19.999.999 đồng đủ chứng từ hoặc 25 triệu thiếu chứng từ và nhờ người tham gia tự giải thích.

## 6. Kịch bản đầu cuối: nối các phần thành kết quả có nghĩa

### 6.1. Xác định đầu và cuối trước khi đi thử

“Đầu cuối” luôn cần một phạm vi. Một kịch bản từ nhập phiếu đến chọn cấp không tự bao phủ toàn bộ vòng đời phê duyệt đến quyết toán hoặc thanh toán.

Cần nêu:

- Sự kiện bắt đầu.
- Đối tượng được theo dõi xuyên luồng.
- Các vai trò và hệ thống liên quan trong phạm vi.
- Điều kiện tiên quyết và dữ liệu.
- Kết quả kết thúc cần quan sát.
- Các điểm bàn giao, nhánh ngoại lệ và bằng chứng.
- Những phần ngoài phạm vi hoặc chưa đủ dữ kiện.

Nếu mục tiêu là toàn bộ vòng đời đến phê duyệt cuối, dữ kiện hiện tại chưa đủ để kết luận kịch bản đã đầy đủ. Cần làm rõ hành vi của cấp duyệt, kết quả từ chối/chấp thuận và các bước tiếp theo theo nguồn thực tế.

### 6.2. Kịch bản xuyên vai trò trong phạm vi từ tiếp nhận đến phân công

**Kịch bản E01 — giả lập.** Đầu vào là phiếu 20.000.000 đồng, chứng từ được cho là đầy đủ. Điểm kết thúc dự kiến của phạm vi này là cấp đúng được chọn và có thể đối chiếu việc phân công thực tế nếu hệ thống có bằng chứng.

| Bước | Hoạt động hoặc câu hỏi | Kết quả/căn cứ | Điều chưa được tự suy ra |
|---|---|---|---|
| 1 | Tiếp nhận số tiền | 20 triệu là số nguyên dương | Chưa đủ để chọn cấp nếu chưa biết chứng từ |
| 2 | Kiểm tra tình trạng chứng từ | Dữ kiện ví dụ là đầy đủ | Chưa biết nguồn xác nhận thực tế |
| 3 | Chọn cấp | Giám đốc vì số tiền từ 20 triệu | Chưa phải người nhận đã bắt đầu |
| 4 | Xem việc tạo phân công | Cần kiểm chứng cấp nhận thực tế theo thiết kế | Không giả định chỉ hiển thị tên là đã giao |
| 5 | Đối chiếu bằng chứng | Hồ sơ, cấp được chọn, cấp giao lần đầu và sự kiện liên quan | Chưa biết dữ liệu nào hệ thống thật giữ được |

Bước 4/5 là câu hỏi thẩm định phụ thuộc, chưa phải kiến trúc đã được xác nhận. Có thể mô phỏng để trao đổi, nhưng phải ghi nguồn nào cần kiểm tra trước khi kết luận khả thi hoặc sẵn sàng.

Câu hỏi về giá trị: người nhận có đủ thông tin để xử lý phần việc không; có nơi nào người dùng phải hỏi lại hoặc tự suy đoán; việc bàn giao có đúng nhu cầu kiểm soát không?

### 6.3. Kịch bản dừng sớm đúng điều kiện

**Kịch bản E02 — giả lập:** tiền 20.000.000 đồng nhưng thiếu chứng từ.

- Kiểm tra tiền trước: đạt số nguyên dương.
- Xét chứng từ: thiếu.
- Kết quả trong phạm vi đã cho: trả bổ sung trước chọn cấp.
- Điểm cần quan sát: chưa xuất hiện kết quả chọn cấp hoặc phân công cấp duyệt trái quy tắc.
- Câu hỏi còn mở: nguồn xác định thiếu, cách chỉ dẫn bổ sung và cách tiếp nhận lại cần được làm rõ nếu muốn mô tả trọn chu kỳ.

Không tự thêm rằng khi nộp lại phải giữ mã cũ, tạo mã mới hoặc giữ nguyên thời gian chờ. Những quy tắc đó chưa được dữ kiện xác nhận.

Một kịch bản dừng ở trả bổ sung vẫn có kết quả hợp lệ trong phạm vi nhánh đang xét. Nó không thất bại chỉ vì chưa tới cấp duyệt.

### 6.4. Tìm lỗi tại ranh giới

Những lỗi dễ lộ khi nối đầu cuối:

- Bên trước nói “đã kiểm tra”, bên sau không biết đã kiểm tra gì.
- Màn hình hiển thị cấp nhưng không có công việc được giao.
- Sự kiện được gọi là “bắt đầu” thực chất chỉ là mở màn hình.
- Phiếu thiếu chứng từ bị đưa vào báo cáo chọn cấp đúng/sai như phiếu đủ điều kiện.
- Một bước mô phỏng được xem là tích hợp thật.
- Dữ liệu lịch sử chỉ giữ trạng thái cuối nên không tái dựng cấp đầu tiên.

Kịch bản có ích vì buộc từng điểm bàn giao phải có nghĩa, không chỉ từng màn hình trông hợp lý.

## 7. Điều phối phiên thẩm định để thu được bằng chứng

### 7.1. Chọn người theo câu hỏi và phần việc

Nên có người hiểu nhu cầu, người thực hiện công việc và người biết phụ thuộc liên quan. Không phải phiên nào cũng cần tất cả các vai trò, nhưng cần tránh chỉ mời người có thể chấp thuận tài liệu mà không trực tiếp biết công việc.

Trong ví dụ phê duyệt:

| Vai trò tham gia giả lập | Điều có thể giúp xác nhận |
|---|---|
| Người nộp | Có hiểu trạng thái và bước tiếp theo; thông tin nào cần để bổ sung |
| Vận hành | Thứ tự kiểm tra, bàn giao và trường hợp thiếu/sai có phù hợp công việc |
| Đại diện cấp duyệt | Đầu vào chuyển đến có đủ cho phần việc của mình |
| Kỹ thuật/tích hợp | Phần nào đang mô phỏng; nguồn dữ liệu và hành vi nào cần xác minh |
| Kiểm thử | Ví dụ có thể chuyển thành tiêu chí kiểm chứng như thế nào |
| Báo cáo | Sự kiện và phân nhóm có đủ để tính chỉ số đúng nghĩa |
| Người có thẩm quyền phù hợp | Nội dung nào được xác nhận hoặc cần quyết định theo cơ chế thực tế |

Bảng không gán thẩm quyền thực tế cho một chức danh. Người tham gia có thể hiểu và góp ý nhưng chưa chắc được quyền thay đổi quy tắc.

### 7.2. Giao nhiệm vụ trước khi giải thích đáp án

Một trình tự có thể là:

1. Nêu mục đích, phạm vi và giới hạn của bản mẫu.
2. Cung cấp dữ kiện cần thiết cho nhiệm vụ.
3. Để người tham gia tự diễn giải hoặc thao tác.
4. Ghi điều họ làm, nói, do dự hoặc cần hỗ trợ.
5. Hỏi lý do và thông tin họ cần.
6. Đối chiếu với quy tắc nguồn và nhu cầu.
7. Tổng hợp phát hiện, chưa vội chốt mọi đề nghị thành yêu cầu.

Nếu người điều phối chỉ dẫn từng bước, cần ghi mức hỗ trợ. “Hoàn thành sau khi được nhắc” không phải cùng loại bằng chứng với tự thực hiện.

### 7.3. Tách câu hỏi trung lập khỏi câu hỏi dẫn dắt

| Câu dễ dẫn dắt | Cách hỏi để học được nhiều hơn |
|---|---|
| “Màn hình này rõ rồi đúng không?” | “Anh/chị hiểu phiếu đang ở đâu và sẽ làm gì tiếp?” |
| “Anh/chị sẽ bấm bổ sung ở đây chứ?” | “Hãy thực hiện bước tiếp theo mà anh/chị cho là phù hợp.” |
| “Thiếu chứng từ thì chưa được chọn giám đốc, đúng không?” | “Với 25 triệu thiếu chứng từ, kết quả kế tiếp là gì và vì sao?” |
| “Cách mới chắc nhanh hơn?” | “Phần việc nào có thể giảm; phần nào có thể phát sinh?” |
| “Anh/chị đồng ý triển khai chứ?” | “Điều gì trong phương án còn cần xác minh trước quyết định?” |

Không nên tạo cảm giác người dùng đang thi để làm hài lòng BA. Mục tiêu là phát hiện chỗ yêu cầu hoặc cách biểu diễn chưa phục vụ công việc.

### 7.4. Tránh lấy sở thích thay bằng chứng nhu cầu

“Thích giao diện” là một ý kiến có thể ghi. Nó chưa chứng minh người dùng hiểu đúng, làm được việc hoặc quy trình tạo giá trị.

Ngược lại, một người làm đúng tác vụ có thể vẫn cần bổ sung thông tin để vận hành thật. Hỏi tiếp bối cảnh thay vì xem tác vụ hoàn tất là toàn bộ yêu cầu đã được xác nhận.

Bất đồng cũng có thể hữu ích: một người muốn xem trước cấp duyệt, người khác lo nó bị hiểu là đã phân công. Cần làm rõ nhu cầu thông tin và rủi ro diễn giải, rồi phân tích phương án theo nguồn và thẩm quyền.

## 8. Ghi bằng chứng và chuyển thành kết luận

### 8.1. Phân biệt bốn loại ghi nhận

| Loại | Ví dụ giả lập | Cách sử dụng |
|---|---|---|
| Quan sát | Người tham gia chọn giám đốc khi phiếu thiếu chứng từ | Tìm cách hiểu và nguyên nhân; đối chiếu quy tắc |
| Phát biểu | Người nộp nói không biết nguồn xác định thiếu gì | Ghi nhu cầu/câu hỏi và phạm vi người nói |
| Diễn giải của BA | Có thể cách đặt tên trường khiến họ nhầm dự kiến với phân công | Giả thuyết cần kiểm tra, chưa phải sự thật |
| Kết luận/đề xuất | Cần sửa biểu diễn và kiểm tra lại điều kiện trước chọn cấp | Gắn căn cứ, phần việc và giới hạn |

Bài không báo cáo quan sát người dùng thật. Các ví dụ trong bảng chỉ minh họa cách ghi bằng chứng.

### 8.2. Mẫu phiếu kết quả

- **Phiên và phiên bản:** mã bản mẫu, ví dụ hoặc kịch bản.
- **Câu hỏi cần thẩm định:** nhu cầu hoặc giả thuyết.
- **Vai trò và phạm vi:** người tham gia đại diện công việc nào.
- **Dữ kiện:** điều kiện và thông tin được cung cấp.
- **Hành vi/ý kiến:** ghi chính xác nội dung quan trọng, mức hỗ trợ nếu có.
- **Đối chiếu:** phù hợp hay khác nguồn quy tắc hoặc nhu cầu ở điểm nào.
- **Giới hạn:** phần mô phỏng, người chưa tham gia, dữ liệu chưa kiểm tra.
- **Phát hiện:** vấn đề, mức ảnh hưởng và nguồn cần xác nhận.
- **Xử lý:** sửa biểu diễn, làm rõ yêu cầu, đề nghị thay đổi hoặc bổ sung bằng chứng.
- **Theo dõi:** người phụ trách theo cơ chế thực tế và tình trạng.

Không ghi “người dùng đã đồng ý” nếu chỉ một người khen bản mẫu. Không suy cả nhóm có cùng hành vi từ một tình huống.

### 8.3. Phân loại phát hiện để tránh sửa sai chỗ

| Phát hiện | Hướng xử lý phù hợp |
|---|---|
| Quy tắc đã cho bị thể hiện sai | Sửa bản mẫu/tài liệu theo nguồn và kiểm tra lại |
| Thuật ngữ gây hiểu khác nhau | Làm rõ định nghĩa và biểu diễn |
| Thiếu dữ kiện để thực hiện phần việc | Ghi câu hỏi, tìm nguồn và cập nhật yêu cầu khi được xác nhận |
| Đề nghị thay quy tắc | Phân tích tác động, đưa qua cơ chế quyết định phù hợp |
| Phụ thuộc chưa được chứng minh | Bổ sung khảo sát/thử nghiệm có mục đích |
| Sở thích thiết kế | Ghi nhận và xem liên hệ với nhu cầu, không tự coi bắt buộc |
| Vấn đề ngoài phạm vi phiên | Ghi để chuyển đúng nơi; không tuyên bố đã giải quyết |

Ví dụ, P0 hiển thị giám đốc cho phiếu thiếu chứng từ là sai với nguồn đã cho. Có thể sửa để bảo toàn quy tắc. Nhưng “cho phép chọn cấp trước để người dùng biết sớm” là thay đổi hành vi hoặc nhu cầu thông tin mới; không được giải quyết chỉ bằng sửa một nhãn mà không phân tích.

### 8.4. Kiểm tra lại phần bị thay đổi

Sau sửa, dùng tình huống từng làm lộ vấn đề và một tình huống tương tự có thay dữ kiện. Ví dụ từ 20 triệu thiếu chứng từ sang 25 triệu thiếu chứng từ để xem điều kiện có được hiểu, thay vì chỉ nhớ đáp án.

Giữ phiên bản và phạm vi đã thẩm định. Bằng chứng của bản mẫu cũ không tự áp dụng cho một luồng mới đã đổi bước hoặc nghĩa dữ liệu.

Kết luận có thể là:

> Trong các tình huống đã kiểm tra, các bên áp dụng đúng điều kiện tiền, chứng từ và ngưỡng. Còn cần làm rõ nguồn xác nhận chứng từ và kiểm chứng dữ liệu phân công trước khi kết luận khả năng triển khai toàn bộ phạm vi.

Một kết luận có giới hạn hữu ích hơn nhãn “đã thẩm định toàn bộ” không có phạm vi.

## 9. Thẩm định yêu cầu đo lường bằng kịch bản

### 9.1. Tỷ lệ sai cấp lần đầu

Để phép đo có nghĩa trong ví dụ phê duyệt:

- **Mẫu số:** phiếu có tiền là số nguyên dương, chứng từ đã xác nhận đầy đủ và cấp thực tế được giao lần đầu đã xác minh.
- **Tử số:** các phiếu trong mẫu số có cấp giao lần đầu khác cấp đúng theo quy tắc.
- Giữ lỗi lần đầu dù sau đó chuyển đúng.
- Phiếu tiền không hợp lệ hoặc thiếu chứng từ nhưng đã chọn cấp được báo riêng là vi phạm điều kiện định tuyến.
- Mẫu số bằng 0 không phải tỷ lệ sai 0%.

Dùng ví dụ phiếu đúng 20 triệu đủ chứng từ bị giao trưởng bộ phận rồi sửa sang giám đốc. Nhờ người tham gia giải thích liệu lỗi lần đầu còn được tính không. Điều này thẩm định cách hiểu mục đích phát hiện sai ở lần giao đầu, không chỉ công thức chia.

### 9.2. Thời gian chờ

Trong bài, định nghĩa:

**Chờ hoàn tất = lúc người nhận lần đầu bắt đầu xử lý − lúc phân công lần đầu.**

Ba nhóm phải được phân biệt:

| Bằng chứng | Cách trình bày |
|---|---|
| Xác minh được cả hai mốc | Khoảng chờ đã hoàn tất |
| Xác nhận chưa bắt đầu tại thời điểm chốt | Tuổi chờ đang mở, nếu có mốc phân công |
| Chưa xác minh đã bắt đầu hay chưa | Chưa xác định; không gán 0, không tự xếp đang mở |

Nếu người nhận sai cấp bắt đầu, đó vẫn là mốc người nhận đầu tiên. Mốc đúng cấp bắt đầu sau khi chuyển lại phục vụ câu hỏi khác, cần định nghĩa khác.

Ví dụ giả lập: phân công đầu 09:00; sai cấp bắt đầu 09:04; phân công lại 09:10; đúng cấp bắt đầu 09:18. Chờ người nhận đầu là **4 phút**. Từ phân công đầu tới đúng cấp bắt đầu là **18 phút**; từ phân công lại tới đúng cấp bắt đầu là **8 phút**. Không thay ba phép đo cho nhau.

Phiên thẩm định nên hỏi phép đo nào phù hợp câu hỏi nghiệp vụ và các bên có cùng diễn giải không. Bài không cung cấp SLA, mục tiêu hay bằng chứng phê duyệt cuối; không suy đạt SLA hoặc đã duyệt xong.

### 9.3. Bản mẫu báo cáo chưa chứng minh nguồn dữ liệu

Một bảng mẫu có thể giúp người đọc kiểm tra cách hiểu các nhóm hoàn tất, đang mở và chưa xác định. Nó chưa chứng minh dữ liệu vận hành ghi được các mốc đó.

Cần nối câu hỏi với nguồn: mốc có tồn tại không, có đúng nghĩa không, có gắn với đúng hồ sơ/người nhận đầu không, có giữ lịch sử không? Nếu chưa biết, ghi giới hạn và việc cần xác minh.

Thời gian người dùng bấm qua prototype là dữ kiện về tương tác trong phiên. Nó không phải thời gian chờ của phiếu giữa các vai trò trong vận hành thật.

## 10. Các tình huống đầu cuối độc lập khác

### 10.1. Hoàn tiền: theo dõi kết quả nghiệp vụ qua lần gửi lặp

**Dữ kiện giả lập độc lập:**

- Đơn hàng: **900.000 đồng**.
- Hai khoản hoàn: **300.000** và **200.000 đồng**.
- Yêu cầu thứ hai được gửi trùng.

Kết quả đúng là tổng hoàn duy nhất **500.000 đồng**, số tiền còn lại **400.000 đồng**. Truyền lặp không tạo khoản hoàn thứ ba.

Kịch bản thẩm định nên nối từ yêu cầu nghiệp vụ tới kết quả đối soát:

| Tình huống | Điều cần quan sát/trao đổi |
|---|---|
| Ghi nhận khoản 300.000 | Kết quả gắn với khoản nghiệp vụ |
| Ghi nhận khoản 200.000 | Có hai khoản duy nhất, tổng 500.000 |
| Yêu cầu thứ hai gửi lại | Không tạo khoản thứ ba hoặc cộng thêm 200.000 |
| Đối chiếu đơn hàng | Còn 400.000 theo tổng hoàn duy nhất |

Dữ kiện chưa nêu cơ chế nhận diện trùng hay cấu trúc hệ thống. Có thể mô phỏng kết quả để thẩm định nhu cầu, nhưng phải làm rõ cơ chế và bằng chứng trước khi kết luận tích hợp đã thực hiện được.

Một màn hình hiển thị đúng 500.000 do người điều phối nhập sẵn chỉ chứng minh cách trình bày trong phiên, chưa chứng minh xử lý trùng.

### 10.2. API giao hàng: giữ điều chưa biết trong kịch bản

**Dữ kiện giả lập độc lập:** sự kiện có thể đến sai thứ tự, bị gửi trùng hoặc thất lạc; đối soát theo **mã vận đơn + mã sự kiện**.

Chọn kịch bản có một sự kiện truyền lặp, một sự kiện đến muộn và một dữ kiện chưa nhận được. Hỏi:

- Điều gì xác định được từ cặp mã?
- Điều gì chỉ phản ánh thứ tự nhận?
- Cần nguồn nào để xác minh sự kiện thiếu?
- Người dùng cần biết chênh lệch gì để xử lý công việc?
- Ai hoặc hệ thống nào tiếp nhận vấn đề theo ranh giới thực tế?

Không tự tạo thứ tự trạng thái hoặc thời hạn chờ. Cặp mã hỗ trợ nhận diện/đối soát, không tự chứng minh chuỗi đầy đủ hay dựng lại sự kiện thất lạc.

Nếu prototype luôn nhận đủ mọi sự kiện theo thứ tự đẹp, nó chưa giúp thẩm định nhu cầu đối soát mà dữ kiện bài đã đặt ra.

### 10.3. Hai bài toán lựa chọn riêng

**Fit-Gap** dùng **hai phương án CRM**. Có thể dùng cùng nhiệm vụ và dữ kiện để xem từng phương án đáp ứng nhu cầu, có Gap nào và cách xử lý Gap ảnh hưởng công việc thế nào. Nếu một bên chỉ trình diễn phần thuận lợi còn bên kia bị kiểm tra nhiều ngoại lệ, bằng chứng không cùng cơ sở.

**Lựa chọn nhà cung cấp** dùng **ba hồ sơ độc lập** với bài CRM. Bên chưa chứng minh đủ điều kiện phải bị loại **trước khi chấm điểm**. Một màn trình diễn hấp dẫn không bù việc chưa qua điều kiện bắt buộc.

Không có dữ kiện về sản phẩm thật hoặc nội dung điều kiện cụ thể trong bài. Cần giữ tình trạng “chưa xác minh” khi thiếu bằng chứng, đồng thời tách các bộ hồ sơ và kết quả.

## 11. Những sai lệch thường làm phiên thẩm định mất giá trị

| Sai lệch | Hệ quả | Cách xử lý |
|---|---|---|
| Dựng prototype trước khi có câu hỏi | Nhiều chi tiết nhưng không biết đã học được gì | Xác định nhu cầu, điều chưa chắc và bằng chứng |
| Chỉ dùng luồng thuận lợi | Bỏ điều kiện thiếu/sai, ranh giới và lỗi bàn giao | Chọn ví dụ theo điều kiện và rủi ro |
| Người điều phối làm thay | Không biết người tham gia tự hiểu và làm được không | Giao nhiệm vụ, ghi mức hỗ trợ |
| Dùng câu hỏi dẫn dắt | Thu sự đồng tình thay vì cách hiểu | Hỏi hành động và lý do bằng lời người tham gia |
| Xem thích giao diện là xác nhận nhu cầu | Không chứng minh công việc được hỗ trợ | Đối chiếu nhiệm vụ, kết quả và bối cảnh |
| Bản mẫu đẹp được xem là sẵn sàng | Bỏ qua dữ liệu, tích hợp, quyền và vận hành | Gắn nhãn phần mô phỏng và giới hạn |
| Gọi mọi màn hình liên tiếp là đầu cuối | Bỏ hệ thống/vai trò và kết quả thực tế | Nêu đầu, cuối, đối tượng và điểm bàn giao |
| Nhầm chọn cấp với phê duyệt xong | Kết luận vượt dữ kiện | Dùng đúng trạng thái và bằng chứng |
| Mô phỏng đủ dữ kiện rồi kết luận xử lý được thiếu | Chưa kiểm tra tình huống cốt lõi | Thêm kịch bản thiếu/trùng/muộn khi liên quan |
| Sửa quy tắc ngay để chiều phản hồi | Tạo thay đổi không có căn cứ | Tách làm rõ, đề xuất và quyết định |
| Chỉ giữ kết luận “đồng ý” | Mất nguồn, phạm vi và lý do | Lưu câu hỏi, phiên bản, quan sát và giới hạn |
| Đếm số người thích như tiêu chuẩn duy nhất | Bỏ nhu cầu khác nhau và điều kiện bắt buộc | Phân tích theo vai trò, bằng chứng và nguồn |

Thẩm định không cần mọi người thích mọi chi tiết. Nó cần làm rõ yêu cầu có giải quyết nhu cầu, giữ điều kiện và nối được công việc trong phạm vi hay chưa.

## 12. Bài tập tự thực hành

Các tình huống dưới đây là giả lập. Đề và phần tự đối chiếu được tách riêng; hãy nêu rõ giả định nếu cần suy luận ngoài dữ kiện.

### Bài 1. Chọn câu hỏi và phương tiện

Một nhóm muốn biết người nộp có hiểu rằng phiếu thiếu chứng từ phải bổ sung trước khi chọn cấp không. Chưa cần kiểm tra tích hợp thật.

Hãy chuẩn bị:

1. Một câu hỏi thẩm định.
2. Phương tiện đơn giản đủ dùng và lý do.
3. Một nhiệm vụ không dẫn dắt.
4. Bằng chứng cần ghi.
5. Hai kết luận không thể đưa ra chỉ từ phiên này.

### Bài 2. Bộ ví dụ cho quy tắc phê duyệt

Dữ kiện:

- Tiền phải là số nguyên dương, kiểm tra trước.
- Tiền hợp lệ nhưng thiếu chứng từ thì trả bổ sung trước chọn cấp.
- Phiếu hợp lệ, đủ chứng từ dưới 20 triệu tới trưởng bộ phận; từ 20 triệu tới giám đốc.

Một bộ ví dụ hiện chỉ có 10 triệu và 30 triệu, đều đủ chứng từ.

Hãy thêm ít nhất bốn ví dụ có mục đích khác nhau, nêu kết quả mong đợi và một câu hỏi về nhu cầu hoặc phần việc tiếp theo. Không tự đặt danh mục chứng từ.

### Bài 3. Phân tích phiên trình diễn

Trong một phiên giả lập:

- Bản mẫu có các màn hình liên kết, không có tích hợp thật.
- Với phiếu 20 triệu thiếu chứng từ, bản mẫu hiển thị giám đốc.
- Người tham gia nói “trông tiện”.
- Người điều phối giải thích rằng phiếu sẽ tự xử lý đúng ở phía sau, nhưng chưa có bằng chứng.
- Nhóm ghi kết luận “đã thẩm định toàn bộ quy trình, sẵn sàng triển khai”.

Hãy nêu:

1. Sai lệch với quy tắc nguồn.
2. Điều phát biểu “trông tiện” chứng minh và không chứng minh.
3. Những giới hạn của bản mẫu.
4. Việc cần làm tiếp.
5. Một kết luận phù hợp với bằng chứng hiện có.

### Bài 4. Phạm vi đầu cuối

Nhóm gọi một kịch bản “toàn bộ phê duyệt” nhưng chỉ mô tả: nhập tiền, kiểm tra chứng từ, chọn cấp. Chưa có dữ kiện về tạo công việc, bắt đầu xử lý, quyết định cuối hoặc trả kết quả.

Hãy:

- Đặt lại phạm vi đúng với nội dung hiện có.
- Nêu các điểm bàn giao cần làm rõ để đi xa hơn.
- Giải thích vì sao chọn giám đốc chưa chứng minh giám đốc đã nhận và duyệt.
- Nêu cách dùng kịch bản hiện tại mà không kết luận quá rộng.

### Bài 5. Bản mẫu báo cáo

Dữ liệu giả lập dùng đúng định nghĩa sai cấp lần đầu và chờ trong bài:

- Có 4 phiếu tiền nguyên dương, đủ chứng từ đã xác nhận, cấp giao đầu tiên thực tế đã xác minh.
- Một phiếu trong nhóm bị giao sai lần đầu, sau đó chuyển đúng.
- Một phiếu khác thiếu chứng từ nhưng đã chọn cấp.
- Trong nhóm 4 phiếu, hai phiếu có chờ hoàn tất 4 và 8 phút; một phiếu xác nhận chưa bắt đầu với tuổi chờ 25 phút tại thời điểm chốt; một phiếu chưa xác minh tình trạng bắt đầu.

Yêu cầu:

1. Tính và giải thích tỷ lệ sai cấp lần đầu.
2. Tính trung bình chờ cho riêng nhóm hoàn tất.
3. Nêu các nhóm phải trình bày riêng.
4. Nêu ba điều bảng mẫu chưa chứng minh về hệ thống hoặc giá trị.
5. Đặt một câu hỏi trung lập cho người đọc bảng.

### Bài 6. Các tình huống độc lập

**A. Hoàn tiền:** đơn hàng 900.000 đồng, hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai truyền lặp. Prototype hiển thị tổng 500.000 do người điều phối nhập sẵn.

**B. Giao hàng:** có sai thứ tự, trùng hoặc thiếu; đối soát theo mã vận đơn + mã sự kiện. Demo chỉ có chuỗi đầy đủ và theo thứ tự.

**C. Lựa chọn:** Fit-Gap có hai CRM; lựa chọn nhà cung cấp có ba hồ sơ độc lập. Một nhà cung cấp chưa chứng minh đủ điều kiện nhưng có demo được đánh giá cao.

Với từng ca, nêu điều đã biết, điều chưa chứng minh và việc cần bổ sung. Không trộn dữ kiện giữa các ca.

## 13. Gợi ý tự đối chiếu

### Bài 1

Câu hỏi có thể là:

> Sau khi xem tình trạng phiếu thiếu chứng từ, người nộp có hiểu đúng bước tiếp theo và việc chưa được chọn cấp không?

Một bản mẫu dạng chữ hoặc phác thảo cùng tình huống có thể đủ vì câu hỏi tập trung vào cách hiểu. Nhiệm vụ: “Hãy cho biết phiếu đang ở đâu và anh/chị sẽ làm gì tiếp theo.”

Ghi diễn giải, hành động, thông tin người tham gia tìm và mức hỗ trợ. Chưa thể kết luận tích hợp hoạt động, giảm thời gian chờ, mọi người dùng đều hiểu hoặc hệ thống sẵn sàng triển khai. Có thể kết luận trong phạm vi cách hiểu đã quan sát, với phiên bản và giới hạn rõ.

### Bài 2

Ví dụ phù hợp:

| Dữ kiện | Kết quả theo nguồn | Mục đích |
|---|---|---|
| 19.999.999 đồng, đủ chứng từ | Trưởng bộ phận | Ngay dưới ngưỡng |
| 20.000.000 đồng, đủ chứng từ | Giám đốc | Đúng ngưỡng |
| 20.000.001 đồng, đủ chứng từ | Giám đốc | Ngay trên ngưỡng |
| 20.000.000 đồng, thiếu chứng từ | Trả bổ sung trước chọn cấp | Điều kiện tiên quyết |
| 0 đồng, đủ chứng từ | Không đạt kiểm tra tiền đầu tiên | Không dương |
| 1,5 đồng, đủ chứng từ | Không đạt số nguyên dương | Không nguyên |

Câu hỏi về nhu cầu có thể là: “Sau kết quả này, thông tin nào còn cần để anh/chị thực hiện công việc?” Không tự coi câu trả lời là yêu cầu đã chốt; cần phân tích và xác nhận theo phạm vi.

### Bài 3

Bản mẫu chọn giám đốc khi thiếu chứng từ trái điều kiện trả bổ sung trước chọn cấp. “Trông tiện” là ý kiến về cách trình bày hoặc cảm nhận, chưa chứng minh đúng quy tắc, đáp ứng công việc hay sẵn sàng.

Bản mẫu không có tích hợp thật; lời khẳng định phía sau sẽ đúng chưa có bằng chứng. Cần sửa biểu diễn theo nguồn, kiểm tra lại bằng tình huống, làm rõ nhu cầu thông tin của người tham gia và ghi phụ thuộc cần xác minh.

Kết luận phù hợp:

> Phiên đã phát hiện bản mẫu không giữ điều kiện chứng từ và có một ý kiến tích cực về sự tiện lợi. Chưa đủ căn cứ xác nhận yêu cầu được thể hiện đúng hoặc quy trình sẵn sàng triển khai; cần cập nhật và thẩm định lại phạm vi bị ảnh hưởng.

### Bài 4

Phạm vi hiện có là **từ nhập dữ kiện đến kết quả chọn cấp**, không phải toàn bộ vòng đời phê duyệt. Cần làm rõ nguồn chứng từ, tạo phân công, thông tin cho người nhận, bằng chứng bắt đầu, quyết định cuối và trả kết quả nếu muốn bao phủ phạm vi rộng hơn.

Kết quả chọn cấp là một đầu ra logic. Nhận công việc, bắt đầu xử lý và phê duyệt cuối là các sự kiện/trạng thái khác, cần bằng chứng riêng.

Kịch bản vẫn có ích để thẩm định điều kiện và ranh giới trong phạm vi đã nêu. Chỉ cần ghi rõ giới hạn và câu hỏi mở thay vì bỏ hoàn toàn hoặc gọi quá rộng.

### Bài 5

- Tỷ lệ sai cấp lần đầu: **1/4 × 100% = 25%**.
- Sửa đúng sau đó không xóa lỗi ban đầu.
- Phiếu thiếu chứng từ đã chọn cấp là vi phạm điều kiện định tuyến, báo riêng.
- Trung bình chờ hoàn tất: **(4 + 8)/2 = 6 phút**.
- Báo riêng một phiếu đang mở có tuổi chờ 25 phút và một phiếu chưa xác định.
- Không gán 0 cho phiếu chưa xác minh, không gộp tuổi chờ mở vào trung bình hoàn tất.

Bảng mẫu chưa chứng minh dữ liệu hệ thống thật có đủ mốc, chưa chứng minh giảm chờ và chưa chứng minh đạt SLA hoặc phê duyệt xong. Bài không cho SLA.

Câu hỏi trung lập: “Anh/chị hiểu con số 6 phút mô tả nhóm nào; còn những phiếu nào chưa thể kết luận?” Câu hỏi kiểm tra cách diễn giải mà không gợi sẵn câu trả lời.

### Bài 6

**A. Hoàn tiền:** kết quả nghiệp vụ đúng là 500.000 hoàn duy nhất, còn 400.000 đồng. Nhập sẵn đúng số chỉ giúp thẩm định cách hiểu hoặc trình bày, chưa chứng minh hệ thống nhận biết trùng. Cần làm rõ cơ chế và kiểm chứng lần truyền lại không tạo khoản thứ ba; không tự đặt khóa kỹ thuật.

**B. Giao hàng:** demo chưa chạm tình huống dữ kiện cốt lõi. Cần thêm sự kiện trùng, muộn và chưa nhận, đối soát bằng cặp mã đã cho và làm rõ quy tắc trạng thái/nguồn xác minh thiếu. Không tự kết luận nhận cuối là nghiệp vụ cuối hoặc dữ liệu đầy đủ.

**C. Lựa chọn:** giữ đúng hai CRM cho Fit-Gap, ba hồ sơ độc lập cho nhà cung cấp. Bên chưa chứng minh đủ điều kiện phải loại trước chấm; demo tốt không bù. Cần bằng chứng điều kiện và đánh giá riêng từng bộ, không lấy điểm demo để hợp thức hóa việc vào vòng chấm.

## 14. Bảng kiểm trước, trong và sau phiên

### Trước phiên

- Câu hỏi thẩm định gắn với nhu cầu và điều chưa chắc.
- Phạm vi, phiên bản và nguồn quy tắc được nhận diện.
- Ví dụ có đủ dữ kiện và có tình huống ngoài luồng thuận lợi.
- Bản mẫu ghi rõ phần mô phỏng, giới hạn và mục đích.
- Kịch bản có đầu, cuối, vai trò, đối tượng và điểm bàn giao.
- Người tham gia phù hợp phần việc và kiến thức cần xác nhận.
- Nhiệm vụ không dẫn sẵn cách giải.
- Bằng chứng dự kiến tương xứng câu hỏi.

### Trong phiên

- Quan sát trước khi hướng dẫn quá nhiều.
- Ghi hỗ trợ, do dự, cách hiểu và thông tin còn thiếu.
- Hỏi lý do, nhu cầu và hệ quả cho phần việc tiếp theo.
- Phân biệt ý kiến, hành vi, giả thuyết và căn cứ.
- Không biến sở thích thành quyết định.
- Không sửa quy tắc có thẩm quyền chỉ để kết thúc bất đồng.
- Không lấy phần mô phỏng làm bằng chứng tích hợp hoặc thời gian vận hành.

### Sau phiên

- Kết luận nêu phạm vi, phiên bản, bằng chứng và giới hạn.
- Phát hiện được chuyển thành câu hỏi, sửa biểu diễn hoặc đề nghị thay đổi đúng loại.
- Liên kết yêu cầu, ví dụ, prototype và kịch bản được giữ.
- Phần sửa quan trọng được kiểm tra lại bằng tình huống phù hợp.
- Còn thiếu dữ liệu hoặc thẩm quyền thì phản ánh rõ.
- Tiêu chí nghiệm thu và phép đo được cập nhật khi có căn cứ.
- Không tuyên bố sẵn sàng triển khai từ bằng chứng chưa đủ.

Ví dụ làm rõ điều kiện, prototype giúp các bên thử cách làm, còn kịch bản nối những phần riêng thành công việc có kết quả. Khi dùng cùng nhau với câu hỏi rõ và giới hạn trung thực, chúng giúp BA phát hiện yêu cầu cần sửa trước khi sự hiểu nhầm trở thành hành vi vận hành.

## Tài liệu tham khảo

- [IIBA — The Business Analysis Standard, Validate Requirements and Designs](https://www.iiba.org/globalassets/business-analysis-resources/the-business-analysis-standard/files/the-business-analysis-standard.pdf#page=48): cơ sở về sự phù hợp của yêu cầu với nhu cầu và giá trị.
- [IREB — CPRE Online Glossary](https://cpre.ireb.org/en/downloads-and-resources/glossary): tham chiếu thuật ngữ về prototype, bản mẫu khám phá và kịch bản.

Các ví dụ, bản mẫu dạng chữ và kết quả minh họa trong bài là giả lập, không phải nghiên cứu người dùng đã thực hiện hay thông tin ban hành của một tổ chức.
