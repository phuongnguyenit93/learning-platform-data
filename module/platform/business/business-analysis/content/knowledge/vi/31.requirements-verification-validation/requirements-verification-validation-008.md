# Xử lý mâu thuẫn, câu hỏi mở và phát hiện còn thiếu

## 1. Mục tiêu: biến điều chưa rõ thành công việc có thể giải quyết

Trong buổi xem xét yêu cầu, BA nghe “đủ chứng từ mới chọn cấp”, lập trình viên chỉ thấy trường có tệp, còn mô hình lại tạo tác vụ duyệt trước khi kiểm tra. Nếu ghi chung “cần xác nhận chứng từ”, nhóm chưa biết điều gì đang mâu thuẫn, nguồn nào cần tìm và phần nào không được tiếp tục bằng giả định.

Bài này hướng dẫn xử lý các điểm không khớp, câu hỏi chưa có câu trả lời và yêu cầu/điều kiện bị bỏ sót. Mục đích là giữ nguồn, dữ kiện, quyết định và bằng chứng nhất quán trong suốt việc sửa đổi. Không cần biến mỗi câu hỏi thành một cuộc họp hoặc cổng phê duyệt; cần chọn đúng việc tiếp theo trong quyền đã có.

Sau bài này, bạn có thể:

- phân biệt mâu thuẫn, thiếu thông tin, giả định, thiếu yêu cầu và lỗi thực thi;
- mô tả một phát hiện bằng vị trí, điều kiện, nguồn, ví dụ và ảnh hưởng;
- kiểm tra phiên bản/phạm vi để tránh giải quyết một mâu thuẫn chỉ có vẻ ngoài;
- tìm đúng người cung cấp thông tin và người quyết định khi cần;
- quản lý câu hỏi mở bằng người nhận, phụ thuộc và điều kiện xem lại;
- tìm phần còn thiếu theo hành trình, dữ liệu, trạng thái, trách nhiệm và bằng chứng;
- kiểm tra lại bản sửa và giữ lịch sử thay vì chỉ đóng bình luận;
- đọc dữ liệu chờ/sai cấp có log thiếu mà không đoán kết quả.

**Quy ước:** các mã, bản nháp, vai trò phân công, tình huống xử lý và số liệu bổ sung trong bài đều là **giả lập hoặc đề xuất học tập**. Bài không ghi nhận một bộ yêu cầu đã được rà soát hoặc kiểm thử thật. Dữ kiện bắt buộc của luồng phiếu nằm ở mục 4. Các ca hoàn tiền, CRM, nhà cung cấp và API là độc lập, không ghép số liệu hay hồ sơ.

## 2. Phân loại để chọn đúng cách xử lý

### 2.1. Các loại phát hiện khác nhau

| Loại | Dấu hiệu | Ví dụ giả lập | Hướng xử lý đầu tiên |
|---|---|---|---|
| Mâu thuẫn | hai phát biểu không thể cùng đúng dưới cùng điều kiện/phạm vi/hiệu lực | văn bản đúng 20 triệu chọn giám đốc, bảng chọn trưởng bộ phận | chốt điều kiện và đối chiếu nguồn, sửa phần không phù hợp |
| Mơ hồ | một phát biểu có nhiều cách hiểu | “đến 20 triệu”, “có chứng từ”, “xử lý nhanh” | dùng ví dụ phân biệt, định nghĩa thuật ngữ và tiêu chí |
| Câu hỏi mở | chưa có thông tin hoặc quyết định cần thiết | ai xác minh, lỗi nguồn giữ hồ sơ ở đâu? | chỉ rõ câu hỏi, người/nguồn, ảnh hưởng và bằng chứng cần |
| Giả định | điều đang được coi là đúng nhưng chưa có căn cứ đủ | có tệp nghĩa đã xác minh đủ | giữ nhãn, kiểm tra trước khi dựa vào; không biến thành chuẩn ngầm |
| Thiếu yêu cầu/điều kiện | một nghĩa vụ hoặc hành vi cần cho phạm vi chưa được mô tả | không có đường bổ sung/gửi lại hoặc không giữ mốc đo bắt buộc | xác nhận nhu cầu/nguồn và bổ sung liên kết/phạm vi phù hợp |
| Lỗi thực thi so với chuẩn | actual khác expected có căn cứ | API chọn trưởng bộ phận cho 20000000/FULL | giữ bằng chứng, xác định nguyên nhân/phần ảnh hưởng và xử lý lỗi |
| Khuyến nghị | cách cải thiện chưa được chứng minh là nghĩa vụ bắt buộc | thêm bộ lọc dashboard nâng cao | xét giá trị, rủi ro, công sức và quyền ưu tiên |

Một phát hiện có thể chứa nhiều phần. “Có tệp được coi đủ” vừa là giả định về dữ kiện vừa có thể mâu thuẫn quy tắc khi thực tế thiếu tài liệu. Tách các việc cần làm nhưng giữ liên kết nguyên nhân/ảnh hưởng. Đừng ép tất cả thành “yêu cầu mới” để lùi lỗi đã rõ, hoặc gọi mọi ý tưởng mới là lỗi của bản hiện tại.

### 2.2. Kiểm tra mâu thuẫn có thật không

Trước khi phân xử, đặt hai phát biểu cạnh nhau cùng các thuộc tính:

```text
đối tượng / phiên bản / trạng thái
phạm vi người dùng, đơn vị, kênh, loại hồ sơ
điều kiện dữ kiện và thời điểm/hiệu lực
hành động hoặc kết quả đang nói tới
nguồn, người sở hữu và căn cứ
```

Các trường hợp cần phân biệt:

- “Chưa chọn cấp” khác “chưa chọn cá nhân”: một bên nói về cấp, bên kia nói về người nhận việc.
- Cấp đúng theo dữ kiện trước khác cấp đúng sau khi số tiền đã thay đổi hợp lệ; cần lịch sử thay vì gọi mọi đổi cấp là lỗi.
- Quy trình hiện tại khác phương án tương lai: cần nhãn/phạm vi và quyết định, không gộp thành một bản đang áp dụng.
- Hai phiên bản hợp đồng khác nhau có thể đều được dùng ở hai kênh; cần xem chúng có giữ cùng ý nghĩa nghiệp vụ và khả năng cùng tồn tại không.

Nếu khác phạm vi/hiệu lực giải thích được khác biệt, cập nhật cách trình bày và ánh xạ để người dùng không áp nhầm. Không chỉ xóa một bên. Nếu cùng điều kiện vẫn cho kết quả khác, giữ phát hiện mâu thuẫn và tìm căn cứ xử lý.

### 2.3. Bản mới hơn và chức danh cao hơn không tự là nguồn đúng

Xem nguồn có quyền, hiệu lực và phạm vi nào; nó thực sự quy định điều gì; có bị thay thế hay chỉ đang đề xuất không. Ngày sửa file chưa chứng minh chính sách mới có hiệu lực. Một người hiểu kỹ thuật có thể xác nhận hợp đồng, chưa tự có quyền đổi thẩm quyền nghiệp vụ.

Cũng không mặc định mọi khác biệt cần đưa lên cấp cao. Khi chuẩn đã rõ và việc sửa nằm trong quyền duy trì, thực hiện sửa/kiểm tra phù hợp. Nếu nguồn thiếu/mâu thuẫn hoặc cần đổi chính sách ngoài quyền, tìm đúng người có trách nhiệm và giữ phần chưa được quyết định.

IIBA mô tả việc xác nhận thông tin đã khai thác nhằm giữ tính chính xác, nhất quán và hiểu biết chung, tránh sai sót, bỏ sót hoặc mơ hồ. Bài dùng nguyên tắc đối chiếu này để xử lý phát hiện có căn cứ, không coi đồng thuận miệng là thay thế cho nguồn. Xem [IIBA — Confirm Elicitation Results](https://www.iiba.org/contentassets/4630faa7d92e46e2a4beda5314d393a5/task-card-confirm-elicitation-results.pdf).

## 3. Nhật ký phát hiện và câu hỏi mở

### 3.1. Thông tin tối thiểu cho một mục

Mẫu **đề xuất**:

```text
issueId, loại và trạng thái:
đối tượng/vị trí/phiên bản/phạm vi:
phát biểu A và B hoặc thông tin đang thiếu:
nguồn, ví dụ, expected/actual nếu có và bằng chứng:
điều đã biết / giả định / điều chưa rõ:
ảnh hưởng nếu để nguyên, phần công việc phụ thuộc:
câu hỏi cần trả lời hoặc lựa chọn cần quyết định:
người theo dõi, người cung cấp thông tin, người quyết định nếu cần:
hành động, phụ thuộc và điểm xem lại:
kết luận/lý do/nguồn, bản sửa và liên kết bị ảnh hưởng:
bằng chứng kiểm tra lại và giới hạn khi đóng:
```

Một dòng “chứng từ cần làm rõ — BA” chưa đủ. Cần nói rõ có tệp có chứng minh đủ danh mục không, nguồn nào đang dùng, ảnh hưởng tới chọn cấp và ai có thông tin/quyền xác nhận. Nếu chưa có tên người hoặc hạn thực tế, ghi vai trò/câu hỏi cần xác định; không tự tạo tên/ngày như dữ kiện.

### 3.2. Bốn trách nhiệm có thể khác nhau

| Trách nhiệm | Việc phải làm |
|---|---|
| Theo dõi | giữ trạng thái, đầu mối, liên kết và nhắc đúng điểm xem lại |
| Cung cấp/xác nhận thông tin | đưa nguồn/bằng chứng trong lĩnh vực và phạm vi của mình |
| Quyết định | chọn cách xử lý/chính sách/phạm vi trong quyền khi có đánh đổi cần quyết định |
| Sửa và kiểm tra lại | cập nhật nội dung/thực thi được giao rồi đối chiếu kết quả theo tiêu chí |

Một người có thể giữ nhiều trách nhiệm; vẫn cần biết họ đang làm phần nào. QA không tự tạo chính sách, BA không tự có quyền đổi ngưỡng, còn người xây không dùng hành vi hiện tại làm chuẩn chỉ vì code đã chạy như vậy.

### 3.3. Trạng thái không được che nghĩa còn thiếu

Một luồng trạng thái **đề xuất**:

```text
Mới ghi → Đang phân tích
        → Chờ nguồn/quyết định cụ thể
        → Đã có hướng xử lý
        → Đang sửa
        → Đã sửa, chờ kiểm tra
        → Đã kiểm tra theo tiêu chí/phạm vi
```

Có thể thêm “trùng”, “không phải lỗi”, “hoãn”, “không chọn” với lý do và liên kết. Hoãn không có nghĩa nghĩa vụ bắt buộc đã đạt. “Đã trả lời” chưa có nghĩa các yêu cầu/mô hình/ca đã cập nhật; “đã sửa” chưa có nghĩa đã kiểm tra lại.

Một câu hỏi ngoài phạm vi có thể chuyển sang đầu mối khác với người nhận và giới hạn rõ; chưa được đóng chỉ vì đã gửi đi mà không ai nhận trách nhiệm. Nếu liên kết với một mục trùng, giữ nguồn/vị trí mới và thông tin người chịu tác động, không làm mất bằng chứng.

## 4. Tình huống phiếu và các điểm cần xử lý

### 4.1. Quy tắc bắt buộc của bài

Dùng đúng dữ kiện giả lập được giao:

1. Trước tiên kiểm tra số tiền là số nguyên dương theo đơn vị đồng.
2. Tiền hợp lệ nhưng thiếu chứng từ thì trả lại bổ sung trước khi chọn cấp.
3. Với phiếu hợp lệ và đủ chứng từ: trưởng bộ phận duyệt dưới `20000000` đồng, giám đốc duyệt từ `20000000` đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Đúng 20 triệu thuộc giám đốc. Không làm tròn phần lẻ để đi tiếp. Chọn cấp khác chọn cá nhân, phê duyệt xong hoặc thanh toán.

Trong bài FULL nghĩa đã xác minh đủ theo danh mục áp dụng, không chỉ có tệp; MISSING nghĩa thiếu. UNKNOWN/rỗng/lỗi nguồn chưa được nguồn gốc mô tả đầy đủ; bài **đề xuất** giữ để xác minh, chưa chọn cấp và cần xác nhận cách cụ thể trước áp dụng thật.

### 4.2. Gói bản nháp giả lập để phân tích

Các mã chỉ phục vụ bài học; những phát biểu sai dưới đây **không phải chuẩn được chấp nhận**:

| ID | Nội dung đang thấy | Dấu hiệu ban đầu |
|---|---|---|
| I01 | đoạn văn đòi nguyên dương; ánh xạ API làm tròn phần lẻ | mâu thuẫn với điều kiện tiền |
| I02 | văn bản ghi dưới/từ 20 triệu; ca expected đúng 20 triệu là trưởng bộ phận | expected trái nguồn |
| I03 | từ điển FULL là đã xác minh; nguồn chỉ trả hasAttachment và adapter coi true là FULL | giả định về nghĩa và khoảng trống nguồn |
| I04 | giao diện báo bổ sung; mô hình vẫn tạo việc giám đốc cho phiếu thiếu | mâu thuẫn hành động, cần phân biệt thiết kế/actual |
| I05 | không có mô tả khi nguồn chứng từ lỗi hoặc UNKNOWN | thiếu thông tin/nhánh cần xác nhận |
| I06 | trường beginTime không rõ là bắt đầu xử lý hay phê duyệt xong | mơ hồ mốc đo |
| I07 | tài liệu ghi “người duyệt đúng” nhưng không có ánh xạ cấp sang người nhận | thiếu nghĩa vận hành, cần nguồn phân công/quyền |
| I08 | API có thể gửi lại; chưa có định danh/lịch sử lần nhận hoặc tác vụ | thiếu điều kiện tích hợp cần làm rõ theo phạm vi |

Giả lập phạm vi là một loại phiếu tại A, có biểu mẫu và API. Chưa có dữ kiện chứng minh actual nào đang chạy trên một hệ thống thật. Không gọi I04 là lỗi đã tạo tác vụ thực nếu mới đọc mô hình; cần giữ tầng bằng chứng.

### 4.3. Nhiệm vụ trước khi đọc hướng dẫn xử lý

Dùng I01–I08 để lập nhật ký ngắn: nêu phần đã biết/chưa rõ, nguồn, loại phát hiện, ví dụ, ảnh hưởng, người theo vai trò, hành động và điều kiện đóng. Chọn phần có thể sửa theo chuẩn đã rõ và phần cần thông tin/quyết định. Phần tiếp theo đưa hướng xử lý; bài tập mở rộng và tự đối chiếu được tách ở mục 11–12.
## 5. Xử lý một phát hiện theo ảnh hưởng và căn cứ

### 5.1. Chốt điều kiện, giữ bằng chứng rồi xác định bước tiếp

Một vòng xử lý **đề xuất**:

```text
Ghi đúng bản/vị trí và phát biểu
→ kiểm tra phạm vi, hiệu lực, thuật ngữ
→ đối chiếu nguồn và ví dụ phân biệt
→ xác định ảnh hưởng/phần bị chặn
→ phân công nguồn/thông tin/quyết định cần
→ chọn hướng xử lý trong quyền
→ cập nhật các phần liên quan
→ kiểm tra lại, ghi kết luận và giới hạn
```

Nếu có actual sai đang gây tác động, chuyển người có trách nhiệm phản ứng/đối soát theo cơ chế đã có đồng thời giữ phát hiện; không đợi hoàn thành mọi phân tích tài liệu. Nếu chỉ có bản nháp, sửa và kiểm tra thiết kế tương ứng, chưa tự báo một sự cố đã xảy ra.

### 5.2. Ưu tiên theo điều bị ảnh hưởng, không theo số bình luận

Xem các yếu tố có căn cứ:

- có vi phạm quy tắc bắt buộc hoặc tạo hành động sai không;
- có đang ảnh hưởng công việc thật, dữ liệu hoặc bên ngoài không;
- bao nhiêu phần phụ thuộc câu trả lời, mức khó khôi phục ra sao;
- điều chưa rõ có làm nhóm không biết chuẩn hoặc không thể đo/đối soát không;
- phần nào độc lập có thể tiếp tục và phần nào chưa được dùng;
- tính thời gian có nguồn nào và ai có trách nhiệm xử lý.

Không tự đặt mọi câu hỏi thành mức khẩn cao hoặc mọi vấn đề chưa có actual thành thấp. Ví dụ I03 chưa có bằng chứng tạo sai thực tế nhưng có thể chặn việc dùng nguồn FULL cho toàn luồng. Một lỗi màu biểu tượng có thể để sau nếu không ảnh hưởng hành động và mục đích hiện tại; cần lý do, không chỉ sở thích.

Một phát hiện về nguyên dương/chứng từ/cấp không được nhiều bình luận khác đã đóng bù lại. Nếu chưa đủ thời gian, thu hẹp phần dùng hoặc tiếp tục phần độc lập phù hợp, chưa mở phần vi phạm để “lấy phản hồi”.

### 5.3. Viết một câu hỏi có khả năng được trả lời

Thay vì “làm rõ chứng từ”, đề xuất viết:

> “Đối với loại phiếu/kênh đang xét, trường nào chứng minh đã xác minh đủ danh mục, ai chịu trách nhiệm cập nhật và có dấu vết/phiên bản nào? Với hồ sơ có tệp nhưng chưa kiểm tra, nguồn trả gì và bước tiếp theo được phép là gì?”

Câu hỏi có bối cảnh, thuật ngữ, ví dụ phân biệt và quyết định bị ảnh hưởng. Gửi đúng nguồn cần, cùng phần tài liệu/hợp đồng liên quan; không yêu cầu chuyên gia xác nhận cả hệ thống khi họ chỉ giữ một dữ kiện.

“Cần trước khi dùng dữ kiện đó để chọn cấp” là điều kiện phụ thuộc. Mốc trả lời cụ thể cần dựa kế hoạch/thỏa thuận thực. Nếu chưa có, ghi người theo dõi/điểm xem lại phù hợp, không tự tạo một SLA số ngày cho mọi câu hỏi.

### 5.4. Khi chưa có câu trả lời

Ghi đã hỏi nguồn nào, thiếu gì, điều gì còn mở và phần bị ảnh hưởng. Có thể chọn một việc học nhỏ, kiểm tra mẫu dữ liệu/hợp đồng, quan sát công việc hoặc thử tích hợp để thu đúng bằng chứng. Không tiếp tục hỏi chung chung khi cách trả lời cần quan sát hoặc thực hiện.

Không dùng giá trị mặc định chưa xác nhận để lấp UNKNOWN. Với ví dụ chứng từ, giữ phần phụ thuộc chưa chọn cấp theo đề xuất trong khi làm rõ cách xử lý, không giả coi FULL. Có thể làm phần kiểm tra tiền/biên trên dữ liệu thử đủ nghĩa hoặc các việc độc lập trong phạm vi phù hợp.

Nếu cần một biện pháp tạm, phải có phạm vi, trách nhiệm, điều kiện, dữ liệu đo và quyền tương ứng. “Nhân viên sẽ xử lý tay” chưa đủ nếu chưa có người/công suất/ghi vết. Một phương án tạm không được tự bỏ quy tắc thiếu chứng từ trước cấp của bài.

## 6. Giải quyết mâu thuẫn bằng nguồn, ví dụ và quyết định đúng phần

### 6.1. Điều phối tranh luận về nội dung

Một cách trao đổi **đề xuất**:

1. Đọc lại hai cách hiểu với cùng điều kiện, không quy lỗi cho người nêu.
2. Cho mỗi bên nêu nguồn/bằng chứng và giới hạn của mình.
3. Dùng trường hợp phân biệt để dự đoán kết quả của từng cách hiểu.
4. Đối chiếu chuẩn đã có hoặc xác định phần thực sự cần quyết định.
5. Nêu lựa chọn/ảnh hưởng nếu chưa có phương án đáp ứng.
6. Ghi kết luận, nguồn/quyền, phần còn mở và công việc cập nhật.

Người điều phối có thể là BA hoặc vai trò được giao. Không có nghĩa họ quyết định mọi nội dung. Tránh dùng số người đồng ý để thay nguồn quy tắc, chức danh để thay bằng chứng hoặc code hiện tại để thay expected.

### 6.2. Khi chuẩn đã rõ: sửa sai lệch

Với I01, không có hai chính sách ngang nhau cần biểu quyết: nguồn yêu cầu nguyên dương, làm tròn tiền lẻ để đi tiếp trái nguồn. Sửa ánh xạ/đặc tả liên quan, giữ ca `12500000.50/FULL → không hợp lệ tiền, chưa cấp`. Nếu actual thật đã thực hiện làm tròn, cần xác minh phạm vi ảnh hưởng và xử lý tương ứng; chưa được tự kết luận từ mô tả.

Với I02, đúng `20000000/FULL` thuộc giám đốc. Sửa ca expected theo nguồn, đối chiếu văn bản/bảng/mô hình và kiểm tra thực thi liên quan. Không ghi lại kết quả trưởng bộ phận thành chuẩn để giữ test xanh. Giữ phiên bản ca/lần chạy cũ với lý do, chưa đổi nhãn như thể chúng thuộc chuẩn mới.

Nếu quy trình cho phép người được giao sửa diễn đạt/ca trong phạm vi chuẩn rõ, họ làm và kiểm tra phù hợp; không cần người dùng xin một yêu cầu mới chỉ để có hành vi đúng. Nếu đề nghị thật sự muốn đổi ngưỡng, đó là thay chính sách cần nguồn/quyền tương ứng; bài chưa cung cấp quyền đổi.

### 6.3. Khi thiếu chuẩn: xác nhận nghĩa hoặc chọn phương án

Với I03, từ điển FULL đã nói đã xác minh đủ nhưng hợp đồng nguồn chưa chứng minh dữ kiện đó. Nêu rõ phần đã biết và chưa biết, xem các ứng viên **đề xuất**:

- nguồn bổ sung/trả một kết quả xác minh đủ nghĩa, có trách nhiệm và hành vi lỗi;
- bước người xác minh phù hợp ghi trạng thái theo danh mục, có công suất/quyền/ghi vết;
- tiếp tục cơ chế hiện có hoặc thu hẹp phần mở rộng nếu có luồng có trách nhiệm cho hồ sơ còn lại;
- thu thêm bằng chứng để chọn một trong các hướng.

Không tự coi phải xây cả nguồn mới và bước thủ công. Người quyết định phương án trong quyền xem kết quả, công sức, rủi ro, phụ thuộc và khả năng vận hành. Việc chọn phương án không tự chứng minh nguồn/luồng đã được kiểm tra đạt.

I05 cần trạng thái lỗi/chưa rõ và đường giữ/chuyển hồ sơ được người có trách nhiệm xác nhận. Bài đề xuất chưa chọn cấp trong nhánh này, nhưng không tự quy định mã lỗi, thời gian chờ hoặc người cụ thể khi chưa có dữ kiện. Một quyết định có điều kiện phải nói bước nào được phép và điều kiện nào còn cần trước dùng.

### 6.4. Một đoạn xử lý giả lập

> **Lập trình viên:** Nếu không phải MISSING thì tôi cho vào FULL để luồng không bị dừng.
>
> **QA:** Với nguồn lỗi hoặc chưa có kết quả, quy tắc đó cũng sẽ chọn cấp. Chúng ta chưa có bằng chứng đã đủ chứng từ.
>
> **BA:** Tách hai điểm: FULL có nghĩa đã xác minh đủ là phần có căn cứ; cách xử lý UNKNOWN/lỗi nguồn còn mở. Ghi I05, người giữ nghiệp vụ và bên nguồn xác nhận nhánh này. Chưa dùng nhánh mặc định để chọn cấp thật.
>
> **Vận hành:** Nếu giữ hồ sơ cần biết ai nhận, nhìn trạng thái ở đâu và cách tránh người dùng tạo phiếu khác.
>
> **BA:** Ghi thêm trách nhiệm/định danh và liên kết tới ca, hợp đồng, hướng dẫn. Phần nào đã rõ và độc lập tiếp tục theo kế hoạch; câu trả lời cần quay lại toàn bộ phần dùng trạng thái này.

Không có lựa chọn được chấp nhận hay kiểm thử thật trong lời thoại. Nó minh họa cách giữ vấn đề có người nhận, thay vì dùng giá trị mặc định để làm số câu hỏi mở giảm về 0.

### 6.5. Nhiều bên hoặc nhiều nguồn có quyền khác nhau

Một bên có quyền về quy tắc, bên khác giữ hợp đồng nguồn, bên khác chịu trách nhiệm vận hành. Cần các kết luận tương thích cho phần dùng chung; không để một câu “đồng ý” của một bên bị hiểu là cam kết mọi phần.

Nếu nguồn chính sách mâu thuẫn về hiệu lực/phạm vi, ghi các nguồn và chuyển đúng người có trách nhiệm giải quyết. Không tự chọn tài liệu mới nhất chỉ theo ngày lưu. Nếu chưa có quyền quyết định, giữ trạng thái chờ quyết định có đầu mối, không dùng im lặng như chấp thuận. Với việc đã được ủy quyền rõ, tiếp tục trong giới hạn đó thay vì chuyển lên cấp cao không cần thiết.

## 7. Tìm yêu cầu hoặc điều kiện còn thiếu

### 7.1. Không chỉ chờ bình luận xuất hiện

Một bộ tài liệu có thể nhất quán vì mọi phần đều bỏ cùng một nhánh. Để tìm khoảng trống, đi theo nhu cầu, luồng và các trạng thái có ý nghĩa:

| Góc nhìn | Câu hỏi tìm phần thiếu trong bài phiếu |
|---|---|
| Nguồn/mục tiêu | cả nguyên dương, chứng từ trước cấp, biên và hai phép đo đã được chuyển đủ chưa? |
| Dữ kiện | tiền sai/lẻ/thiếu, đủ/thiếu/chưa rõ, lỗi nguồn được biểu diễn và xử lý ra sao? |
| Trình tự | có đường nào chọn cấp trước đủ; gửi lại có đánh giá theo dữ kiện mới không? |
| Vai trò/quyền | ai xác minh, ai nhận cấp, ai nhận lỗi/chưa rõ, phạm vi quyền nào? |
| Định danh/lịch sử | cùng hồ sơ, lần nộp, yêu cầu gửi lại và dữ kiện thay đổi có nối được không? |
| Kênh/hệ thống | biểu mẫu và API có giữ cùng nghĩa/hành vi, ranh giới trách nhiệm rõ không? |
| Thời gian/trạng thái | còn mở khác thiếu log thế nào; mốc bắt đầu và kết thúc có nghĩa gì? |
| Đo và đối soát | cấp lần đầu, mốc, nguồn thực/tác vụ và số chưa biết có đủ để kiểm tra lại không? |
| Vòng đời/chuyển tiếp | hồ sơ cũ/mới/đang bổ sung/đã kết thúc dùng bản nào và ai chịu trách nhiệm? |
| Sử dụng | người dùng biết việc tiếp theo, có đường hỗ trợ và ngoại lệ vận hành không? |

Chỉ tạo nội dung cần cho phạm vi/mục tiêu. Danh sách trên không bắt mọi dự án xây đủ mọi cơ chế tự động hoặc mọi kênh. Một bước thủ công có thể phù hợp nếu trách nhiệm/công suất/quyền/ghi vết được xác nhận. Cần giải thích vì sao một mục không liên quan hoặc được giữ, thay vì coi mọi ô trống là cần thêm tính năng.

### 7.2. Dùng cặp ví dụ và chuỗi trạng thái

Cặp `20000000/FULL → giám đốc` và `20000000/MISSING → bổ sung, chưa cấp` giúp phát hiện một mô tả chỉ xét tiền. Cặp `19999999/FULL` và `20000000/FULL` làm rõ biên. Ca `-100/MISSING` nhắc tiền phải được xử lý trước; tiền lẻ không được làm tròn.

Một chuỗi bổ sung giả lập: hồ sơ 12000000 thiếu chứng từ, trả bổ sung; sau đó gửi lại thành 20000000 đã xác minh đủ. Cần kiểm tra tiền trước, chứng từ sau, rồi chọn giám đốc theo dữ kiện/bản áp dụng. Cần nguồn quyết định về định danh/lần nộp/phiên bản và giữ lịch sử. Lần đầu chưa có cấp không được báo là sai cấp chỉ vì lần sau có giám đốc.

Nếu lần đầu 20000000/FULL chọn trưởng bộ phận rồi sửa giám đốc trên cùng dữ kiện/quy tắc, đó là sai đầu không bị xóa. Chuỗi trạng thái giúp phân biệt thay đổi hợp lệ và lỗi mà một bảng chỉ giữ trạng thái cuối không làm được.

### 7.3. Phần thiếu có thể là liên kết hoặc bằng chứng

Một yêu cầu có thể đã được mô tả nhưng thiếu link tới nguồn/ca. Một ca có thể đúng nhưng thiếu thông tin bản dựng hoặc nguồn actual. Đừng tự viết lại toàn bộ yêu cầu hoặc tạo test trùng trước khi kiểm tra danh mục và nghĩa quan hệ.

Ngược lại, có ID nguồn/test trong mọi ô không bảo đảm đủ nghĩa. Một ca đúng biên nhưng expected sai hoặc một ca hàm không quan sát tác vụ chưa chứng minh toàn luồng. Ghi loại khoảng trống chính xác để việc tiếp theo sửa đúng chỗ.

NASA nêu việc giữ nguồn, truy vết và tính nhất quán giữa các yêu cầu/mô tả liên quan khi quản lý thay đổi. Bài tham khảo nguyên tắc theo dấu ảnh hưởng; không áp các hội đồng hoặc giai đoạn NASA cho nhóm nội bộ. Xem [NASA — Requirements Management](https://www.nasa.gov/reference/6-2-requirements-management/).
## 8. Cập nhật nhất quán và đóng phát hiện có bằng chứng

### 8.1. Một câu trả lời có thể làm đổi nhiều phần

Sau khi làm rõ I03/I05, cần xem các nơi định nghĩa hoặc dùng trạng thái chứng từ:

- nguồn/quyết định và từ điển FULL/MISSING/UNKNOWN;
- yêu cầu tiếp nhận, chọn cấp và xử lý dữ kiện lỗi/chưa rõ;
- BPMN/luồng xác minh, bổ sung, bàn giao và giữ hồ sơ;
- bảng quyết định/DMN, đặc biệt điều kiện gọi và ánh xạ đầu vào;
- hợp đồng API, mã kết quả, lỗi, định danh và gửi lại;
- mô hình dữ liệu/lịch sử và ánh xạ người nhận việc;
- ca, expected, dữ liệu chuẩn và bằng chứng thực thi;
- mốc/tập đo, log, truy vấn, báo cáo và cách đối soát;
- hướng dẫn, hỗ trợ, chuyển tiếp hồ sơ đang mở và bản sao liên quan.

Danh sách là gợi ý truy ảnh hưởng, không yêu cầu sửa mọi tài liệu nếu nội dung không đổi. Với từng ứng viên, ghi cần sửa/thêm/thay thế, giữ nguyên có căn cứ hoặc chưa rõ. Có thể chỉ sửa một liên kết, nhưng phải biết nó giữ đúng nghĩa gì.

Mô hình nhỏ chỉ chọn cấp cho phiếu đủ điều kiện có thể giữ nguyên ngưỡng. Phần kiểm tra/ánh xạ trước nó vẫn phải được làm rõ và kiểm chứng. Không xem thứ tự dòng trên bảng là bằng chứng toàn hệ thống đã giữ thứ tự nghiệp vụ.

### 8.2. Kết quả xử lý minh họa cho I01–I08

Bảng sau là **hướng xử lý đề xuất**, chưa báo các việc đã hoàn tất:

| Mục | Hướng xử lý | Điều kiện để kết luận phần việc đủ |
|---|---|---|
| I01 | bỏ làm tròn để hợp thức tiền; giữ nguyên dương trước | nguồn/hợp đồng/ca và ánh xạ nhất quán; nếu có actual, ca tiền lẻ/âm/0 và tác động không đi cấp được kiểm tra |
| I02 | expected đúng biên là giám đốc | văn bản/bảng/ca khớp nguồn, bản cũ có lịch sử; kiểm tra thực thi phù hợp nếu thuộc nhiệm vụ |
| I03 | xác minh nguồn/trách nhiệm, chọn cơ chế có kết quả đủ nghĩa | có hợp đồng/nguồn/danh mục hoặc bước xác minh phù hợp; các nơi dùng FULL được cập nhật và kiểm tra |
| I04 | bỏ đường tạo việc duyệt khi thiếu chứng từ | luồng/kết quả/tác vụ thiết kế nhất quán; nếu đánh giá sản phẩm cần actual qua kênh trong phạm vi |
| I05 | xác nhận nhánh chưa rõ/lỗi và người nhận | có quyết định/chuẩn đủ rõ, hướng dẫn/hợp đồng/ca tương ứng; chưa dùng giá trị mặc định không có căn cứ |
| I06 | định nghĩa beginTime và các mốc riêng | nghiệp vụ/dữ liệu/kỹ thuật thống nhất nghĩa/nguồn, ca tính và khả năng đối soát; không tự đổi tên rồi coi log thật đúng |
| I07 | xác nhận cấp, vai trò và cá nhân theo phạm vi quyền | nguồn phân công, người nhận/hỗ trợ và ca/tác vụ đúng; cấp đúng chưa tự là người đúng |
| I08 | làm rõ ý định gửi lại, định danh, trạng thái và lịch sử | hợp đồng và ca gửi lại không tạo tác động trùng theo thiết kế; người vận hành biết đối soát/ngoại lệ |

Một finding có thể đóng phần phân tích sau khi đã giao một công việc thực hiện liên kết, nếu quy ước nêu rõ giới hạn. Nhưng không được dùng việc chuyển ticket để nói hành vi sản phẩm đã sửa. Tên trạng thái cần cho người đọc phân biệt “đã có câu trả lời”, “đã cập nhật” và “đã kiểm chứng”.

### 8.3. Kiểm tra lại bản sửa và phạm vi liên quan

Người được giao kiểm tra lại cần:

1. Đọc bản sửa đúng ID/phiên bản và so với nguồn/kết luận xử lý.
2. Xác nhận chỗ mâu thuẫn hoặc thiếu đã được giải quyết, không chỉ đổi vài từ.
3. Xem mô hình/ca/hợp đồng/báo cáo có còn dùng nghĩa cũ không.
4. Kiểm tra bằng chứng thực thi nếu finding yêu cầu kết luận sản phẩm, giữ expected riêng với actual.
5. Ghi phần đạt theo tiêu chí, phần chưa rõ và công việc mới nếu bản sửa tạo vấn đề khác.

Ví dụ I02 được sửa expected đúng không tự làm API chọn đúng. Một test xanh theo expected sai trước đó phải giữ như dữ liệu lịch sử; chạy lại theo chuẩn đúng trên bản phù hợp mới cho bằng chứng mới. Bằng chứng thành phần không tự mở rộng thành bằng chứng mọi kênh/tác vụ.

Với bất đồng bộ, cần khóa hồ sơ/lần nhận, nơi quan sát và điều kiện/thời hạn đối soát theo hợp đồng. Không thấy ngay chưa chứng minh không tạo về sau. Lỗi công cụ hoặc lần chạy chưa hoàn tất phải ghi lỗi/bị chặn/chưa đủ kết luận theo quy ước, không tự coi nghiệp vụ đã chặn đúng.

### 8.4. Trường hợp không sửa hoặc hoãn

Có thể kết luận một phát hiện không phải lỗi sau khi đối chiếu đúng phạm vi/hiệu lực. Giữ lý do và ví dụ để tránh lặp tranh luận. Nếu trùng, nối với mục chính và giữ các vị trí/nguồn bổ sung.

Khuyến nghị có thể hoãn theo giá trị và kế hoạch. Một câu hỏi hoặc lỗi bắt buộc còn mở phải nêu phần chưa được sử dụng/giới hạn và người chịu trách nhiệm. Không dùng hoãn để chấp nhận ngầm sai nguyên dương, bỏ chứng từ hoặc sai cấp. Khi có thể thu hẹp phần mở mà vẫn giữ hành trình đúng, ghi phạm vi và luồng chịu trách nhiệm phần còn lại.

Một quyết định không sửa cũng cần quyền tương ứng nếu nó chọn một đánh đổi thuộc quản trị. Nó không tạo ra một sự thật mới về nguồn/dữ kiện. Trong bài không có quyền đổi ngưỡng hoặc cho phép hành vi trái quy tắc để đóng danh sách.

### 8.5. Hiệu lực và hồ sơ đang mở

Khi cập nhật yêu cầu/giải pháp, xác định bản áp dụng cho hồ sơ mới, đang xác minh, trả bổ sung, chờ cấp, đang xử lý và đã kết thúc. Mốc chọn bản có thể dựa vào lần nhận, lần gửi lại hoặc mốc khác được xác nhận; không tự dùng bản mới nhất cho mọi hồ sơ.

Giữ lịch sử dữ kiện, cấp lần đầu, thời điểm, tác vụ và lý do chuyển. Không đặt timestamp thiếu thành ngày triển khai hoặc xóa lịch sử cũ để khớp bản sửa. Nếu khôi phục từ nguồn đáng tin, ghi nguồn/cách khôi phục; nếu không, báo chưa rõ.

Chạy lại chỉ để so sánh khác chạy lại tạo hành động. Việc thực thi lại cần quyền, định danh và đối soát phù hợp để không tạo tác vụ hai lần. Quay lại mã/cấu hình trước không tự thu hồi thông báo/tác vụ/dữ liệu đã tạo; khi có tác động thật, người có trách nhiệm cần xác định phần ảnh hưởng và cách khắc phục trong quyền. Không tự xóa dữ liệu hoặc dừng mọi phần không liên quan.

## 9. Đọc phát hiện về số đo và dữ liệu thiếu

### 9.1. Câu hỏi mốc chờ cần được trả lời bằng nghĩa nghiệp vụ

Với I06, tên beginTime không đủ để suy đó là bắt đầu xử lý. Cần hỏi hành động nào tạo mốc, ai/hệ thống nào ghi, theo múi giờ nào, nó có được cập nhật sau không và có thể đối chiếu một hồ sơ cụ thể không.

Định nghĩa **đề xuất** cho hàng đợi cấp duyệt:

```text
Chờ đã kết thúc = bắt đầu xử lý tại cấp duyệt − vào hàng đợi cấp duyệt
Tuổi mở tại báo cáo = mốc báo cáo − vào hàng đợi cấp duyệt
```

Mốc vào hàng đợi cấp duyệt ở sau tiền/chứng từ đạt. Bắt đầu xử lý khác phê duyệt xong. Chờ tiếp nhận/xác minh/bổ sung cần chỉ số/mốc riêng nếu muốn đo. Chi tiết này cần chủ sở hữu xác nhận trước áp dụng, không tự có toàn bộ chuẩn chỉ từ yêu cầu “đo chờ”.

Ví dụ **giả lập độc lập**, cùng ngày/múi giờ:

| Ca | Dữ kiện | Kết quả đề xuất |
|---|---|---|
| W1 | vào hàng đợi 08:00, bắt đầu xử lý 08:30 | chờ đã kết thúc 30 phút |
| W2 | vào 08:10, được xác nhận còn chờ tại 11:00 | tuổi mở 170 phút; chưa có chờ đã kết thúc |
| W3 | thiếu mốc bắt đầu và chưa rõ trạng thái | cần xác minh; chưa tự coi mở hoặc chờ 0 |

W2 phản bác cách điền 0 cho ca chưa bắt đầu; W3 phản bác cách suy thiếu mốc chắc còn chờ. Không trộn 170 với 30 như cùng một đại lượng. Cần báo số đã bắt đầu, còn mở, chưa rõ, phạm vi thời gian và nguồn dữ liệu.

Đóng I06 cần định nghĩa, ánh xạ trường/sự kiện, dữ liệu mẫu và ca/truy vấn nhất quán. Tính tay đúng trên bảng này chưa chứng minh log thật đã giữ đúng mốc; nếu finding đòi kết luận sản phẩm, cần bằng chứng thực tương ứng.

### 9.2. Sai cấp lần đầu không được xóa bởi lần sửa sau

Định nghĩa **đề xuất**:

```text
Tỷ lệ sai cấp lần đầu =
  phiếu tiền hợp lệ, đủ chứng từ chọn sai cấp ngay lần đầu
  / phiếu tiền hợp lệ, đủ chứng từ đã định tuyến lần đầu × 100%
```

Sửa cấp sau không xóa sai đầu. Đổi dữ kiện hợp lệ cần lịch sử để phân biệt. Phiếu sai tiền/thiếu chứng từ vẫn chọn cấp là vi phạm tiếp nhận riêng phải báo nếu có, dù ngoài mẫu số đủ điều kiện này. Mẫu số 0 là chưa có dữ liệu phù hợp, không tự là 0%.

Ví dụ **hoàn toàn giả lập** có 60 phiếu duy nhất tại lần tiếp nhận đang xét: 6 sai tiền được chặn, 14 tiền hợp lệ thiếu chứng từ trả bổ sung, 40 hợp lệ đủ chứng từ. Trong 40 có 38 log cấp lần đầu: 37 đúng và 1 sai; 2 phiếu thiếu log chưa biết cấp thực.

```text
Sai cấp quan sát được = 1/38 × 100% ≈ 2.63%
Bao phủ log cấp lần đầu = 38/40 × 100% = 95%
Tỷ lệ sai cấp toàn 40 = chưa xác định từ dữ liệu này
```

Không dùng 1/40 như hai phiếu thiếu log chắc đúng, không chia lỗi này cho tổng 60. 95% là kết quả phép tính, không phải ngưỡng chấp nhận. Một ca sai và hai log thiếu tạo các việc khác nhau: xác minh nguyên nhân/phần ảnh hưởng của ca sai, đối soát cấp thực và cơ chế ghi của log thiếu. Chưa được đoán hai phiếu đó sai hoặc đúng chỉ để hoàn tất báo cáo.

Các ca chặn đúng không bù vi phạm bắt buộc. Không xem tỷ lệ thấp là quyền chấp nhận sai cấp hoặc tự động mở phạm vi. Nguồn, actual, phiên bản và tác vụ giúp chọn việc cần sửa; một bảng quyết định riêng lẻ PASS chưa giải quyết kết quả sai ở toàn luồng.

### 9.3. Theo dõi công việc mở mà không biến số lượng thành mục tiêu giả

Có thể theo dõi **đề xuất** theo loại phát hiện, người nhận, đoạn chờ, phụ thuộc và phần công việc bị chặn. Phân biệt chưa có nguồn, chưa có quyết định, đang sửa và chờ kiểm tra lại. Một câu hỏi đã được trả lời nhưng chưa cập nhật ca không được coi mọi nghĩa vụ đã xong.

Ít câu hỏi mở có thể do nhóm hiểu rõ hơn hoặc do giả định bị che. Nhiều phát hiện mới có thể là tín hiệu review đang làm lộ điều cần thiết. Không dùng mục tiêu “đóng hết trong ngày” để khuyến khích điền mặc định hay gộp mọi vấn đề thành không phải lỗi. Tác động/tiêu chí cần quyết định có căn cứ, không lấy số bình luận làm đánh giá cá nhân.

Muốn nói cách xử lý giúp giảm chờ/lỗi, cần đường cơ sở/đối chứng phù hợp, định nghĩa nhất quán và xem loại việc, lưu lượng, nhân sự, hỗ trợ cùng yếu tố khác. Trước khi đủ, báo điều đã quan sát và giới hạn, chưa khẳng định nguyên nhân hoặc suy rộng mọi đơn vị/kênh.

## 10. Áp dụng trong các ca độc lập

Những ca dưới đây độc lập với luồng phiếu và với nhau. Các phát biểu/cách xử lý bổ sung là **giả lập**. Không có hành động hoàn tiền, chọn sản phẩm hoặc nhà cung cấp thật.

### 10.1. Hoàn tiền: mâu thuẫn giữa lần nhận và ý định

Đơn hàng `900000` đồng có hai lần hoàn `300000` và `200000`; yêu cầu thứ hai gửi trùng. Kết quả mong đợi là tổng hoàn `500000`, còn `400000`; không tạo lần hoàn thứ ba.

Nếu đặc tả ghi “mỗi lần nhận ghi một khoản hoàn”, nó trái ý định trong dữ kiện. Giữ ca gửi lại để phản bác diễn giải đó, làm rõ mã/nội dung/phạm vi nhận diện/kết quả đã ghi. Cùng số tiền chưa đủ nhận diện trùng; cùng mã khác nội dung cần hành vi được xác nhận.

Nếu chỉ thiếu thông tin nguồn giao dịch, đó là câu hỏi bằng chứng; không tự kết luận đã hoàn trùng hoặc không trùng từ màn hình. Đóng phần thực thi cần kết quả/giao dịch/số dư và chỉ một lần ghi tiền cho ý định lặp. Không hoãn bảo vệ đó khi mở kênh có gửi lại; tra cứu/cảnh báo nâng cao có thể xem sau nếu vận hành tối thiểu phù hợp. Ví dụ không thực hiện hoàn tiền thật.

### 10.2. Fit-Gap: khác phiên bản, tiêu chí hoặc nhu cầu?

Bài Fit-Gap so sánh **hai phương án CRM**, đặt tên giả lập CRM-A/CRM-B. Nếu hai người nói “đáp ứng” và “không đáp ứng”, hỏi cùng nhu cầu/tiêu chí, dữ liệu, cấu hình và phiên bản hay chưa. Một bên có thể nói có màn hình, bên kia nói hoàn thành được hành trình; cần chuẩn đủ nghĩa trước đối chiếu.

Nếu cùng điều kiện vẫn khác kết luận, ghi bằng chứng và phần gap/chưa chứng minh; không biểu quyết thay kiểm chứng. Nếu nhu cầu thay đổi, giữ nguồn/hiệu lực và xem lại cả hai phương án tương ứng, không sửa chuẩn riêng cho bên được ưa thích. Chưa có dữ liệu đáp ứng/chi phí thì chưa chọn bên thắng, một hành trình chưa chứng minh toàn bộ CRM.

### 10.3. Nhà cung cấp: thiếu bằng chứng khác không có khả năng mãi mãi

Có **ba hồ sơ riêng, độc lập với Fit-Gap**. Bên chưa chứng minh đủ điều kiện phải bị loại trước chấm. Giả lập NCC-1/NCC-3 đã chứng minh đủ, NCC-2 chưa chứng minh một điều kiện.

Phát biểu “cho NCC-2 điểm 0 rồi giá bù” mâu thuẫn quy tắc lọc trước chấm. Ở lần xét này, chỉ NCC-1/NCC-3 vào tập chấm; chưa có điểm/trọng số nên chưa xếp hai bên đó. Thiếu bằng chứng chưa chứng minh nhà cung cấp mãi mãi không thể đáp ứng; giữ kết luận đúng phạm vi và thời điểm.

Nếu được phép bổ sung/xét lại, ghi câu hỏi/bằng chứng/người xác nhận và lần xét mới, không viết đè lịch sử. Thay điều kiện đủ cần nguồn/quyền tương ứng; không sửa ngầm chuẩn để đóng vấn đề đang thiếu bằng chứng.

### 10.4. API giao hàng: chưa đến, trùng và xung đột dữ liệu

Đối soát sự kiện sai thứ tự, trùng hoặc thất lạc theo mã vận đơn và mã sự kiện. Giả lập nguồn xác nhận thứ tự nghiệp vụ `E1 → E2 → E3` cho `WB001`, đích nhận `E1, E3, E3, E2`.

Có bốn lần nhận, ba khóa duy nhất `(mã vận đơn, mã sự kiện)`; E3 trùng, E2 muộn. Chưa thấy E2 sau E3 ngay chưa đủ gọi mất; cần tập kỳ vọng từ nguồn và thời hạn đối soát đã thỏa thuận. Sau chuỗi E2 đã đến. Mã sự kiện rỗng trong bản nhận là lỗi dữ liệu khác một sự kiện không đến.

Nếu cùng khóa nhưng nội dung khác, ghi xung đột theo hợp đồng và người xử lý; không tự chọn bản nhận sau là đúng. Không suy thứ tự nghiệp vụ từ tên mã hoặc mạng nhận, không cập nhật lùi chỉ vì E2 cũ đến sau. Có thể giữ lịch sử bốn lần nhận để điều tra đồng thời chỉ một tác động cho cùng sự kiện theo thiết kế được xác nhận.

Câu hỏi còn mở cần nối tới ngữ nghĩa, hợp đồng, trạng thái/tác động, ca và đối soát. Một chuỗi mong đợi được tính đúng trên giấy chưa chứng minh mọi nguồn hoặc actual không tạo tác động lặp.
## 11. Bài tập thực hành

Làm các đề trước khi đọc phần tự đối chiếu ở mục 12. Các quan sát/bản nháp bổ sung là giả lập. Không có yêu cầu sửa hệ thống, phát lại tác vụ hoặc thực hiện giao dịch thật.

### Bài 1 — Phân biệt mâu thuẫn và điều chưa rõ

Dùng I01–I08 ở mục 4.2. Với mỗi mục, ghi:

- điều đã có căn cứ và điều chưa rõ;
- loại phát hiện, có thể nhiều phần nếu giải thích;
- một ví dụ hoặc câu hỏi phân biệt cách hiểu;
- ảnh hưởng nếu để nguyên, phần chưa được dùng bằng giả định;
- vai trò theo dõi/cung cấp thông tin/quyết định/sửa/kiểm tra lại;
- bằng chứng đóng và các đối tượng liên quan cần cập nhật.

Nêu vì sao I02 không cần biểu quyết một ngưỡng mới, còn I05 chưa được tự điền một mã lỗi/thời hạn như dữ kiện đã có. Phân biệt mô hình tạo việc sai với actual đã tạo việc thật.

### Bài 2 — Kiểm tra mâu thuẫn có thật

Xét ba cặp độc lập **giả lập**:

1. Văn bản nói “phiếu chưa chọn cấp”, một hướng dẫn nói “phiếu đã chọn cấp nhưng chưa chỉ định cá nhân”. Các bên đang xem cùng một lần tiếp nhận thiếu chứng từ.
2. P01 ban đầu 12000000/FULL chọn trưởng bộ phận; ở lần đánh giá mới, tiền được thay đổi hợp lệ thành 20000000/FULL và chọn giám đốc. Quy tắc không đổi.
3. Một mô hình draft đề xuất dịch vụ xác minh; quy trình đang áp dụng vẫn dùng người xác minh. Hai bản chưa ghi rõ trạng thái/phạm vi và người đọc tưởng cùng đang có hiệu lực.

Với từng cặp, nêu điều kiện cần kiểm tra, loại khác biệt và việc cập nhật để tránh áp nhầm. Viết thêm một ca sai cấp trên cùng dữ kiện làm phản ví dụ cho câu “cấp hiện tại đúng thì lần đầu đúng”.

### Bài 3 — Câu hỏi mở có người nhận

Nguồn chỉ trả hasAttachment, adapter coi mọi trạng thái không phải MISSING là FULL. Nghiệp vụ yêu cầu đủ nghĩa đã xác minh, nhưng chưa có chuẩn chi tiết cho UNKNOWN/lỗi nguồn. Nhóm muốn điền FULL mặc định để đóng câu hỏi.

Hãy lập hồ sơ Q-FULL gồm bối cảnh, điều đã biết/chưa rõ, nguồn/người cần, hai ví dụ phân biệt, ảnh hưởng, lựa chọn cần xem và điều kiện trước sử dụng. Viết một đoạn điều phối giúp nhóm không tranh luận cá nhân hoặc biểu quyết nghĩa dữ kiện.

Nêu ít nhất hai phương án phù hợp để xem xét nếu nguồn chưa đủ, cùng trách nhiệm/phụ thuộc của chúng. Phân biệt lựa chọn phương án với bằng chứng đã thực thi đạt. Nêu phần độc lập có thể tiếp tục.

### Bài 4 — Kiểm tra lại và giữ lịch sử

Giả lập người sửa báo:

- đã đổi expected của ca 20000000/FULL thành giám đốc;
- chưa xem API actual, chưa sửa bảng xuất trong slide đào tạo;
- I04 chỉ được đổi thông báo, chưa bỏ đường tạo tác vụ trong mô hình;
- I06 được đổi tên beginTime thành processingStartTime, chưa xác minh sự kiện ghi;
- muốn đóng tất cả vì “đã cập nhật tài liệu”.

Với từng mục, viết kết luận hiện có, phần còn thiếu, hành động và bằng chứng cần. Nêu cách xử lý bản/lần chạy cũ, việc bị hoãn và hồ sơ đang mở nếu có. Không tự đổi nhãn bằng chứng cũ, xóa cấp lần đầu hoặc phát lại toàn bộ công việc.

### Bài 5 — Tìm nghĩa vụ bị bỏ sót và đọc số đo

Tập giả lập 60 phiếu tại lần tiếp nhận đang xét: 6 sai tiền bị chặn, 14 tiền hợp lệ thiếu chứng từ trả bổ sung, 40 hợp lệ đủ chứng từ. Trong 40 có 38 log cấp lần đầu: 37 đúng/1 sai; 2 thiếu log chưa xác định cấp thực.

Ví dụ chờ độc lập cùng ngày/múi giờ: W1 vào hàng đợi 08:00/bắt đầu 08:30; W2 vào 08:10/còn chờ đã xác nhận tại 11:00; W3 thiếu cả mốc bắt đầu và trạng thái.

Hãy:

1. Tính sai cấp quan sát được và bao phủ log; tỷ lệ toàn 40 đã biết chưa?
2. Tính đại lượng chờ phù hợp và nêu phần chưa rõ.
3. Viết phát hiện cho việc dùng cấp hiện tại, điền log thiếu là đúng và điền chờ 0.
4. Nêu dữ liệu/ca/trách nhiệm còn thiếu để báo cáo kiểm tra lại được, gồm trạng thái mở và vi phạm tiếp nhận riêng.
5. Nêu việc cần làm tiếp khi có ca sai/log thiếu; giải thích vì sao tỷ lệ nhỏ không tự cho phép bỏ điều kiện hoặc mở mọi kênh.

### Bài 6 — Xử lý phát hiện ở các ca độc lập

| Ca | Dữ kiện | Phát hiện giả lập |
|---|---|---|
| Hoàn tiền | đơn 900000, hoàn 300000/200000, yêu cầu thứ hai gửi trùng | đặc tả coi mỗi lần nhận là một lần hoàn mới, chưa đối soát giao dịch |
| Fit-Gap | hai CRM, chưa có dữ liệu đáp ứng/chi phí | hai người kết luận đáp ứng/không đáp ứng nhưng chưa dùng cùng tiêu chí/phiên bản |
| Nhà cung cấp | ba hồ sơ riêng, giả lập hai đủ bằng chứng/một chưa chứng minh | đề nghị cho điểm/giá bù điều kiện chưa chứng minh |
| API giao hàng | WB001 nhận E1, E3, E3, E2; nguồn giả lập xác nhận E1 → E2 → E3 | gọi E2 là mất ngay sau E3, coi bản nhận sau luôn là trạng thái mới nhất |

Với mỗi ca, nêu loại phát hiện, nguồn/điều đã biết, câu hỏi còn mở, việc xử lý và bằng chứng đóng. Nêu một kết luận chưa được phép từ dữ kiện đang có. Giữ các ca độc lập; không ghép hai CRM với ba hồ sơ nhà cung cấp.

## 12. Tự đối chiếu

### Bài 1

Có thể dùng bảng mục 8.2 làm gợi ý, nhưng lời giải cần mô tả đúng vị trí/điều kiện/căn cứ thay vì chỉ đổi tên I thành F. Các điểm chính:

- I01 trái nguyên dương/không làm tròn để đi tiếp; nguồn đủ rõ để sửa ánh xạ/ca trong phạm vi được giao.
- I02 expected đúng 20 triệu phải giám đốc khi đủ điều kiện; không có quyền đổi ngưỡng trong bài. Sửa theo nguồn khác với biểu quyết một chính sách mới.
- I03 có giả định sai về tương đương dữ kiện và câu hỏi nguồn/trách nhiệm. Cần tình huống có tệp nhưng chưa đủ/chưa kiểm tra, hợp đồng và danh mục.
- I04 cho hành động không nhất quán với bổ sung trước cấp; phải sửa cả tác vụ/luồng/ca liên quan. Chỉ đọc thiết kế chưa chứng minh actual thật đã tạo tác vụ.
- I05 thiếu chuẩn chi tiết về lỗi/UNKNOWN; bài đề xuất chưa cấp, nhưng mã lỗi, người nhận và thời hạn cần căn cứ riêng.
- I06 mơ hồ ngữ nghĩa mốc; cần sự kiện nghiệp vụ/nguồn, không chỉ tên trường.
- I07 thiếu ánh xạ cấp/role/person và quyền trong phạm vi; chưa tự có người xử lý chỉ vì cấp đúng.
- I08 thiếu hợp đồng định danh/gửi lại/lịch sử theo kênh; cần hành vi và tác động kiểm tra được.

Người theo dõi, người xác nhận nguồn, người quyết định và người sửa/kiểm tra có thể khác nhau. Không tự điền tên/ngày thiếu dữ kiện. Bằng chứng đóng phải phù hợp nhiệm vụ: sửa đặc tả, xác nhận nguồn hay kiểm chứng sản phẩm; một nhãn đóng không thay thế những việc đó.

### Bài 2

Cặp 1 trước hết phân biệt cấp với cá nhân. Hai từ có nghĩa khác nhau, nhưng dưới cùng lần tiếp nhận thiếu chứng từ thì chuẩn bài yêu cầu chưa chọn cấp. Hướng dẫn nói đã chọn cấp trái điều kiện; không chỉ đổi tên để bỏ qua. Nếu thật sự các bên nói về hai mốc/phạm vi khác, phải có dữ kiện chứng minh và nhãn rõ, không tự giả định.

Cặp 2 có thể là hai kết quả đúng trên dữ kiện đã thay đổi hợp lệ. Giữ lịch sử lần đánh giá, tiền/chứng từ/bản và lý do thay đổi; không gọi mọi đổi cấp là lỗi. Một ca khác: 20000000/FULL ban đầu chọn trưởng bộ phận rồi sửa giám đốc, cùng dữ kiện/quy tắc. Ca đó sai lần đầu dù cấp hiện tại đúng.

Cặp 3 có thể là hiện tại và đề xuất tương lai, chưa tự mâu thuẫn chính sách. Cần ghi draft/đang áp dụng, phạm vi, nguồn/quyết định và hiệu lực/chuyển tiếp để người đọc không dùng lẫn. Bản mới hơn về ngày lưu chưa tự có hiệu lực.

### Bài 3

Q-FULL cần nêu FULL là đã xác minh đủ theo danh mục, hasAttachment chưa chứng minh nghĩa đó và nhánh không phải MISSING không tự là đủ. Hai ví dụ phân biệt: có tệp nhưng thiếu giấy bắt buộc; có tệp chưa được kiểm tra hoặc nguồn trả lỗi/UNKNOWN. Cần nghiệp vụ/người xác minh/bên nguồn cung cấp hợp đồng, danh mục/phiên bản, trách nhiệm, trạng thái và dấu vết; kỹ thuật/QA/vận hành xem cách dùng và tác động.

Điều phối có thể đặt lại câu hỏi trên cùng ca, ghi nguồn và ảnh hưởng, giữ phần chưa rõ rồi giao làm rõ. Không biểu quyết biến dữ kiện thành nghĩa khác hoặc xem người nêu vấn đề là cản trở. Phần chọn cấp thật chưa được dựa vào FULL mặc định; phần kiểm tra tiền/biên với dữ liệu thử đủ nghĩa hoặc nội dung độc lập có thể tiếp tục phù hợp.

Các lựa chọn để xem xét: nguồn bổ sung kết quả xác minh đủ nghĩa hoặc giữ bước người xác minh có trách nhiệm/công suất/quyền/ghi vết. Có thể tiếp tục cách hiện tại/thu hẹp phần mới với luồng ngoài phần mới có người nhận. Không tự phải làm cả hai hoặc mặc định một lựa chọn đã được chọn. Quyết định phương án cần quyền; thực thi đạt cần ca/actual/bằng chứng riêng. Cập nhật yêu cầu/từ điển, mô hình/điều kiện gọi, hợp đồng/ánh xạ, ca, log/tập đo và hướng dẫn liên quan.

### Bài 4

| Báo cáo sửa | Kết luận và việc còn cần |
|---|---|
| Expected đã đổi giám đốc | đúng hướng theo nguồn nhưng cần kiểm tra bản ca/liên kết, API actual và phần ảnh hưởng nếu nhiệm vụ bao gồm thực thi; slide vẫn cần đồng bộ/quản lý bản. |
| I04 chỉ đổi thông báo | chưa xử lý đường tạo tác vụ trái điều kiện. Cần mô hình/hành động/ca nhất quán, quan sát tác vụ theo phạm vi nếu kiểm chứng sản phẩm. |
| I06 đổi tên trường | tên mới chưa chứng minh sự kiện đúng nghĩa. Cần nguồn ghi, hành động tạo mốc, trạng thái, dữ liệu đối soát và ca/truy vấn. |
| Đóng mọi mục vì tài liệu đổi | không đủ. Tách đã có câu trả lời/đã sửa/đã kiểm tra và giữ phần chưa hoàn tất có người nhận. |

Giữ bản/lần chạy cũ với phiên bản, dữ kiện và lý do; không đổi nhãn B0 thành B1 hoặc expected lịch sử như thể chưa từng sai. Mục trùng hoặc không phải lỗi có thể đóng với nguồn/lý do; mục hoãn giữ phạm vi chưa đủ điều kiện, không được nghĩa vụ khác bù.

Với hồ sơ đang mở, cần mốc/bản/định danh/người nhận và phương án chuyển tiếp có căn cứ. Không reset cấp lần đầu/mốc hoặc phát lại mọi tác vụ. Nếu đã có tác động sai, đối soát và khắc phục trong quyền theo trạng thái thực; quay lại mã không tự thu hồi tác động, không tự xóa lịch sử.

### Bài 5

Sai cấp quan sát được `1/38×100%≈2.63%`; bao phủ log `38/40×100%=95%`. Hai phiếu thiếu log chưa xác định nên chưa biết tỷ lệ toàn 40. Không dùng 1/40 hoặc 1/60, không coi thiếu là đúng. 6/14 ca thuộc các kết quả tiếp nhận riêng; vi phạm tiếp nhận nếu có phải báo dù ngoài mẫu số sai cấp đủ điều kiện.

W1 chờ đã kết thúc 30 phút. W2 tuổi mở 170 phút tại 11:00, chưa có chờ đã kết thúc. W3 chưa rõ, cần xác minh; không gán 0 hoặc chắc còn mở. Không trộn các đại lượng, cần số ca/trạng thái/phạm vi/múi giờ/mốc báo cáo.

Phát hiện phải chỉ vị trí dùng cấp hiện tại thay lần đầu, quy tắc điền log thiếu hoặc chờ 0 và hệ quả. Cần định nghĩa được chủ sở hữu xác nhận, dữ kiện/phiên bản, nguồn mốc/cấp thực, khóa nối, lịch sử, truy vấn/ca và bằng chứng tính lại. Ca có đủ log/mẫu số khác 0 chưa phủ log thiếu, ca mở hoặc mẫu số 0.

Việc tiếp theo: đối soát hai log thiếu, xác minh ca sai/phần ảnh hưởng, sửa nguyên nhân theo căn cứ và kiểm tra lại. Không đoán hai ca thiếu đúng/sai, không tự suy lỗi nằm ở bảng ngưỡng. Tỷ lệ nhỏ hoặc nhiều ca chặn đúng không cho phép vi phạm điều kiện bắt buộc hay suy rộng mọi kênh; cần bằng chứng và điều kiện của phạm vi mới. 95% là kết quả phép tính, không là ngưỡng chấp nhận tự đặt.

### Bài 6

| Ca | Tự đối chiếu |
|---|---|
| Hoàn tiền | nguồn cho hai ý định hợp lệ tổng 500000/còn 400000; mỗi lần nhận thành khoản mới trái ý định đó. Làm rõ mã/nội dung/kết quả và trạng thái, sửa luồng/ca, kiểm tra chỉ một lần ghi tiền cho yêu cầu lặp tại nguồn đối soát. Chưa có giao dịch thực thì chưa kết luận actual đã trùng/không trùng từ màn hình. |
| Fit-Gap | trước hết chốt cùng nhu cầu/tiêu chí/phiên bản/cấu hình để biết mâu thuẫn thật hay khác phạm vi. Thu bằng chứng theo cùng chuẩn cho hai CRM; giữ phần gap/chưa chứng minh, không biểu quyết thay kiểm chứng. Chưa có dữ liệu đáp ứng/chi phí thì chưa chọn bên thắng hoặc kết luận toàn bộ từ một hành trình. |
| Nhà cung cấp | ba hồ sơ độc lập; hai đã chứng minh đủ vào chấm, bên chưa chứng minh bị loại trước. Điểm/giá không bù điều kiện. Nếu được phép bổ sung/xét lại, ghi nguồn/lần xét mới và lịch sử. Chưa có điểm/trọng số thì chưa xếp hai bên còn lại, chưa chứng minh một lần không nghĩa mãi mãi không đáp ứng. |
| API giao hàng | có 4 lần nhận, 3 khóa duy nhất; E3 trùng/E2 muộn theo giả định nguồn. Hỏi hợp đồng ngữ nghĩa/thứ tự/kỳ vọng/thời hạn, sửa cách áp dụng và ca/đối soát; cùng khóa khác nội dung là xung đột cần xử lý. Chưa thấy E2 ngay chưa đủ gọi mất; sau chuỗi E2 đã đến. Không suy từ mạng hoặc coi một ca trên giấy chứng minh actual/mọi nguồn. |

## 13. Những lỗi khiến câu hỏi mở chỉ đổi tên mà chưa được giải quyết

| Lỗi | Điều chỉnh đề xuất |
|---|---|
| Ghi “cần làm rõ” không bối cảnh | chỉ rõ bản/vị trí, câu hỏi, nguồn, ví dụ và quyết định bị ảnh hưởng |
| Mọi khác biệt đều bị coi mâu thuẫn | kiểm tra đối tượng, dữ kiện, phạm vi, thuật ngữ và hiệu lực trước |
| Mọi vấn đề đều bị gọi yêu cầu mới | tách lỗi theo chuẩn, thiếu nguồn, giả định và cải tiến |
| Lấy mới nhất/chức danh/đa số làm chuẩn | xác minh nguồn, quyền, hiệu lực và bằng chứng đúng phần |
| Đóng câu hỏi bằng giá trị mặc định | giữ chưa rõ, làm rõ nhánh và chưa dùng phần phụ thuộc bằng giả định |
| Chọn phương án được coi thực thi đã đạt | tách quyết định, cập nhật và kiểm chứng bằng actual/evidence |
| Sửa một câu mà quên mô hình/ca/log | truy ảnh hưởng và đồng bộ phần liên quan, giữ bản sao/lịch sử rõ |
| Tác giả nói đã sửa được coi đã đóng | kiểm tra lại theo tiêu chí, ghi bằng chứng và giới hạn |
| Không thấy liên kết nghĩa là không ảnh hưởng | cùng các góc nhìn tìm quan hệ thiếu rồi cập nhật truy vết |
| Cấp hiện tại/log thiếu làm kết quả đẹp hơn | giữ lần đầu, lịch sử, số chưa biết và độ bao phủ |
| Hoãn được hiểu là được phép bỏ điều kiện | giữ phần chưa được dùng/giới hạn và người nhận, không dùng tỷ lệ bù vi phạm |
| Reset mốc/phát lại để khớp bản mới | chốt chuyển tiếp, phân biệt so sánh với thực thi và đối soát tác động |
| Giảm số issue bằng gộp/xóa hoặc không nêu | theo dõi ảnh hưởng, chất lượng câu trả lời và bằng chứng thay vì chỉ số lượng |

Xử lý tốt một phát hiện giúp người đọc biết điều gì đã rõ, căn cứ nào được dùng, ai còn phải làm gì và phần nào đã được kiểm tra. BA giữ mối nối đó qua câu hỏi, quyết định, bản sửa và bằng chứng để vấn đề không chỉ biến mất khỏi danh sách trong khi vẫn tồn tại trong công việc thực tế.
