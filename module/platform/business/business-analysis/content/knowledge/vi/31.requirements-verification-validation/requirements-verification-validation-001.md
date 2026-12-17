# Phân biệt kiểm tra chất lượng đặc tả và xác nhận đúng nhu cầu

## 1. Mục tiêu của hai góc nhìn

Một nhóm viết đặc tả dashboard rất rõ: các trường dữ liệu, bộ lọc và cách xuất báo cáo đều nhất quán, có thể thiết kế ca kiểm tra. Nhưng người vận hành cần biết hồ sơ nào phải hành động ngay, còn báo cáo được gửi sau khi công việc đã kết thúc. Đặc tả có thể tốt ở phần cấu trúc đã kiểm tra, trong khi nhu cầu và cách tạo giá trị vẫn chưa được xác nhận đủ.

Một nhóm khác hiểu đúng khó khăn của người nộp phiếu nhưng chỉ ghi “hệ thống phải xử lý nhanh, đúng cấp”. Hiểu vấn đề chưa giúp người xây biết dữ kiện, điều kiện, biên và đầu ra nào cần thực hiện. Cần cả chất lượng đặc tả lẫn sự phù hợp với nhu cầu.

Sau bài này, bạn có thể:

- phân biệt kiểm tra chất lượng đặc tả với xác nhận yêu cầu phù hợp nhu cầu;
- đặt câu hỏi, chọn người tham gia và bằng chứng đúng với mỗi mục tiêu;
- nhận diện phần mơ hồ, mâu thuẫn, thiếu điều kiện hoặc chưa có căn cứ;
- kiểm tra liên kết từ nhu cầu tới yêu cầu, thiết kế, ca và kết quả sử dụng;
- phân biệt thẩm định yêu cầu với kiểm thử sản phẩm, UAT và quyết định phê duyệt;
- ghi kết luận theo phạm vi, phiên bản và mức chắc chắn;
- dùng ví dụ phiếu để giữ quy tắc và chọn dữ liệu đo chờ/sai cấp phù hợp.

**Quy ước:** tình huống, mã, mẫu đặc tả, quan sát, số liệu và cơ chế bổ sung trong bài đều là **giả lập hoặc đề xuất học tập**. Bài không ghi nhận đã kiểm tra đặc tả, phỏng vấn người dùng hay chạy kiểm thử thật. Dữ kiện bắt buộc của luồng phiếu được nêu ở mục 4. Các ca hoàn tiền, CRM, nhà cung cấp và API là độc lập, không cộng số liệu hoặc ghép hồ sơ.

## 2. Hai mục tiêu thẩm định ở cấp yêu cầu

### 2.1. Kiểm tra chất lượng đặc tả — requirements verification

Trong phạm vi bài này, verification xem yêu cầu và thiết kế đã được biểu đạt/mô hình hóa đủ chất lượng cho mục đích sử dụng chưa. Nó hỏi:

- nội dung có rõ, nhất quán và đủ chi tiết cho bước tiếp theo không;
- thuật ngữ, điều kiện, dữ kiện, đầu ra và phạm vi có thể hiểu chung không;
- các yêu cầu/mô hình có mâu thuẫn hoặc bỏ sót nghĩa vụ đã biết không;
- có cách kiểm chứng kết quả theo chuẩn rõ không;
- ký pháp, liên kết và mức chi tiết có phù hợp người sử dụng đặc tả không.

IIBA mô tả Verify Requirements and Designs nhằm bảo đảm đặc tả/mô hình đáp ứng tiêu chuẩn chất lượng và dùng được cho mục đích của chúng, với mức chi tiết và tính nhất quán phù hợp. Xem [IIBA — Verify Requirements and Designs](https://www.iiba.org/contentassets/bba6e0ebf87742339a35daab74a20b11/task-card-verify-req-and-designs.pdf).

“Đủ chi tiết” phụ thuộc mục đích: một mô hình dùng để chọn phương án có thể chưa cần mọi mã lỗi triển khai; một hợp đồng API để tích hợp cần kiểu, đơn vị, trạng thái, lỗi và nghĩa dữ kiện đủ rõ. Không dùng cùng một biểu mẫu dài cho mọi mức, cũng không gọi một câu ngắn là đủ nếu người thực hiện vẫn phải đoán điều quan trọng.

### 2.2. Xác nhận đúng nhu cầu — requirements validation

Validation ở cấp yêu cầu hỏi các yêu cầu/thiết kế có liên kết với nhu cầu, mục tiêu, phạm vi và giá trị cần tạo trong bối cảnh đang xét không. Ví dụ:

- đang giải quyết vấn đề nào, cho ai, bằng chứng về vấn đề là gì;
- yêu cầu này có cần thiết và hỗ trợ kết quả đó như thế nào;
- giả định về người dùng, công việc, dữ liệu và vận hành có căn cứ không;
- có nhu cầu quan trọng hoặc yêu cầu chuyển tiếp nào bị bỏ sót không;
- thiết kế được đề xuất có đáp ứng yêu cầu và tạo giá trị dự kiến trong điều kiện thực tế không;
- khi bối cảnh đổi, yêu cầu có còn phù hợp không.

IIBA mô tả Validate Requirements and Designs nhằm giữ sự phù hợp với yêu cầu kinh doanh và giá trị cần có, gồm yêu cầu bên liên quan, giải pháp và chuyển tiếp. Xem [IIBA — Validate Requirements and Designs](https://www.iiba.org/contentassets/2c852987667c4ee29b7f2ea3fdbf9cb1/task-card-validate-req-and-designs.pdf).

Xác nhận nhu cầu không chỉ hỏi người dùng có thích một tính năng. Cần hiểu nhiệm vụ, khó khăn, mục tiêu tổ chức, quy tắc và các bên chịu tác động. Ý kiến ủng hộ là thông tin, chưa tự chứng minh giải pháp sẽ hiệu quả hoặc mọi điều kiện vận hành đều có.

### 2.3. Tên gọi có thể khác, phải nói rõ đối tượng và chuẩn

Trong tài liệu hoặc tổ chức khác, verification/validation có thể được dùng theo cách phân nhóm rộng hơn hoặc ở cấp sản phẩm. Đừng chỉ tranh nhãn. Hãy nói:

```text
Đang xem đối tượng nào, ở phiên bản và phạm vi nào?
Câu hỏi/tiêu chí nào cần trả lời?
So với nguồn/chuẩn/nhu cầu nào?
Bằng chứng nào hỗ trợ kết luận, còn giới hạn gì?
```

Bài dùng cách phân biệt ở cấp yêu cầu theo hai mục tiêu trên. Một phát hiện có thể liên quan cả hai; không bắt mọi vấn đề phải nằm duy nhất một cột.

## 3. So sánh để chọn đúng công việc

### 3.1. Câu hỏi, người tham gia và bằng chứng

| Góc nhìn | Chất lượng đặc tả | Phù hợp nhu cầu |
|---|---|---|
| Đối chiếu chính | chuẩn chất lượng, nguồn đã biết, cấu trúc, thuật ngữ và tính nhất quán | vấn đề, mục tiêu, kết quả cần có, bối cảnh và giá trị |
| Câu hỏi mẫu | “Tại đúng 20 triệu, điều kiện/đầu ra có duy nhất và rõ không?” | “Yêu cầu này có giúp đúng nhóm hoàn tất công việc trong quy tắc áp dụng không?” |
| Cách làm có thể dùng | review, walkthrough, bảng quyết định, ví dụ/biên, đối chiếu mô hình và truy vết | trao đổi/quan sát người làm việc, phân tích dữ liệu, walkthrough hành trình, prototype/thử giả thuyết và xem giá trị |
| Người cần góc nhìn | BA, người xây, QA, chuyên gia nghiệp vụ/dữ liệu/tích hợp theo câu hỏi | người dùng, người vận hành, chủ sở hữu mục tiêu/quy tắc cùng các chuyên môn liên quan |
| Kết quả | đủ chất lượng cho mục đích xác định, hoặc danh sách vấn đề cần sửa | phù hợp trong phạm vi/căn cứ xác định, hoặc nhu cầu/giả định cần xem lại |
| Giới hạn | không tự chứng minh đã chọn đúng vấn đề hoặc hệ thống đã thực thi đúng | không tự làm nội dung mơ hồ thành triển khai được hoặc bảo đảm giá trị tương lai |

Cùng một người có thể tham gia cả hai; không chia “BA chỉ validation, QA chỉ verification”. Một cuộc trao đổi có thể trả lời nhiều câu hỏi nếu ghi rõ kết luận và căn cứ của từng phần.

### 3.2. Bốn tình trạng thường gặp

| Tình trạng | Ví dụ giả lập | Việc tiếp theo |
|---|---|---|
| Chất lượng biểu đạt chưa đủ, nhu cầu chưa rõ | “Làm tự động cho nhanh”, không có người/tình huống/điều kiện | làm rõ vấn đề và biểu đạt dần bằng nguồn/ví dụ |
| Đã thấy nhu cầu, đặc tả chưa đủ | người nộp không hiểu cần bổ sung gì, nhưng yêu cầu chỉ ghi “thông báo rõ” | xác định hành vi/nội dung/điều kiện và cách kiểm chứng, thử với người dùng |
| Đạt một số tiêu chí chất lượng, phù hợp nhu cầu chưa đủ căn cứ | đặc tả xuất PDF có trường/định dạng rõ nhưng chưa biết ai dùng quyết định gì | kiểm tra nhu cầu/giả định và lựa chọn, không chỉ sửa câu chữ |
| Có căn cứ cho cả hai trong phạm vi | yêu cầu rõ, nhất quán, gắn nhu cầu và cách kiểm chứng phù hợp | dùng cho bước tiếp theo, duy trì khi học thêm và kiểm chứng thực thi/kết quả |

Không gọi một yêu cầu đã biết sai quy tắc là “verified hoàn toàn” chỉ vì câu viết đúng ngữ pháp. Chất lượng còn gồm sự nhất quán với nguồn/điều kiện đã xác định. Ví dụ “câu rõ nhưng sai nhu cầu” chỉ nói cấu trúc có thể đạt một phần, không miễn mọi tiêu chí còn lại.

### 3.3. Không đồng nhất với các hoạt động khác

| Hoạt động | Đối tượng/câu hỏi | Quan hệ với thẩm định yêu cầu |
|---|---|---|
| Kiểm thử sản phẩm theo đặc tả | thực thi trên bản cụ thể có khớp expected không? | cần chuẩn đúng; có thể lộ lỗi đặc tả nhưng test xanh chưa chứng minh nhu cầu đúng |
| UAT/nghiệm thu với bên sử dụng | hệ thống đáp ứng tiêu chí sử dụng/nghiệm thu đã chọn trong bối cảnh nào? | có thể cung cấp bằng chứng phù hợp nhu cầu, chưa thay toàn bộ công việc từ sớm |
| Phê duyệt/chọn phạm vi | ai có quyền chọn phương án, nguồn lực hoặc áp dụng? | là quyết định quản trị, không tự là bằng chứng chất lượng hoặc giá trị |
| Đánh giá kết quả sau thay đổi | sử dụng thực có tạo kết quả/giá trị dự kiến không? | tiếp tục kiểm tra giả định giá trị, cần dữ liệu/định nghĩa/phạm vi phù hợp |

Một chữ ký không sửa mâu thuẫn trong bảng ngưỡng. Một bộ ca đúng theo expected sai vẫn có thể báo PASS. Một prototype dễ dùng chưa chứng minh backend và quyền/tác vụ. Nêu đúng điều đã được kiểm tra giúp không suy kết luận quá mức.

## 4. Tình huống phiếu: nguồn cố định và phần phải làm rõ

### 4.1. Dữ kiện bắt buộc

Dùng đúng dữ liệu giả lập được giao:

1. Số tiền phải là số nguyên dương theo đơn vị đồng và được kiểm tra trước tiên.
2. Tiền hợp lệ nhưng thiếu chứng từ thì trả lại bổ sung trước khi chọn cấp.
3. Chỉ với phiếu hợp lệ và đủ chứng từ: trưởng bộ phận duyệt dưới `20000000` đồng, giám đốc duyệt từ `20000000` đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Đúng 20 triệu thuộc giám đốc. Không làm tròn phần lẻ để đi tiếp. Chọn cấp khác chọn cá nhân, phê duyệt xong hoặc thanh toán.

`FULL` trong bài nghĩa đã xác minh đủ theo danh mục áp dụng; `MISSING` là thiếu. Có tệp không tự là đủ. Với `UNKNOWN`, dữ kiện rỗng hoặc lỗi nguồn, bài **đề xuất** giữ để xác minh, chưa chọn cấp; cách xử lý cụ thể cần xác nhận khi áp dụng vì dữ kiện gốc chưa quy định đầy đủ nhánh đó.

### 4.2. Hai bộ câu hỏi cho cùng một đoạn đặc tả

Bản nháp **giả lập có lỗi để luyện**:

> “Phiếu tiền dương sẽ được chuyển cấp nhanh. Đến 20 triệu trưởng bộ phận duyệt, từ 20 triệu giám đốc duyệt. Có tệp thì đủ chứng từ. Phiếu thiếu được báo bổ sung nhưng vẫn tạo việc giám đốc để không chờ.”

Kiểm tra chất lượng đặc tả:

- “dương” bỏ điều kiện nguyên; “nhanh” chưa có nghĩa kiểm chứng được;
- hai câu ngưỡng chồng nhau tại 20 triệu nếu “đến” hiểu bao gồm biên;
- có tệp bị dùng thay kết quả xác minh, chưa có căn cứ về nghĩa;
- báo bổ sung nhưng tạo việc duyệt trái thứ tự đã biết;
- thiếu quy định dữ kiện/chứng từ chưa rõ, gửi lại, người nhận và log theo phạm vi cần sử dụng;
- mô hình/tiêu chí/ca nếu có cần đối chiếu cùng nguồn, không chỉ sửa đoạn văn.

Xác nhận nhu cầu:

- ai đang cần hoàn tất việc gì, vấn đề chờ được quan sát ở đoạn nào;
- mục tiêu là định tuyến đúng, hiểu việc bổ sung, phân công người nhận hay một kết quả khác;
- việc tạo việc sớm có giải quyết nguyên nhân không, hay gây xử lý hồ sơ chưa đủ điều kiện;
- nhu cầu của người nộp, xác minh, người duyệt và vận hành đã được xem chưa;
- giải pháp có dữ kiện, nhân sự và khả năng đối soát phù hợp không.

Một số phát hiện, như tạo việc khi thiếu chứng từ, vừa là mâu thuẫn đặc tả/nguồn vừa làm giải pháp không phù hợp điều kiện nhu cầu. Không cần ép nó vào một nhãn duy nhất. Nhu cầu giảm chờ có thể có thật dù giải pháp đề xuất không phù hợp.
## 5. Kiểm tra chất lượng đặc tả bằng câu hỏi có mục đích

### 5.1. Rõ nghĩa và có phạm vi

Với mỗi yêu cầu, xác định chủ thể, kích hoạt/bối cảnh, dữ kiện, điều kiện, hành vi và kết quả. Chỉ dùng thuật ngữ có nghĩa chung; ghi rõ phần còn chưa biết thay vì dùng từ mơ hồ để che khoảng trống.

| Bản nháp giả lập | Vấn đề | Hướng làm rõ |
|---|---|---|
| “Chọn đúng người.” | cấp, vai trò hay cá nhân; đúng ở đơn vị nào? | tách cấp theo nguồn và ánh xạ người nhận theo phân công/quyền được xác nhận |
| “Tiền phải hợp lệ.” | chưa có miền/đơn vị/thứ tự | nguyên dương theo đồng trước chứng từ/cấp; hợp đồng kiểu/giới hạn thêm cần nguồn |
| “Có chứng từ thì đi tiếp.” | có tệp khác đủ danh mục đã xác minh | định nghĩa FULL/MISSING, nguồn/người xác minh và nhánh chưa rõ |
| “Xử lý nhanh.” | thiếu đoạn thời gian, mốc, tải/bối cảnh và tiêu chí | xác định nhu cầu hiệu năng, điều kiện và mức chấp nhận có căn cứ; không tự đặt một số giây |
| “Hiển thị đầy đủ.” | chưa biết thông tin nào cho quyết định nào | xác định người dùng/nhiệm vụ và nội dung, có thể dùng mẫu rồi xác nhận |

Không phải thay mọi tính từ bằng một con số tự nghĩ là đã kiểm chứng được. Một mức “dưới 2 giây” không có nguồn hoặc điều kiện đo vẫn có thể sai nhu cầu và chưa đủ đặc tả. Ghi phần cần quyết định và bằng chứng để chốt.

### 5.2. Nhất quán trong và giữa các mô tả

Đối chiếu đoạn văn, BPMN/luồng, bảng quyết định/DMN, từ điển, hợp đồng, story, ca và báo cáo trong phạm vi. Những câu hỏi quan trọng:

- các mô tả dùng cùng đơn vị tiền, ngưỡng và ý nghĩa FULL không;
- mọi đường thuộc phạm vi có giữ tiền trước chứng từ và đủ trước cấp không;
- bổ sung có cấp rỗng và không tạo việc duyệt trái điều kiện không;
- dữ kiện/chưa rõ/lỗi nguồn có bị biến thành một giá trị mặc định khác nhau không;
- vai trò/cá nhân và cấp/phê duyệt xong có bị trộn không;
- ca expected có căn cứ hay chép hành vi đang có;
- phần giữ nguyên/ngoài phạm vi và phiên bản có được nhận diện cùng nhau không.

Dùng đúng ký pháp giúp người đọc hiểu mô hình, nhưng sơ đồ hợp lệ về ký pháp vẫn có thể diễn đạt logic sai. Một bảng ngưỡng nhận phiếu đã đủ điều kiện có thể chỉ chứa hai cấp; cần truy được cơ chế bảo đảm đủ điều kiện trước nó. Không bỏ ca thiếu chứng từ vì nó không nằm trong bảng nhỏ đó.

### 5.3. Đủ trong phạm vi và mức cần cho bước tiếp

“Đầy đủ” cần tập tham chiếu: một loại phiếu, đơn vị, kênh, mục tiêu và thời điểm nào. Không yêu cầu mọi chi tiết tương lai mới cho phép một việc học nhỏ; cũng không gọi hành trình dùng thật đủ nếu thiếu đường nhận lỗi hoặc người chịu trách nhiệm.

Đề xuất xem các nhóm nghĩa vụ:

- điều kiện hợp lệ, các biên và nhánh không được đi tiếp;
- dữ liệu chưa rõ/thiếu/lỗi, cách thông báo và người xử lý;
- gửi lại/thay đổi dữ kiện và lịch sử cần giữ;
- người nhận việc, quyền và vận hành;
- dữ liệu/phương pháp kiểm chứng và số đo cần cho mục tiêu;
- chuyển tiếp hồ sơ cũ/mới nếu có thay đổi;
- yêu cầu chất lượng phù hợp mức sử dụng thật.

Đây là gợi ý theo rủi ro, không yêu cầu mọi bài phải tự tạo kiến trúc. Một yêu cầu chưa quy định trạng thái UNKNOWN cần câu hỏi/nguồn quyết định; không làm như dữ kiện bài đã có quy tắc đó.

### 5.4. Có thể kiểm chứng bằng chuẩn và quan sát

Với yêu cầu “thiếu chứng từ trả bổ sung trước chọn cấp”, ca cần nêu tiền hợp lệ, chứng từ thiếu, hành động tiếp nhận và expected: bổ sung, cấp rỗng, không tạo việc duyệt cho lần đó. Kiểm tra chỉ nhãn “bổ sung” không đủ chứng minh mọi tác động.

Xác định điều gì cần quan sát, ở nguồn nào, qua khóa nào và khi nào đủ kết luận. Với bất đồng bộ, không thấy tác vụ ngay chưa chứng minh nó không được tạo về sau. Cần điều kiện/thời hạn/đối soát theo hợp đồng được xác nhận; bài không đặt một khoảng chờ chuẩn cho mọi hệ thống.

Có thể dùng kiểm tra tài liệu, phân tích, trình diễn hoặc thử thực thi tùy đối tượng. “Kiểm chứng được” không nghĩa mọi thứ đều là một test giao diện tự động. Cần phương pháp phù hợp và chuẩn độc lập với actual.

### 5.5. Truy được nguồn, giả định và thay đổi

Một yêu cầu cần truy được tới nhu cầu/quy tắc/quyết định hoặc căn cứ suy ra. Yêu cầu kỹ thuật phát sinh từ rủi ro/thiết kế có thể hợp lệ, nhưng cần lý do và người xác nhận, không giả tạo một nguồn nghiệp vụ.

Giữ mã, phiên bản, phạm vi, trạng thái và liên kết. Có mã nguồn/ca chưa đủ; đọc quan hệ về nghĩa. Thiếu link có thể là thiếu dữ liệu truy vết, yêu cầu chưa có căn cứ hoặc test hữu ích chưa nối; không xóa tự động để bảng gọn.

### 5.6. Một bản biểu đạt tốt hơn, còn câu hỏi được ghi rõ

Mẫu **đề xuất** cho phạm vi phiếu:

> Khi tiếp nhận phiếu thuộc phạm vi, kiểm tra số tiền theo đồng là số nguyên dương trước. Nếu không đạt, trả kết quả tiền không hợp lệ và chưa chọn cấp. Nếu tiền hợp lệ nhưng chứng từ thiếu theo kết quả xác minh, trả bổ sung và chưa chọn cấp/tạo việc duyệt. Chỉ khi tiền hợp lệ và chứng từ đã xác minh đủ, chọn trưởng bộ phận với tiền dưới 20000000, giám đốc với tiền từ 20000000. Giữ dữ kiện/kết quả và mốc theo đặc tả đo được xác nhận.

Phần quy tắc cơ bản có nguồn từ mục 4. Phạm vi, hợp đồng kiểu/giới hạn, mã lỗi, nghĩa xác minh, hành động gửi lại, nhánh chưa rõ/lỗi, người nhận và chi tiết log vẫn cần được làm rõ theo mục đích sử dụng. Đoạn văn tốt hơn không tự giải quyết chúng hoặc chứng minh nhu cầu đúng.

## 6. Xác nhận đúng nhu cầu bằng bối cảnh và giá trị

### 6.1. Từ lời giải đề xuất về công việc cần hoàn tất

Giả lập người gửi nói: “Thêm dashboard và cho phiếu lớn đi ngay để giảm chờ.” Giữ lời gốc rồi hỏi:

| Nhóm câu hỏi | Điều cần tìm hiểu |
|---|---|
| Người và nhiệm vụ | ai cần hoàn thành công việc gì, trong bối cảnh nào? |
| Vấn đề | lần gần nhất xảy ra ra sao, họ thấy gì, làm gì và công việc bị vướng ở đâu? |
| Phạm vi | loại phiếu/kênh/đơn vị nào, có ngoại lệ hoặc nhóm làm được không? |
| Kết quả | nếu được giải quyết, họ làm được gì khác và nhận ra bằng dấu hiệu nào? |
| Ràng buộc | quy tắc, quyền, dữ liệu, nguồn lực và bên chịu tác động nào phải giữ? |
| Cơ chế giá trị | tính năng/hành vi này giúp kết quả đó qua cách nào? |
| Bất định | điều gì mới là giả định, bằng chứng nào có thể thay lựa chọn? |

Nhu cầu có thể là biết giấy cần bổ sung, biết ai đang giữ việc hoặc có người nhận ở hàng đợi. Dashboard là một ứng viên; chưa tự là giải pháp đúng cho mọi phần. Tạo tác vụ duyệt khi thiếu chứng từ còn trái điều kiện đã có, không được nhu cầu giảm chờ bù.

### 6.2. Xem đủ các bên và dòng công việc

Người đề nghị không luôn là người sử dụng cuối hoặc người giữ quy tắc. Có thể cần góc nhìn người nộp, xác minh, người xử lý, vận hành, chủ sở hữu mục tiêu/quy tắc, dữ liệu và bên tích hợp. Chọn người theo câu hỏi, không bắt mọi người tham gia mọi chi tiết.

Ví dụ người nộp muốn gửi một lần; người xác minh cần biết danh mục/phiên bản; người duyệt chỉ nhận phiếu đủ điều kiện; vận hành cần xử lý nguồn lỗi/gửi lại. Một thiết kế dễ cho người nộp nhưng âm thầm đẩy công việc kiểm tra chưa có người nhận sang vận hành chưa chứng minh toàn hành trình có thể dùng.

Với một nhóm nhỏ có người hỗ trợ trực tiếp, kết quả dễ dùng chưa đại diện nhóm tự phục vụ. Ghi công sức hỗ trợ, việc làm thay và điều kiện thử. Đừng gọi thao tác được người điều phối hướng dẫn từng bước là tự hoàn thành.

### 6.3. Chọn bằng chứng đúng câu hỏi

| Câu hỏi validation | Cách thu bằng chứng đề xuất | Kết luận phải giới hạn |
|---|---|---|
| Có vấn đề công việc này không? | tình huống, quan sát, hồ sơ hỗ trợ, dữ liệu theo phạm vi | một lời kể chưa là tần suất/nguyên nhân toàn tập |
| Yêu cầu có hỗ trợ mục tiêu không? | nguồn nhu cầu, walkthrough hành trình, logic tạo giá trị, đối chiếu lựa chọn | đồng thuận trong phòng chưa bảo đảm kết quả thực |
| Người dùng hiểu/hoàn thành được không? | prototype và nhiệm vụ phù hợp, quan sát hành vi/hỗ trợ | prototype không chứng minh backend/quyền/tác vụ |
| Phương án có khả thi/vận hành được không? | mẫu dữ liệu, thử tích hợp, xác nhận người/công suất, diễn tập | một POC chưa chứng minh mọi tải/kênh hoặc vận hành bền vững |
| Kết quả dự kiến có xảy ra không? | thử có giới hạn, dữ liệu sử dụng, đường cơ sở/đối chứng phù hợp | cần phân biệt quan sát với nhân quả và khả năng suy rộng |

Validation của yêu cầu có thể dùng bằng chứng sớm, không cần chờ có sản phẩm hoàn chỉnh. Nhưng không tự gọi giá trị tương lai đã được thực hiện chỉ vì yêu cầu có logic hợp lý hoặc người dùng đồng ý. Những giả định còn lại cần được theo dõi khi xây và dùng.

### 6.4. Ví dụ kết luận có giới hạn

Giả lập sáu người thử prototype hướng dẫn bổ sung: bốn tự xác định được việc cần làm, hai cần giải thích. Số này là dữ liệu minh họa, không là kết quả nghiên cứu thật hoặc cỡ mẫu chuẩn.

Cách ghi phù hợp:

> “Trong nhóm/nhiệm vụ đã thử, hai người còn cần trợ giúp. Cần phân tích chỗ hiểu sai, điều chỉnh và kiểm tra tiếp. Chưa chứng minh mọi nhóm tự sử dụng được, chưa kiểm tra tác vụ/backend hoặc giảm chờ trong công việc thật.”

Đây là bằng chứng về một phần khả năng hiểu, không thay kiểm tra đặc tả nguyên dương/ngưỡng. Ngược lại, bộ ca ngưỡng đúng không trả lời vì sao người dùng cần thông báo và họ hiểu nó không.

### 6.5. Khi nhu cầu hoặc phạm vi thay đổi

Nếu thêm đơn vị/kênh, đổi nguồn dữ kiện hoặc loại phiếu, cần xem tính phù hợp và chất lượng của yêu cầu bị ảnh hưởng. Không tự kế thừa kết luận từ A sang B. Có thể giữ quy tắc ngưỡng nhưng cần xác minh danh mục, người nhận, dữ liệu và cách dùng mới.

Nếu yêu cầu không còn hỗ trợ mục tiêu hoặc không có nhu cầu rõ, có thể sửa, hoãn hoặc loại theo quyền với lý do. Nếu nhu cầu thật nhưng đặc tả chưa đủ, tiếp tục làm rõ. Giữ lịch sử/nguồn thay vì sửa im lặng để mọi bản đều trông đã được xác nhận từ đầu.

## 7. Kết hợp hai hoạt động trong một vòng làm việc

### 7.1. Không dựng hai đội bàn giao

Có thể bắt đầu từ một nhu cầu còn thô, dùng ví dụ để làm rõ, kiểm tra cấu trúc/nhất quán, rồi quay lại người dùng hoặc nguồn khi phát hiện khoảng trống. Validation có thể bắt đầu khi đặc tả chưa hoàn chỉnh; kết luận phù hợp cho phần cụ thể vẫn cần nội dung đủ rõ để biết đang xác nhận điều gì. Không gọi toàn bộ đã hoàn tất khi các điều kiện quan trọng còn mơ hồ.

Sơ đồ khái niệm **đề xuất**, không phải BPMN thực thi:

```mermaid
flowchart LR
    A[Nhu cầu, mục tiêu và ràng buộc] --> B[Yêu cầu và thiết kế đang xét]
    B --> C[Kiểm tra chất lượng biểu đạt và mô hình]
    B --> D[Xác nhận phù hợp nhu cầu và giá trị]
    C --> E[Phát hiện, câu hỏi, bằng chứng]
    D --> E
    E --> B
    E --> F[Kết luận theo bản và phạm vi]
    F --> G[Xây, kiểm chứng sản phẩm và quan sát sử dụng]
    G --> A
```

Hai nhánh có thể dùng chung walkthrough nhưng trả lời các câu hỏi khác nhau. Thứ tự chi tiết theo bất định và mục đích. Một bài toán nguồn sai cần làm rõ nghĩa trước khi dựa vào nó; một prototype có thể giúp học nhu cầu trước khi viết chi tiết triển khai.

### 7.2. Chuẩn bị đối tượng và tiêu chí

Trước một buổi xem xét **đề xuất**:

1. Chốt yêu cầu/thiết kế, phiên bản, phạm vi và mục đích dùng tiếp.
2. Nêu nguồn nhu cầu/quy tắc, giả định và câu hỏi đang cần trả lời.
3. Chọn tiêu chí chất lượng và câu hỏi phù hợp nhu cầu tương ứng.
4. Chuẩn bị ví dụ/biên/phản ví dụ và dữ kiện đủ nghĩa.
5. Mời người có thông tin/quyền xác nhận theo câu hỏi.
6. Chọn cách ghi phát hiện, người nhận và bằng chứng cần.

Không chỉ gửi file rồi coi không ai trả lời là đã được xác nhận. Cũng không cần một cuộc họp lớn nếu thông tin/trao đổi hiện có đủ để kết luận phần việc trong quyền; giữ căn cứ và kết quả cụ thể.

### 7.3. Ghi phát hiện, không chỉ đánh dấu không đạt

Mẫu **đề xuất**:

```text
issueId, requirement/designId@version và vị trí:
Mục tiêu kiểm tra: chất lượng / phù hợp nhu cầu / cả hai / thực thi:
Dữ kiện hoặc trích ý liên quan, nguồn và phạm vi:
Điều có vấn đề, ảnh hưởng tới công việc/kết quả:
Chuẩn hoặc câu hỏi, mức chắc chắn:
Đề xuất xử lý/lựa chọn, người cần tham gia:
Người nhận, trạng thái và bằng chứng đóng việc:
```

Ví dụ: “R-LEVEL đoạn ngưỡng chồng tại 20000000; SRC quy định từ 20000000 là giám đốc. Sửa diễn đạt và đối chiếu bảng quyết định/ca; nếu actual đang sai cần xử lý thực thi/phần ảnh hưởng. Người xác nhận chuẩn và người kiểm tra phần liên quan theo phân công.” Điều này rõ hơn một ghi chú “yêu cầu chưa tốt”.

Một câu hỏi chưa có nguồn khác một lỗi so với chuẩn rõ. Không tự chốt một expected cho trạng thái UNKNOWN để nhanh đóng issue. Ghi cần quyết định và phần bị chặn; có thể tiếp tục phần độc lập trong phạm vi phù hợp.

### 7.4. Kết luận và chuyển bước

Có thể ghi riêng:

- đủ chất lượng cho mục đích/phạm vi đã xét hoặc còn vấn đề nào;
- có căn cứ phù hợp nhu cầu trong phạm vi nào, giả định/giới hạn còn gì;
- việc cần làm tiếp, người nhận và bằng chứng cần;
- bước tiếp được lựa chọn theo cơ chế quyền của tổ chức.

Đừng gom mọi thứ vào một ô “Approved”. Nếu cần một quyết định có quyền để chọn phạm vi/áp dụng, ghi đối tượng và căn cứ riêng. Khi đã được giao việc thường lệ như sửa diễn đạt/liên kết trong giới hạn, thực hiện và kiểm tra phù hợp, không tự thêm một cổng xin phép cho từng chữ.
## 8. Từ đặc tả và nhu cầu tới bằng chứng sản phẩm

### 8.1. Bộ ca nền có căn cứ độc lập

Bảng dưới là **ca thiết kế/expected**, chưa là kết quả kiểm thử:

| Ca | Dữ kiện | Expected theo nguồn hoặc đề xuất được gắn nhãn |
|---|---|---|
| T01 | 0/FULL | tiền không hợp lệ, chưa có cấp |
| T02 | -100/MISSING | sai tiền trước, chưa có cấp |
| T03 | 12500000.50/FULL | không nguyên đồng, không làm tròn, chưa có cấp |
| T04 | thiếu giá trị tiền | xử lý thiếu/không hợp lệ theo hợp đồng, chưa cấp; mã cụ thể cần nguồn |
| T05 | 12000000/MISSING | bổ sung, cấp rỗng, chưa tạo việc duyệt |
| T06 | 20000000/MISSING | bổ sung, chưa chọn giám đốc |
| T07 | 19999999/FULL | trưởng bộ phận |
| T08 | 20000000/FULL | giám đốc |
| T09 | 20000001/FULL | giám đốc |
| T10 | 12000000/UNKNOWN | theo đề xuất giữ để xác minh, chưa cấp; chuẩn cụ thể cần xác nhận |

Dùng bảng này trong review giúp phát hiện chồng/thiếu điều kiện. Dùng nó khi chạy sản phẩm cần dữ kiện/phiên bản/kênh, actual và bằng chứng cụ thể. Hai việc không đồng nhất: bảng đã được đọc đúng chưa có nghĩa hệ thống đã chạy đúng.

### 8.2. Liên kết ba loại bằng chứng

| Nội dung | Bằng chứng chất lượng đặc tả | Bằng chứng phù hợp nhu cầu | Bằng chứng thực thi cần thêm |
|---|---|---|---|
| Tiếp nhận/định tuyến phiếu | nguồn, điều kiện, bảng/luồng và ca không mâu thuẫn | hành trình/nhu cầu và quy tắc có căn cứ, các bên có đường làm việc | dữ kiện qua kênh, kết quả, tác vụ và log đúng |
| Thông báo bổ sung | trạng thái, nội dung/điều kiện và hành động tiếp theo rõ | người dùng hiểu cần làm gì trong nhiệm vụ phù hợp | nội dung hiển thị/được gửi đúng trạng thái, không có tác vụ trái điều kiện |
| Người nhận việc | cấp/role/person/phạm vi được phân biệt | người vận hành thực có trách nhiệm và khả năng nhận công việc | tác vụ đến đúng người theo ánh xạ/quyền, bàn giao được ghi |
| Báo cáo chờ/sai cấp | mốc/tập/công thức/thiếu dữ liệu được định nghĩa | báo cáo giúp quyết định cần thiết, có người dùng/kết quả mong muốn | log gốc, khóa nối, truy vấn và số tính lại khớp |

Một cột không tự thay cột khác. Nếu phát hiện trong thực thi cho thấy dữ kiện không có nghĩa như đặc tả, cần quay lại yêu cầu/nguồn, không chỉ thêm một test. Nếu nguồn đã rõ và actual trái expected, xử lý lỗi và phần ảnh hưởng; không sửa expected theo actual để xanh.

### 8.3. Tách expected, actual và quyết định

Đề xuất giữ riêng:

```text
Chuẩn: nguồn, yêu cầu/ca@version, dữ kiện và expected.
Thực hiện: runId, build, kênh/môi trường, thời điểm và dữ liệu áp dụng.
Quan sát: actual, tác vụ/trạng thái/log và bằng chứng liên kết.
Kết luận: khớp/không khớp/bị chặn/chưa đủ căn cứ trong phạm vi.
Quyết định: ai có quyền chọn hành động tiếp, lý do và điều kiện.
```

PASS với expected “20000000/FULL → trưởng bộ phận” không chứng minh đạt chuẩn bài; expected đó sai. Một lần chạy lỗi/chưa hoàn tất không tự là nghiệp vụ chặn đúng. Một kết luận ở bản cũ chỉ dùng cho bản mới khi có phân tích khác biệt và căn cứ tái sử dụng phù hợp, không đổi nhãn lịch sử.

### 8.4. Dữ kiện đầu vào và tác động bên ngoài

Nguồn trả `hasAttachment=true` chưa chứng minh FULL. Người làm review phải nêu khoảng trống nghĩa; validation cần xem phương án xác minh có phục vụ hành trình và vận hành được; kiểm tra sản phẩm cần chứng minh adapter/luồng/tác vụ dùng dữ kiện đúng.

Nếu phản hồi nói bổ sung nhưng tác vụ duyệt vẫn được tạo, toàn luồng sai dù giao diện có vẻ đúng. Nếu ca chỉ kiểm tra hàm ngưỡng, giữ kết luận ở phạm vi hàm. Nếu tác vụ bất đồng bộ, thống nhất điều kiện quan sát và đối soát trước khi nói “không tạo”. Không tự tạo giao dịch thật chỉ để thử một ca; dùng môi trường/dữ liệu và quyền phù hợp.

## 9. Dùng phép đo để kiểm tra cả định nghĩa lẫn giả thuyết giá trị

### 9.1. Chất lượng yêu cầu đo lường

“Đo chờ” chưa đủ để người xây/QA/dữ liệu cùng thực hiện. Cần mốc đầu/cuối, đơn vị thời gian, múi giờ, tập hồ sơ, trạng thái mở/chưa rõ, nguồn và cách xử lý thiếu dữ liệu.

Định nghĩa **đề xuất** cho hàng đợi cấp duyệt:

```text
Chờ đã kết thúc = bắt đầu xử lý tại cấp duyệt − vào hàng đợi cấp duyệt
Tuổi mở tại báo cáo = mốc báo cáo − vào hàng đợi cấp duyệt
```

Hàng đợi cấp duyệt bắt đầu sau tiền/chứng từ đạt. Bắt đầu xử lý khác phê duyệt xong. Nếu cần chờ tiếp nhận/xác minh/bổ sung, đặt chỉ số riêng có mốc rõ. Cần chủ sở hữu xác nhận định nghĩa thực tế, không suy mọi thời gian từ nộp tới kết thúc là cùng một loại chờ.

Ví dụ **giả lập độc lập**, cùng ngày/múi giờ:

| Ca | Dữ kiện | Kết quả đề xuất |
|---|---|---|
| W1 | vào 08:00, bắt đầu 08:30 | chờ đã kết thúc 30 phút |
| W2 | vào 08:10, được xác nhận còn chờ tại 11:00 | tuổi mở 170 phút; chờ đã kết thúc chưa có |
| W3 | thiếu mốc bắt đầu và chưa rõ trạng thái | cần xác minh, chưa tự coi mở hoặc chờ 0 |

Kiểm tra chất lượng đặc tả sẽ phát hiện công thức điền W2 bằng 0 hoặc trộn 170/30 như cùng đại lượng. Validation hỏi ai dùng chỉ số để quyết định việc gì và vì sao chỉ báo ca đã bắt đầu có thể bỏ quên hồ sơ còn mở. Kiểm chứng thực thi cần đối soát mốc/log/truy vấn/báo cáo, chưa đủ chỉ tính đúng trên bảng giả.

### 9.2. Sai cấp lần đầu và mẫu số

Định nghĩa **đề xuất**:

```text
Tỷ lệ sai cấp lần đầu =
  phiếu tiền hợp lệ, đủ chứng từ chọn sai cấp ngay lần đầu
  / phiếu tiền hợp lệ, đủ chứng từ đã định tuyến lần đầu × 100%
```

Phiếu sai tiền/thiếu chứng từ vẫn chọn cấp là vi phạm tiếp nhận riêng, phải báo nếu có dù ngoài mẫu số này. Sửa cấp sau không xóa lần đầu. Đổi dữ kiện hợp lệ cần lịch sử để phân biệt với sai trên cùng dữ kiện. Mẫu số 0 là chưa có dữ liệu phù hợp, không tự 0%.

Tập **hoàn toàn giả lập** có 90 phiếu duy nhất tại lần tiếp nhận đang xét:

| Nhóm | Số phiếu | Dữ kiện giả lập |
|---|---:|---|
| Sai tiền | 10 | bị chặn trước cấp |
| Tiền hợp lệ thiếu chứng từ | 20 | trả bổ sung trước cấp |
| Hợp lệ đủ chứng từ | 60 | 58 có log cấp lần đầu, 2 thiếu log |
| Trong 58 đủ log | — | 57 đúng và 1 sai |

Sai cấp **quan sát được** là `1/58×100%≈1.72%`; bao phủ log là `58/60×100%≈96.67%`. Chưa biết tỷ lệ toàn 60; không tính 1/60 như hai phiếu thiếu log đều đúng, không chia lỗi này cho tổng 90. 96.67% là kết quả phép tính, không phải ngưỡng chấp nhận.

Chất lượng đặc tả đòi hỏi tập/mẫu số và thiếu dữ liệu rõ. Validation đòi hỏi chỉ số phù hợp mục tiêu đúng cấp, không khuyến khích giấu vi phạm tiếp nhận hoặc xóa lỗi đầu. Actual/bằng chứng cần cho biết cấp thực và dữ kiện/bản áp dụng, không chỉ cấp mong đợi được điền lại.

Một sai cấp cần phân tích nguyên nhân, phần ảnh hưởng và khắc phục phù hợp; nhiều ca khác đúng không bù vi phạm bắt buộc. Hai log thiếu cần đối soát, chưa tự coi đúng hoặc sai. Không dùng tỷ lệ nhỏ như quyền mở phạm vi khi điều kiện bắt buộc còn chưa giải quyết.

### 9.3. Xác nhận giả thuyết cải thiện theo bằng chứng

Giả thuyết “thông báo mới làm giảm chờ” cần cơ chế: người nộp hiểu và bổ sung đúng hơn, hay người xử lý nhận việc sớm hơn? Cần đo đúng đoạn, dữ liệu trước/sau hoặc đối chứng phù hợp và xem lưu lượng, loại phiếu, nhân sự, hỗ trợ cùng yếu tố khác.

Khi chưa đủ, có thể báo quan sát và giới hạn, chưa khẳng định nhân quả. Một đặc tả báo cáo chính xác không tự chứng minh thay đổi tạo giá trị. Ngược lại, một con số chờ tốt hơn chưa chứng minh quy tắc tiền/chứng từ/cấp được thực thi đúng.

### 9.4. Duy trì kết luận khi có thay đổi

Kết luận verification/validation cần gắn mã/bản, phạm vi, tiêu chí, người/góc nhìn và bằng chứng. Khi đổi nguồn, thêm API/đơn vị hoặc thay danh mục, truy phần bị ảnh hưởng rồi chọn việc xem lại. Không bắt mọi sửa chữ phải lặp mọi nghiên cứu, cũng không mặc định kết luận cũ bao phủ mọi thay đổi.

Giữ lịch sử quyết định, dữ kiện và lần chạy. Bản yêu cầu mới không tự chọn cách áp dụng cho hồ sơ đang mở. Cần mốc/bản/định danh/trách nhiệm chuyển tiếp được xác nhận; không reset cấp lần đầu/mốc chờ, không phát lại tác vụ mà chưa biết tác động. Quay lại mã không tự thu hồi tác vụ/thông báo/dữ liệu đã tạo sai.

## 10. Phân biệt hai câu hỏi trong các tình huống độc lập

Các ca sau độc lập với nhau và với bộ phiếu. Các mã/cách kiểm tra/phương án bổ sung đều là giả lập. Không thực hiện giao dịch hoặc chọn sản phẩm/nhà cung cấp thật.

### 10.1. Hoàn tiền: rõ thao tác nhưng có thể sai ý định

Đơn hàng `900000` đồng có hai lần hoàn `300000` và `200000`, yêu cầu thứ hai gửi trùng. Mong đợi đã hoàn `500000`, còn `400000`; gửi trùng không tạo lần hoàn thứ ba.

Verification của đặc tả hỏi mã/ý nghĩa yêu cầu, cùng nội dung, phạm vi nhận diện, số dư và expected có rõ/nhất quán không. Câu “mỗi lần nhận ghi một lần hoàn” có thể rõ ngữ pháp nhưng trái ý định không ghi lặp và nguồn đã biết, nên không được gọi đạt đầy đủ.

Validation hỏi người gửi cần biết kết quả sau mất phản hồi hay tạo một ý định hoàn mới, cơ chế có giúp hoàn đúng khoản hợp lệ và vận hành đối soát được không. Cùng số tiền chưa đủ nhận diện trùng; cùng mã khác nội dung cần cách xử lý được xác nhận.

Kiểm chứng sản phẩm cần bằng chứng kết quả/giao dịch, chỉ một lần ghi tiền cho yêu cầu gửi lại, tổng/số dư đúng; phản hồi hoặc màn hình đúng chưa đủ. Có thể hoãn tra cứu/cảnh báo nâng cao khi vận hành tối thiểu phù hợp, nhưng không mở kênh có replay còn ghi tiền hai lần. Ví dụ không thực hiện hoàn tiền thật.

### 10.2. Fit-Gap: hai CRM, không thay nhu cầu bằng chức năng sẵn có

Bài Fit-Gap có **hai phương án CRM**, đặt tên giả lập CRM-A/CRM-B. Verification hỏi cùng tập nhu cầu/tiêu chí, nghĩa fit/gap, phiên bản và bằng chứng có rõ/nhất quán không. Một ô “có chức năng” không nói được phần đáp ứng sẵn/cấu hình/mở rộng/chưa chứng minh nếu tiêu chí không rõ.

Validation hỏi các nhu cầu/tiêu chí có thật sự phục vụ người dùng/mục tiêu và hành trình liên quan không. Không sửa nhu cầu chỉ để sản phẩm ưa thích được điểm tốt. Chưa có dữ liệu đáp ứng/chi phí thì chưa chọn bên thắng; một demo/hành trình không chứng minh toàn bộ CRM. Hai phương án này không phải ba hồ sơ nhà cung cấp ở ca sau.

### 10.3. Nhà cung cấp: điều kiện đủ không được điểm bù

Có **ba hồ sơ riêng, độc lập với Fit-Gap**. Bên chưa chứng minh đủ điều kiện phải bị loại trước chấm điểm. Giả lập NCC-1/NCC-3 đã chứng minh đủ, NCC-2 chưa chứng minh một điều kiện.

Verification xem điều kiện, bằng chứng, thứ tự lọc → chấm, thang/trọng số nếu có và phép tính có rõ/nhất quán không. Validation xem điều kiện/tiêu chí được xác nhận có gắn nhu cầu, rủi ro và mục tiêu lựa chọn không. Không dùng giá/điểm cao bù điều kiện bắt buộc chưa chứng minh.

Ở trạng thái giả lập này chỉ NCC-1/NCC-3 được chấm; chưa có điểm/trọng số nên chưa xếp hai bên đó. Nếu cho phép bổ sung/xét lại, giữ lần xét/bằng chứng/hiệu lực/kết luận; chưa chứng minh một lần không có nghĩa mãi mãi không thể đáp ứng. Một người đồng ý bảng tính chưa chứng minh hồ sơ thực đủ điều kiện.

### 10.4. API giao hàng: chuẩn rõ và trạng thái đáng tin

Đối soát sự kiện sai thứ tự, trùng hoặc thất lạc theo mã vận đơn và mã sự kiện. Giả lập nguồn xác nhận thứ tự nghiệp vụ `E1 → E2 → E3` cho `WB001`, đích nhận `E1, E3, E3, E2`: bốn lần nhận, ba khóa duy nhất `(mã vận đơn, mã sự kiện)`; E3 trùng, E2 muộn.

Verification hỏi hợp đồng mã/ngữ nghĩa/thứ tự, lưu vết, cách áp dụng, tập kỳ vọng/thời hạn và expected có rõ không. Không suy thứ tự nghiệp vụ từ tên mã hoặc mạng nhận, không tự cập nhật lùi vì E2 cũ đến sau E3. Cùng khóa khác nội dung cần xử lý xung đột theo hợp đồng.

Validation hỏi thông tin/trạng thái nào người dùng/hệ thống cần để quyết định và trách nhiệm đối soát có thực hiện được không. Xóa lịch sử nhận không tự đồng nghĩa ngăn tác động lặp. Có thể giữ bốn lần nhận để điều tra nhưng cùng sự kiện chỉ có một tác động theo thiết kế được xác nhận.

Chưa thấy E2 ngay sau E3 chưa đủ gọi mất; cần tập kỳ vọng và thời hạn đối soát được thỏa thuận. Sau chuỗi E2 đã đến; mã rỗng trong bản nhận khác sự kiện không đến. Kiểm chứng sản phẩm cần log/tác động trạng thái thực; một ca của một vận đơn chưa chứng minh mọi nguồn hoặc rằng nhu cầu người dùng đã đạt toàn bộ.
## 11. Bài tập thực hành

Làm các đề trước khi đọc phần tự đối chiếu ở mục 12. Những quan sát/kết quả bổ sung đều giả lập. Không có yêu cầu triển khai hoặc tạo giao dịch thật.

### Bài 1 — Chọn đúng câu hỏi

Với từng phát biểu, ghi góc nhìn chính và giải thích: chất lượng đặc tả, phù hợp nhu cầu, thực thi sản phẩm hay quyền quyết định. Có thể ghi nhiều góc nếu nêu rõ câu hỏi khác nhau.

1. Hai câu ngưỡng cùng bao gồm đúng 20000000.
2. Yêu cầu xuất PDF có trường/định dạng rõ nhưng chưa ai biết người nào dùng để quyết định việc gì.
3. Test API trả trưởng bộ phận ở 20000000/FULL trong khi expected có nguồn là giám đốc.
4. Người dùng nói thích prototype nên nhóm muốn kết luận backend đúng và sẽ giảm chờ.
5. Người có quyền đã chọn mở một loại phiếu tại A, nhóm muốn dùng cùng chữ ký cho B.
6. Đặc tả dùng FULL nhưng nguồn chỉ có hasAttachment.
7. Quy tắc ghi nguyên dương, còn expected cho phép 12500000.50 sau làm tròn.

Không dùng chữ “verification/validation” mà bỏ đối tượng/chuẩn đang xét. Nêu ít nhất một phát hiện có thể liên quan cả chất lượng đặc tả lẫn phù hợp nhu cầu.

### Bài 2 — Sửa đặc tả mà không tự tạo nhu cầu

Dùng bản nháp mục 4.2. Viết lại phần tiền/chứng từ/cấp theo dữ kiện bài, có:

- phạm vi/điều kiện và thứ tự rõ;
- biên 20 triệu đúng;
- kết quả không được chọn cấp khi tiền sai/thiếu chứng từ;
- phần UNKNOWN/kiểu/hợp đồng/mã lỗi chưa có chuẩn được ghi là câu hỏi hoặc đề xuất cần xác nhận;
- các mục nguồn/ca/mô hình liên quan cần đối chiếu.

Sau đó viết ba câu hỏi validation mà việc sửa câu chữ chưa trả lời. Không tự đặt thời gian xử lý hoặc gọi hasAttachment là FULL.

### Bài 3 — Bằng chứng nào cho kết luận nào?

Ba dữ kiện **độc lập** giả lập:

- A: sáu người thử prototype thông báo, bốn tự làm đúng nhiệm vụ/hai cần giải thích; không có backend.
- B: một bộ ca hàm ngưỡng có expected đúng và actual khớp; chưa xem dữ kiện nguồn hoặc tác vụ API.
- C: một chuyên gia đã rà đoạn văn/bảng, không còn mâu thuẫn theo nguồn được cung cấp; chưa quan sát công việc người dùng.

Với mỗi dữ kiện, ghi điều có thể kết luận, điều chưa thể kết luận và bước tiếp. Nêu vì sao không thể dùng A thay B hoặc B/C làm bằng chứng đầy đủ cho giá trị. Nếu họp có người ký đồng ý, giới hạn bằng chứng có tự thay đổi không?

### Bài 4 — Lập kế hoạch xem xét cho một lát

Giả lập lát phiếu tại A, một loại qua biểu mẫu và API, nguồn chưa rõ nghĩa FULL; người nộp báo không hiểu bổ sung gì nhưng chưa có số lượng/tình huống đối soát. Hãy lập kế hoạch ngắn:

```text
đối tượng/phiên bản/phạm vi và mục đích sử dụng
nguồn, giả định và câu hỏi
tiêu chí chất lượng
câu hỏi phù hợp nhu cầu
người/góc nhìn cần tham gia
ví dụ/biên/phản ví dụ và phương pháp
bằng chứng, giới hạn, vấn đề và người nhận
kết luận/bước tiếp dự kiến theo từng câu hỏi
```

Có ca tiền âm kèm thiếu chứng từ, tiền lẻ, đúng ngưỡng đủ/thiếu và trạng thái chưa rõ. Nêu phần có thể học sớm và phần chưa được đưa vào dùng bằng giả định. Không bắt mọi người tham gia mọi buổi hoặc tự tạo cổng phê duyệt từng sửa chữ.

### Bài 5 — Kiểm tra định nghĩa số đo và giả thuyết giá trị

Tập giả lập 90 phiếu tại lần tiếp nhận đang xét: 10 sai tiền chặn, 20 tiền hợp lệ thiếu chứng từ trả bổ sung, 60 hợp lệ đủ chứng từ. Trong 60 có 58 log cấp lần đầu: 57 đúng/1 sai; 2 thiếu log chưa xác định cấp thực.

Ví dụ chờ độc lập cùng ngày/múi giờ: W1 vào 08:00/bắt đầu 08:30; W2 vào 08:10/còn chờ đã xác nhận lúc 11:00; W3 thiếu cả mốc bắt đầu và trạng thái.

Hãy:

1. Tính sai cấp quan sát được và bao phủ log; tỷ lệ toàn 60 đã biết chưa?
2. Tính đại lượng chờ phù hợp và cách báo W3.
3. Nêu câu hỏi verification của đặc tả phép đo và câu hỏi validation về người dùng/quyết định cần hỗ trợ.
4. Nêu bằng chứng sản phẩm cần để xác nhận báo cáo không chỉ đúng phép tính trên dữ liệu giả.
5. Phản bác câu “các tỷ lệ này chứng minh thông báo mới đã giảm chờ và cho phép mở mọi đơn vị”.

### Bài 6 — Chuyển hai góc nhìn sang các ca độc lập

| Ca | Dữ kiện | Yêu cầu |
|---|---|---|
| Hoàn tiền | đơn 900000, hoàn 300000/200000, yêu cầu thứ hai gửi trùng | nêu kết quả, câu hỏi chất lượng đặc tả/nhu cầu và bằng chứng không ghi thêm |
| Fit-Gap | hai CRM, chưa có dữ liệu đáp ứng/chi phí | nêu cùng chuẩn so sánh, nhu cầu cần xác nhận và giới hạn lựa chọn |
| Nhà cung cấp | ba hồ sơ riêng, giả lập hai đủ bằng chứng/một chưa chứng minh | nêu thứ tự đủ điều kiện/chấm, câu hỏi về tiêu chí/giá trị và điều không được điểm bù |
| API giao hàng | WB001 nhận E1, E3, E3, E2; nguồn giả lập xác nhận E1 → E2 → E3 | đếm lần nhận/khóa duy nhất, nêu câu hỏi hợp đồng/ngữ nghĩa/nhu cầu và giới hạn báo mất |

Mỗi ca cần một kết luận có thể đưa ra và một kết luận chưa được phép. Không gộp hai CRM vào ba hồ sơ nhà cung cấp hoặc coi một tài liệu có chữ ký là mọi tầng bằng chứng.

## 12. Tự đối chiếu

### Bài 1

| Phát biểu | Tự đối chiếu |
|---|---|
| Ngưỡng chồng nhau | vấn đề chất lượng/nhất quán và đối chiếu nguồn. Đúng 20000000/FULL là giám đốc; cần sửa diễn đạt/mô hình/ca và xem actual nếu có. |
| PDF rõ nhưng chưa có quyết định/người dùng | có thể đạt một số tiêu chí biểu đạt, validation chưa có căn cứ. Cần nhu cầu/nhiệm vụ/giá trị, không chỉ thêm trường để đặc tả dài hơn. |
| Actual API trái expected đúng | lỗi thực thi ở phạm vi đã quan sát; xác định nguyên nhân/phần ảnh hưởng. Không sửa expected theo actual hoặc tự suy mô hình nào gây lỗi. |
| Thích prototype nên backend/giảm chờ đúng | suy quá bằng chứng. Phản hồi thích/hiểu là một phần thông tin, chưa chứng minh thực thi hoặc nhân quả giá trị. |
| Chữ ký A dùng cho B | quyền/phạm vi quyết định; cần xem quyền/khác biệt và bằng chứng tương ứng. Chữ ký không tự mở rộng phạm vi. |
| FULL từ hasAttachment | khoảng trống nghĩa/nguồn trong đặc tả, đồng thời ảnh hưởng phù hợp hành trình và vận hành. Cần xác minh/đổi phương án trước dựa vào dữ kiện. |
| Làm tròn phần lẻ | mâu thuẫn nguồn/ca, chất lượng đặc tả chưa đạt nghĩa vụ nguyên dương; không được gọi toàn bộ verified chỉ vì câu rõ. |

Ví dụ FULL hoặc tạo tác vụ khi thiếu chứng từ có thể vừa mâu thuẫn nguồn/đặc tả vừa làm giải pháp không đáp ứng nhu cầu trong quy tắc. Các nhãn giúp chọn việc, không thay việc giải thích đối tượng, căn cứ và tác động.

### Bài 2

Một bản viết phù hợp có thể gần mục 5.6: kiểm tra nguyên dương theo đồng trước; sai tiền chưa chọn cấp; tiền hợp lệ thiếu chứng từ trả bổ sung, cấp rỗng và chưa tạo việc duyệt; chỉ đủ điều kiện mới chọn dưới/từ 20 triệu đúng nguồn.

Giữ FULL là đã xác minh đủ, không chỉ có tệp. Ghi UNKNOWN/lỗi/kiểu dữ liệu/giới hạn/mã lỗi và gửi lại là câu hỏi hoặc chi tiết đề xuất cần xác nhận khi chưa có nguồn. Không tự viết một schema hay SLA như dữ kiện đã được cho. Đối chiếu văn bản, mô hình/DMN/BPMN, hợp đồng, ca, log và hướng dẫn trong phạm vi.

Ba câu hỏi validation có thể là người nộp đang bị vướng việc gì, đoạn chờ nào và nguyên nhân có căn cứ gì; thông tin/hành vi nào giúp họ hoặc vận hành hoàn thành nhiệm vụ; phương án xác minh/người nhận có dữ liệu, trách nhiệm và công suất phù hợp không. Sửa câu chữ không tự trả lời chúng hoặc chứng minh thông báo mới hiệu quả.

### Bài 3

- **A:** trong nhóm/nhiệm vụ prototype đã thử, bốn tự hoàn thành/hai cần hỗ trợ. Cần tìm chỗ hiểu sai, chỉnh/thử tiếp và ghi giới hạn. Chưa có bằng chứng backend, toàn bộ người dùng, vận hành hoặc giảm chờ.
- **B:** hàm ngưỡng khớp expected đúng trên tập dữ kiện/bản đã chạy. Chưa chứng minh nguồn FULL, kênh API, thứ tự gọi, tác vụ hoặc giá trị. Cần kiểm tra các tầng liên quan theo kết luận cần đưa ra.
- **C:** phần đặc tả được review có kết quả về chất lượng theo nguồn/tiêu chí đã dùng. Chưa tự xác nhận nhu cầu/giá trị hoặc thực thi. Cần bổ sung góc nhìn/bằng chứng người làm việc và kế hoạch kiểm chứng.

A không thay B vì câu hỏi hiểu/sử dụng khác thực thi logic. B/C không tự chứng minh đã chọn đúng vấn đề hay kết quả giá trị thực. Người ký có thể quyết định bước tiếp trong quyền, nhưng chữ ký không tạo dữ kiện/bằng chứng còn thiếu; ghi phạm vi quyết định riêng.

### Bài 4

Kế hoạch cần có bản/phạm vi A, hai kênh và mục đích dùng. Nguồn tiền/chứng từ/ngưỡng giữ theo bài; giả định FULL và báo cáo khó hiểu cần làm rõ. Người/góc nhìn theo câu hỏi gồm nghiệp vụ/bên nguồn, người nộp/xác minh/vận hành, BA, người xây/QA/dữ liệu; không cần mọi người dự mọi chi tiết.

Tiêu chí chất lượng có thể gồm rõ phạm vi/thuật ngữ/điều kiện, nhất quán, đủ nghĩa vụ và kiểm chứng được. Câu hỏi validation là người dùng cần hoàn thành gì, khó khăn/hệ quả, phương án thông tin/xác minh có hỗ trợ mục tiêu trong điều kiện thật không. Cần tình huống/quan sát và nguồn dữ liệu phù hợp, không chỉ hỏi có đồng ý.

Các ca trọng yếu: -100/MISSING sai tiền trước; 12500000.50/FULL không nguyên, không làm tròn; 20000000/FULL giám đốc; 20000000/MISSING bổ sung/chưa cấp; UNKNOWN chưa tự coi FULL, cách giữ/xác minh cần xác nhận. Thêm ca ngay dưới biên và nguồn lỗi theo hợp đồng. Bằng chứng cần thấy đầu vào/kết quả/tác vụ/log, tách khỏi expected thiết kế.

Có thể học nhu cầu hoặc thử prototype sớm; phần phụ thuộc FULL chưa đủ nghĩa chưa được dùng để chọn cấp thật. Phần độc lập có thể tiếp tục trong phạm vi phù hợp. Ghi phát hiện, người nhận, bằng chứng đóng và kết luận từng câu hỏi; công việc thường lệ trong quyền tiếp tục mà không tự thêm cổng xin phép.

### Bài 5

Sai cấp quan sát được `1/58×100%≈1.72%`; bao phủ log `58/60×100%≈96.67%`. Chưa biết tỷ lệ toàn 60; hai phiếu thiếu không tự đúng. Không dùng 1/60 hoặc 1/90 cho kết luận chỉ số này. Hai nhóm 10/20 là kết quả tiếp nhận riêng, vi phạm tiếp nhận nếu có cần báo.

W1 chờ đã kết thúc 30 phút. W2 tuổi mở 170 phút tại 11:00, chờ đã kết thúc chưa có. W3 cần xác minh, chưa gán 0 hoặc chắc còn mở. Báo số ca/trạng thái/phạm vi/mốc, không trộn các đại lượng.

Verification của đặc tả xem mốc, đơn vị, tập/mẫu số, lần đầu, thiếu log, trạng thái mở/chưa rõ và công thức đủ rõ/nhất quán/kiểm chứng được chưa. Validation xem ai dùng chỉ số để quyết định gì, có đang bỏ quên ca mở/vi phạm tiếp nhận hay dùng phép đo không phục vụ mục tiêu không.

Bằng chứng sản phẩm cần từ dữ kiện/trạng thái/phiên bản tới sự kiện mốc, cấp thực/tác vụ, khóa đối soát, truy vấn và báo cáo có thể tính lại. Tính đúng trên bảng giả chưa chứng minh log thật đúng nghĩa. Một ca sai và hai log thiếu cần xác minh/đối soát, xử lý phần ảnh hưởng theo trách nhiệm; tỷ lệ nhỏ không bù điều kiện bắt buộc.

Tập số chưa có đường cơ sở/đối chứng hoặc bằng chứng cơ chế thông báo gây thay đổi, chưa xem cơ cấu/lưu lượng/nhân sự/hỗ trợ. Vì vậy chưa chứng minh giảm chờ do thông báo hoặc khả năng suy rộng mọi đơn vị. 96.67% không là ngưỡng chấp nhận tự đặt.

### Bài 6

| Ca | Tự đối chiếu |
|---|---|
| Hoàn tiền | hai lần hợp lệ tổng 500000, còn 400000; replay không ghi lần ba. Chất lượng cần rõ ý định/mã/nội dung/kết quả/số dư và expected; validation cần đúng nhu cầu lấy kết quả sau mất phản hồi, không tạo ý định mới. Bằng chứng tới giao dịch/nguồn tiền thực, không chỉ màn hình; chưa có thì chưa kết luận không trùng. |
| Fit-Gap | hai CRM cùng nhu cầu/tiêu chí/phiên bản và nghĩa fit-gap rõ. Validation xem nhu cầu/tiêu chí hỗ trợ nhiệm vụ/mục tiêu, không đổi theo chức năng ưa thích. Chưa có dữ liệu đáp ứng/chi phí thì chưa chọn bên thắng; một demo chưa chứng minh toàn bộ. |
| Nhà cung cấp | ba hồ sơ độc lập; hai đủ mới chấm, bên chưa chứng minh bị loại trước. Chất lượng rõ điều kiện/bằng chứng/thứ tự/phép tính; validation xem tiêu chí và nguồn gắn mục tiêu/rủi ro. Điểm/giá không bù điều kiện; chưa có trọng số/điểm thì chưa xếp hai bên còn lại. |
| API giao hàng | 4 lần nhận, 3 khóa duy nhất; E3 trùng/E2 muộn theo giả định nguồn. Chất lượng cần hợp đồng/ngữ nghĩa/thứ tự/kỳ vọng/thời hạn và expected; validation cần trạng thái/đối soát phù hợp quyết định người dùng/hệ thống. Chưa thấy E2 ngay chưa đủ gọi mất; sau chuỗi E2 đã đến. Không suy từ mạng hoặc coi một vận đơn chứng minh mọi nguồn. |

## 13. Những lỗi làm hai hoạt động mất tác dụng

| Lỗi | Điều chỉnh đề xuất |
|---|---|
| Verification chỉ là chính tả/định dạng | xem nghĩa, nhất quán, đủ chi tiết, nguồn và khả năng kiểm chứng |
| Validation chỉ là hỏi có thích/đồng ý không | xem nhiệm vụ, vấn đề, mục tiêu, ràng buộc, giả định và bằng chứng |
| Hai hoạt động được coi là hai pha không quay lại | học và làm rõ lặp lại; giữ kết luận theo phần/bản/phạm vi |
| Câu rõ nhưng sai nguồn vẫn gọi verified hoàn toàn | đối chiếu nguồn/điều kiện đã biết, phân biệt đạt một tiêu chí với đủ chất lượng |
| Nhu cầu đúng nghĩa đặc tả đã đủ | tiếp tục biểu đạt điều kiện/dữ liệu/đầu ra và cách kiểm chứng |
| Test xanh chứng minh nhu cầu đúng | kiểm tra chuẩn và tầng bằng chứng, bổ sung validation phù hợp |
| Chữ ký thay cho bằng chứng | tách quyền quyết định và kết quả đánh giá có căn cứ |
| Prototype thay cho thực thi backend | nêu phần mô phỏng và kết luận đúng câu hỏi đã thử |
| Có tệp tự thành đủ | làm rõ FULL, nguồn/người xác minh và nhánh chưa rõ/lỗi |
| Thiếu log thành đúng, ca mở thành chờ 0 | báo độ bao phủ/số chưa biết/tuổi mở riêng |
| Mọi phát hiện bị ép vào duy nhất một nhãn | nêu các câu hỏi khác nhau và xử lý phần ảnh hưởng |
| Bản/phạm vi mới kế thừa mọi kết luận cũ | phân tích thay đổi, căn cứ tái sử dụng và kiểm tra bổ sung |

Kiểm tra chất lượng đặc tả giúp yêu cầu có thể được hiểu và dùng đúng; xác nhận nhu cầu giúp việc đang đặc tả có lý do và giá trị trong bối cảnh. BA giữ cả hai câu hỏi cùng nguồn, phạm vi và bằng chứng, rồi nối chúng tới thực thi và kết quả sử dụng thay vì dựa vào một nhãn hoàn thành chung.
