# Tổ chức walkthrough, inspection và review với chuyên gia

## 1. Mục tiêu: tạo phát hiện và hành động có thể kiểm tra lại

Một buổi đọc tài liệu có thể kết thúc bằng câu “mọi người đều đồng ý”, trong khi chưa ai kiểm tra biên 20 triệu, nghĩa đủ chứng từ hoặc tác vụ được tạo ở phía sau. Một buổi khác ghi rất nhiều bình luận nhưng không có người nhận sửa và không ai xem lại. Cả hai đều chưa tạo ra kết quả review đủ dùng.

Bài này giúp bạn tổ chức hoạt động xem xét yêu cầu/mô hình theo mục đích: hiểu chung, phát hiện sai lệch, giải quyết câu hỏi chuyên môn và theo dõi sửa đổi. Walkthrough, inspection và review với chuyên gia có thể bổ sung cho nhau; cần chọn cách làm phù hợp, không áp một nghi thức giống nhau cho mọi nội dung.

Sau bài này, bạn có thể:

- chọn hình thức và mức chặt chẽ theo mục tiêu, đối tượng và rủi ro;
- xác định phiên bản, phạm vi, nguồn và câu hỏi trước khi mời người tham gia;
- phân công tác giả, điều phối, người ghi và các góc nhìn chuyên môn;
- chuẩn bị ví dụ, checklist và tài liệu để người review thực sự có thể xem;
- điều hành trao đổi tập trung vào nội dung, không đánh giá con người;
- ghi phát hiện, phân loại, quyết định xử lý và trách nhiệm;
- kiểm tra sửa đổi, lưu kết luận và nhận diện phần chưa đủ căn cứ;
- phân biệt kết quả review với phê duyệt và kiểm thử sản phẩm.

**Quy ước:** các mã, bản nháp, vai trò được phân công, thời lượng, phát hiện và số liệu bổ sung trong bài đều là **giả lập hoặc đề xuất học tập**. Không có buổi review hay kiểm thử thật được ghi nhận. Dữ kiện bắt buộc của luồng phiếu nằm ở mục 4. Các ca hoàn tiền, CRM, nhà cung cấp và API là độc lập; không ghép hồ sơ hoặc cộng số liệu.

## 2. Phân biệt hình thức và mục đích

### 2.1. Review là khái niệm rộng

Review là xem xét một sản phẩm công việc: đoạn yêu cầu, mô hình, hợp đồng, ca kiểm tra hoặc một gói liên quan. Có thể trao đổi trực tiếp, đọc/ghi ý kiến riêng, cộng tác bất đồng bộ hoặc kết hợp. Không phải cứ có cuộc họp mang tên review là nội dung đã được kiểm tra.

Trong bài này:

| Cách làm | Đặc điểm chính | Phù hợp để cân nhắc |
|---|---|---|
| Walkthrough | tác giả dẫn người tham gia qua nội dung và tình huống | xây hiểu biết chung, phát hiện cách hiểu khác, giải thích luồng và hỏi điều chưa rõ |
| Inspection | review có quy trình chính thức, chuẩn bị và ghi nhận chặt | tìm sai lệch có hệ thống ở phần quan trọng, có tiêu chí và kiểm tra lại sửa đổi |
| Review với chuyên gia | chọn người có kiến thức/trải nghiệm phù hợp để trả lời câu hỏi cụ thể | xác nhận nguồn/nghĩa nghiệp vụ, khả thi, tích hợp, dữ liệu hoặc vận hành |

ISTQB CTFL v4.0.1 phân biệt walkthrough do tác giả dẫn dắt với inspection là hình thức formal nhất. Theo mô tả inspection đó, tác giả không giữ vai trò review leader hoặc scribe. Xem [ISTQB CTFL v4.0.1, mục 3.2](https://istqb.org/wp-content/uploads/2024/11/ISTQB_CTFL_Syllabus_v4.0.1.pdf#page=36).

“Với chuyên gia” nói về góc nhìn/người tham gia, không phải một loại formal độc lập loại trừ hai cách kia. Chuyên gia có thể tham gia walkthrough hoặc inspection. Nếu nhóm gọi một buổi là technical review, cần nêu tiêu chí, người điều phối và câu hỏi kỹ thuật; đừng coi mọi ý kiến từ một người có chức danh chuyên gia là đủ cho mọi mặt.

Các quy trình, biểu mẫu và cấu hình vai trò bên dưới là **đề xuất triển khai cho bài học**. Khi dùng một chuẩn inspection cụ thể, cần tuân thủ đúng định nghĩa/quy trình được nhóm chọn; nếu giản lược thì nói rõ cách đã điều chỉnh, không chỉ dùng tên inspection để tạo cảm giác chính thức.

### 2.2. Chọn theo câu hỏi, không theo tên cuộc họp

| Câu hỏi cần trả lời | Cách tổ chức đề xuất | Giới hạn phải giữ |
|---|---|---|
| Nhóm có hiểu cùng hành trình và ngoại lệ không? | walkthrough với ví dụ/biên và người trực tiếp làm việc | nghe giải thích chưa tự kiểm tra hết mọi dòng |
| Đặc tả quan trọng có mâu thuẫn/thiếu nghĩa vụ nào? | inspection một phạm vi đủ nhỏ, nguồn/checklist và đọc riêng | phát hiện trong tài liệu chưa là bằng chứng sản phẩm chạy đúng |
| FULL có nghĩa gì, ai xác minh? | review tập trung với nghiệp vụ/bên nguồn và tình huống cụ thể | tên trường hoặc ý kiến chưa có nguồn không tự thành chuẩn |
| Hợp đồng API/gửi lại có khả thi và rõ không? | review kỹ thuật với bên nguồn/đích, QA và người chịu vận hành | thống nhất thiết kế chưa chứng minh tích hợp đã hoạt động |
| Người dùng hoàn thành nhiệm vụ được không? | walkthrough/prototype hoặc nghiên cứu/thử phù hợp | review chuyên gia không luôn thay quan sát người dùng |
| Có được chọn/áp dụng phương án không? | quyết định trong cơ chế quyền tương ứng, dùng kết quả review làm đầu vào | người dự review không tự có quyền phê duyệt mọi phần |

Không phải mọi câu hỏi cần một buổi mới. Một ý kiến nhỏ có thể được xử lý bất đồng bộ trong quyền đã giao. Phần rủi ro cao, nguồn mâu thuẫn hoặc nhiều bên hiểu khác cần cách chuẩn bị/đối chiếu sâu hơn.

### 2.3. Tách kiểm tra chất lượng, xác nhận nhu cầu và thực thi

Review có thể kiểm tra nội dung rõ/nhất quán/đủ chi tiết và xem nó có phục vụ đúng nhu cầu không. Hãy ghi câu hỏi của từng mục tiêu. Một bảng ngưỡng đúng ký pháp chưa chứng minh đang giải quyết đúng vấn đề; một nhu cầu có thật chưa làm đặc tả mơ hồ trở thành triển khai được.

IIBA nêu review là một kỹ thuật dùng trong kiểm tra chất lượng yêu cầu/thiết kế, với sự tham gia của người có kiến thức phù hợp. Kết quả cần đủ chất lượng để dùng cho công việc tiếp theo trong mục đích đã xác định. Xem [IIBA — Verify Requirements and Designs](https://www.iiba.org/contentassets/be4de45e850d4d30b78e8c4d7ca0c967/all-task-cards-req-analysis-and-design-def.pdf#page=2).

Review tĩnh không đòi hỏi chạy hệ thống. Có thể mô phỏng bằng tay các tình huống để thấy sai lệch. Nếu cần kết luận actual của API/tác vụ/báo cáo, phải có thực hiện/bằng chứng phù hợp riêng, không viết nhãn PASS vì buổi họp đã đồng ý expected.

## 3. Thiết kế một review có phạm vi và người phù hợp

### 3.1. Thẻ kế hoạch review

Mẫu **đề xuất**:

```text
reviewId:
Mục tiêu và quyết định/công việc cần hỗ trợ:
Đối tượng, ID, phiên bản, nơi lưu và phần được xem:
Phạm vi nghiệp vụ/kênh/đơn vị, phần loại trừ:
Hình thức và lý do chọn mức chặt chẽ:
Nguồn chuẩn, từ điển, giả định và câu hỏi:
Các góc nhìn/người cần, vai trò và giới hạn quyền:
Cách đọc trước, checklist/ví dụ và cách ghi phát hiện:
Thời gian/công sức dự kiến và điều kiện xem lại:
Điều kiện bắt đầu/kết thúc, cách sửa và kiểm tra lại:
Nơi lưu kết quả, người nhận và bước tiếp:
```

Một tài liệu đang soạn có thể được review để học, không cần chờ hoàn chỉnh mọi thứ. Ghi rõ những phần chưa có và câu hỏi muốn giải quyết. Với inspection chính thức, chọn phạm vi đã đủ định danh/nguồn cho người đọc kiểm tra có hệ thống; đừng để cả nhóm lần đầu tìm tài liệu và đoán bản đang dùng ngay trong phiên.

### 3.2. Vai trò vận hành đề xuất

| Vai trò | Phần việc cụ thể |
|---|---|
| Người chịu trách nhiệm tổ chức | chốt mục tiêu/phạm vi, người tham gia, điều kiện và cách theo dõi kết quả |
| Tác giả/người giữ nội dung | cung cấp bản/nguồn, giải thích bối cảnh, nhận và sửa phần được giao |
| Người điều phối | giữ câu hỏi/phạm vi, mời góc nhìn, xử lý bất đồng và tránh biến phiên thành công kích |
| Người ghi | giữ vị trí/phát hiện/căn cứ, kết luận xử lý, người nhận và câu hỏi còn mở |
| Người review | chuẩn bị theo phần/góc nhìn, nêu sai lệch/câu hỏi có ví dụ và nguồn |
| Người xác nhận chuyên môn | xác nhận nội dung trong lĩnh vực/quyền của mình hoặc chỉ ra nguồn cần tìm |
| Người kiểm tra lại | đối chiếu bản sửa và ảnh hưởng, ghi bằng chứng đóng việc theo phân công |

Các vai trò có thể gộp ở một review nhẹ nếu vẫn làm được việc; với inspection theo ISTQB, giữ giới hạn vai trò tác giả đã nêu ở mục 2.1. Trong walkthrough, tác giả dẫn nội dung, vẫn có thể có người hỗ trợ điều phối/ghi để họ không vừa nói vừa bỏ sót phát hiện.

Chọn chuyên gia theo câu hỏi: người giữ quy tắc, người làm việc, bên nguồn dữ liệu, tích hợp, QA, vận hành hoặc chủ sở hữu mục tiêu. Không cần mọi người dự mọi phần; cũng không chỉ mời người cùng quan điểm. Nếu thiếu một nguồn/quyền quan trọng, ghi phần chưa thể kết luận và người theo dõi.

### 3.3. Chia phạm vi để review có chiều sâu

Thay vì “review toàn bộ hệ thống”, chọn một lát: tiếp nhận một loại phiếu qua kênh đã nêu, từ tiền tới chứng từ/cấp và dữ liệu đo. Có thể tách các lượt:

1. Walkthrough luồng và nhu cầu để thấy cách hiểu/câu hỏi.
2. Inspection phần điều kiện/biên và sự nhất quán giữa văn bản, bảng, ca.
3. Review tập trung về nguồn trạng thái/API hoặc mốc báo cáo.

Đây là cách chia **đề xuất**, không bắt mọi nội dung qua ba lượt. Cùng một phiên có thể kết hợp nếu phạm vi và nguồn lực phù hợp. Nếu chỉ xem mẫu một phần, ghi phần đã xem và phần chưa xem; ít phát hiện trong mẫu chưa chứng minh toàn bộ không còn vấn đề.

## 4. Gói nội dung phiếu dùng để thực hành

### 4.1. Nguồn quy tắc đã được giao

Dữ kiện giả lập bắt buộc:

1. Trước tiên kiểm tra số tiền là số nguyên dương theo đơn vị đồng.
2. Tiền hợp lệ nhưng thiếu chứng từ thì trả lại bổ sung trước khi chọn cấp.
3. Với phiếu hợp lệ và đủ chứng từ: trưởng bộ phận duyệt dưới `20000000` đồng, giám đốc duyệt từ `20000000` đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Đúng 20 triệu thuộc giám đốc. Không làm tròn phần lẻ để đi tiếp. Chọn cấp khác chỉ định cá nhân, phê duyệt xong hoặc thanh toán.

Trong bài, FULL nghĩa đã xác minh đủ theo danh mục áp dụng, không chỉ có tệp; MISSING là thiếu. Với UNKNOWN, giá trị rỗng hoặc lỗi nguồn, bài **đề xuất** giữ để xác minh và chưa chọn cấp; cách cụ thể cần người có trách nhiệm xác nhận vì dữ kiện gốc chưa mô tả đầy đủ nhánh đó.

### 4.2. Bản nháp có chủ đích để người học review

Gói `SPEC-P@0.3` và các mã dưới đây là **giả lập, cố tình chứa vấn đề**, không phải yêu cầu được chấp nhận:

| ID/vị trí | Nội dung bản nháp |
|---|---|
| P-01, điều kiện tiền | Tiền dương là hợp lệ; làm tròn đến đồng trước khi kiểm tra. |
| P-02, cấp thấp | Phiếu đến 20 triệu do trưởng bộ phận duyệt. |
| P-03, cấp cao | Phiếu từ 20 triệu do giám đốc duyệt. |
| P-04, chứng từ | Có tệp tải lên thì FULL; trường hợp khác báo bổ sung. |
| P-05, tác vụ | Phiếu báo bổ sung vẫn tạo việc giám đốc để xử lý sớm. |
| P-06, mô hình luồng | Chọn cấp theo tiền → kiểm tra chứng từ → trả kết quả. |
| P-07, thời gian | Chờ = phê duyệt xong − gửi biểu mẫu; thiếu mốc cuối điền 0. |
| P-08, sai cấp | Dùng cấp hiện tại; bỏ qua phiếu thiếu log cấp lần đầu mà không ghi số bỏ. |
| P-09, ca biên | 20000000/FULL → trưởng bộ phận, ghi expected như vậy. |
| P-10, triển khai | API dùng cùng bảng ngưỡng nên không cần xem lại hợp đồng/tác vụ. |

Giả lập phạm vi dự định là một loại phiếu tại A, có biểu mẫu và API; chưa có bằng chứng danh mục/nguồn FULL, định danh gửi lại hoặc ánh xạ người nhận đầy đủ. Không có kết quả chạy sản phẩm thật trong gói.

### 4.3. Nhiệm vụ trước khi đọc hướng dẫn đối chiếu

Dừng ở đây và lập bản nháp:

- chọn mục tiêu/hình thức cho từng nhóm nội dung và giải thích;
- nêu người/góc nhìn cần, nguồn và tài liệu phải chuẩn bị;
- viết ít nhất năm phát hiện có vị trí, căn cứ và tác động;
- tách lỗi so với nguồn, câu hỏi chưa có chuẩn và đề xuất cải tiến;
- chọn ba ca để dẫn walkthrough, gồm ca biên và thiếu chứng từ;
- ghi người nhận, bước sửa/kiểm tra lại và giới hạn kết luận.

Phần dưới hướng dẫn cách tổ chức và đối chiếu. Các bảng kết quả minh họa vẫn là thiết kế/kết luận mong đợi, chưa là bằng chứng một review hay kiểm thử đã diễn ra.
## 5. Chuẩn bị để người tham gia có thể xem xét thật

### 5.1. Gửi đúng bản và câu hỏi

Gói chuẩn bị **đề xuất** cho SPEC-P gồm:

- bản nội dung có ID/vị trí ổn định và phần thay đổi so với bản trước nếu có;
- mục tiêu, phạm vi và kết luận đang cần, không chỉ lời mời “góp ý”;
- nguồn quy tắc ở mục 4.1, từ điển và các câu hỏi chưa được xác nhận;
- mô hình luồng, bảng chọn cấp, hợp đồng dữ liệu và ca nếu chúng đang dùng cùng nội dung;
- hướng dẫn góc nhìn hoặc checklist, ví dụ có dữ kiện đầy đủ;
- nơi ghi phát hiện, cách phân loại và người điều phối;
- phần ngoài phạm vi, điều kiện bắt đầu/kết thúc và kế hoạch sửa/kiểm tra lại.

Nguồn nào chưa có thì ghi chưa có. Không để người review tìm một tài liệu giả định chưa tồn tại hoặc đọc nhầm bản do tên “final”. Nếu nội dung thay đổi trong lúc mọi người đọc, cần chốt bản nhận xét và phân biệt phát hiện thuộc bản nào. Có thể thu nhận một thay đổi nhỏ ngay nhưng phải giữ dấu vết, tránh mỗi người đang đánh giá một nội dung khác.

Không bắt mọi cuộc trao đổi phải chờ hoàn tất một bộ giấy tờ. Một walkthrough sớm có thể dùng mô hình thô để học và ghi khoảng trống; kết luận khi đó tương ứng mức thô. Nếu muốn xác nhận một đặc tả đủ để xây/kiểm tra, những điều kiện quan trọng không được tiếp tục nằm trong giả định không ai nhận.

### 5.2. Đọc riêng với nhiệm vụ cụ thể

Với một lượt inspection **đề xuất**, giao các góc nhìn bổ sung, chẳng hạn:

| Góc nhìn | Phần tập trung | Ví dụ câu hỏi |
|---|---|---|
| Nghiệp vụ/quy tắc | P-01–P-06 và nguồn | có bỏ điều kiện nguyên, thiếu chứng từ trước cấp hoặc sai biên không? |
| Người làm việc/vận hành | luồng, bổ sung, người nhận | ai biết việc tiếp theo; có hồ sơ/tác vụ không ai nhận không? |
| Kỹ thuật/bên nguồn | kiểu, đơn vị, trạng thái, API | trường có tệp có đủ nghĩa; lỗi và gửi lại được biểu diễn ra sao? |
| QA | điều kiện, biên, expected và quan sát | ca nào phân biệt cách hiểu; có hành động không được xảy ra chưa? |
| Dữ liệu/đo lường | P-07–P-08, mốc và tập | có thể tính lại từ dữ liệu gốc; log thiếu/còn mở được giữ thế nào? |

Đây không là phân chia độc quyền: QA vẫn có thể phát hiện lỗi quy tắc, người nghiệp vụ có thể chỉ ra mốc sai. Đừng giới hạn người review chỉ được đọc phần đã giao khi họ thấy ảnh hưởng chéo; ghi phần đã xem để không suy toàn bộ đã được phủ.

Nếu một chuyên gia không có thời gian đọc tất cả, chọn câu hỏi trọng yếu cùng nguồn/ví dụ và ghi giới hạn. Không thay phần chuẩn bị thiếu bằng một tên chuyên gia trong danh sách tham dự.

### 5.3. Checklist có nguồn và có chỗ cho phát hiện mới

Checklist **đề xuất** cho lát phiếu:

```text
Phạm vi, bản và người dùng nội dung có rõ không?
Tiền có nguyên dương theo đồng và được xử lý trước không?
Thiếu chứng từ có bổ sung, cấp rỗng và chưa tạo việc duyệt không?
FULL có nghĩa đã xác minh đủ, nguồn/trách nhiệm có rõ không?
Đúng 20000000 có thuộc giám đốc khi đủ điều kiện không?
Văn bản, luồng, bảng và expected có cùng nghĩa không?
Trạng thái chưa rõ/lỗi có đang bị biến thành đủ hoặc lỗi tiền không?
Gửi lại/thay dữ kiện có định danh, lịch sử và trách nhiệm phù hợp không?
Mốc chờ/tập sai cấp/log thiếu có đủ nghĩa để kiểm chứng không?
Câu hỏi nào chưa có nguồn hoặc vượt phạm vi quyền người dự?
```

Checklist không là bằng chứng đã kiểm tra nếu chỉ đánh dấu hết. Với một điểm chưa đủ, ghi vị trí, dữ kiện/phản ví dụ và nguồn. Cho phép nêu vấn đề ngoài checklist khi thấy liên quan; một danh sách có sẵn không bảo đảm đã bao quát mọi loại/kênh/ngoại lệ.

### 5.4. Điều kiện bắt đầu đề xuất

Có thể bắt đầu khi mọi người biết đang xem gì, vì sao, ở bản nào và phải ghi nhận thế nào. Nếu thiếu người giữ nguồn FULL, vẫn có thể walkthrough phần đã rõ và ghi câu hỏi; chưa được kết luận nguồn đó đã đủ nghĩa. Nếu không truy được bản đang xét hoặc tài liệu quá thiếu để đạt mục tiêu inspection, điều chỉnh phạm vi/mục tiêu hoặc bổ sung đầu vào trước lượt đó.

Không biến điều kiện bắt đầu thành cớ từ chối mọi nội dung chưa hoàn chỉnh. Chọn đúng loại review và giới hạn kết luận. Ghi việc cần chuẩn bị lại, người nhận và điểm xem lại theo cơ chế đã thỏa thuận, thay vì một trạng thái “chờ” không đầu mối.

## 6. Dẫn walkthrough theo hành trình và phản ví dụ

### 6.1. Tác giả dẫn, người tham gia tự kiểm tra cách hiểu

Tác giả giới thiệu mục tiêu và dẫn một trường hợp từ đầu tới kết quả. Người tham gia nêu dự đoán của họ, dữ kiện cần và điểm chưa rõ. Không chỉ đọc từng câu rồi hỏi “có ý kiến không?”.

Một tuyến **đề xuất** cho SPEC-P:

1. Người nộp gửi phiếu với tiền và thông tin chứng từ theo hợp đồng.
2. Nhóm xác định kiểm tra đầu tiên, kết quả khi không đạt và điều không được xảy ra.
3. Với tiền hợp lệ, đi qua xác minh thiếu/đủ/chưa rõ.
4. Chỉ với phiếu đủ điều kiện, chọn cấp ở hai phía ngưỡng và đúng biên.
5. Chỉ rõ người/tác vụ nhận việc và thông tin người nộp thấy.
6. Đặt mốc vào hàng đợi/bắt đầu xử lý và dữ liệu giữ cho cấp lần đầu.
7. Thử nhánh bổ sung/gửi lại hoặc lỗi nguồn thuộc phạm vi, ghi câu hỏi chưa có chuẩn.

Đừng để tác giả giải thích miệng thêm một quy tắc mà bản tài liệu không ghi rồi coi vấn đề đã hết. Ghi nơi cần sửa; người dùng bản sau không có mặt trong buổi vẫn phải hiểu đúng.

### 6.2. Ba ca để làm lộ ba kiểu vấn đề

| Ca walkthrough | Kết quả có căn cứ | Điểm bản nháp có thể làm sai |
|---|---|---|
| `-100/MISSING` | sai tiền trước, chưa cấp | P-06 chọn cấp trước; P-01 không giữ nguyên dương; cần kết quả đủ phân biệt thứ tự |
| `20000000/MISSING` | bổ sung, cấp rỗng, chưa tạo việc duyệt | P-05 tạo việc trái điều kiện, P-06 đảo thứ tự |
| `20000000/FULL` | giám đốc | P-02/P-03 chồng tại biên, P-09 expected sai |

Bổ sung `12500000.50/FULL` để thấy làm tròn không được dùng thay nguyên dương; `19999999/FULL` là trưởng bộ phận và `20000001/FULL` là giám đốc. Các ca hợp lệ vẫn có thể là phản ví dụ cho cách diễn đạt sai, không chỉ các đầu vào âm hoặc rỗng mới hữu ích.

Một kết quả cấp rỗng ở ca tiền âm/chứng từ thiếu chưa tự chứng minh thứ tự nội bộ đúng. Cần mã kết quả/dấu vết hoặc quan sát tác động theo yêu cầu. Việc chưa có nguồn cho kiểu dữ liệu/mã lỗi là câu hỏi phải giữ, không tự tạo expected chi tiết để hoàn tất bảng.

### 6.3. Một đoạn điều phối giả lập

> **Tác giả:** P-04 coi có tệp là đủ để đơn giản đầu vào.
>
> **Người xác minh:** Có tệp nhưng thiếu một giấy bắt buộc thì vẫn chưa đủ. Cần biết đã kiểm tra danh mục nào.
>
> **Kỹ thuật:** Nguồn hiện có hasAttachment; chưa biết có kết quả xác minh độc lập không.
>
> **QA:** Với 20 triệu và có tệp nhưng chưa được xác minh, nhóm chưa thể coi như ca FULL. Tôi ghi câu hỏi nguồn và thêm ca phân biệt, chưa điền PASS/FAIL khi chuẩn nhánh chưa rõ chưa được chốt.
>
> **Điều phối:** Ghi hai việc: sửa đồng nhất có tệp với đủ; bên nguồn/nghiệp vụ làm rõ dữ kiện và trách nhiệm. Phần chọn cấp không được dựa vào FULL giả định. Tiếp tục đối chiếu biên với FULL đã có nghĩa rõ của bài.

Đoạn hội thoại minh họa không phải quyết định có hiệu lực ở tổ chức. Chuyên gia đã nêu giới hạn nguồn; nhóm cần lưu câu trả lời có căn cứ và cập nhật mô hình/hợp đồng/ca liên quan, không chỉ nhớ trong phòng.

### 6.4. Quản lý thời gian mà không bỏ qua vấn đề

Có thể thỏa thuận thời lượng cho một phạm vi nhỏ, rồi đọc lại kết quả và phần chưa xem khi hết thời gian. Bài không đặt số phút, số trang hoặc số người chuẩn cho mọi review. Nếu vấn đề cần phân tích sâu, ghi dữ kiện/câu hỏi, người nhận và tách việc tiếp theo; không dành toàn phiên để thiết kế một chi tiết trong khi phần trọng yếu khác chưa được xem.

Khi phát hiện lỗi nghiêm trọng có thể ảnh hưởng mọi ca sau, người điều phối có thể điều chỉnh mục tiêu hoặc dừng phần phụ thuộc để bổ sung nguồn/bản mới. Ghi lý do và phần đã xem. Không gọi đó là review hoàn tất toàn gói chỉ vì đã dùng hết thời gian.

## 7. Tổ chức inspection để tìm sai lệch có hệ thống

### 7.1. Một cấu hình đề xuất cho SPEC-P

Chọn phần tiền/chứng từ/cấp và sự nhất quán giữa P-01–P-06/P-09, vì sai ở đây có thể tạo hành vi trái quy tắc. Giữ P-07–P-08 thành phần đo có góc nhìn dữ liệu riêng; các phát hiện chéo vẫn được nối. Nguồn chuẩn là mục 4.1, không phải chính expected P-09.

Người chịu trách nhiệm tổ chức chốt phạm vi/tiêu chí; tác giả cung cấp và sửa; người điều phối giữ quy trình/trao đổi; người ghi tổng hợp phát hiện; người review đọc phần/góc nhìn được giao. Với cách inspection đang tham chiếu ở mục 2.1, không giao tác giả đồng thời làm review leader hoặc scribe.

Phần chuẩn bị riêng tạo cơ hội để mỗi người tìm sai lệch mà chưa bị cách giải thích của tác giả hoặc người có vị trí cao dẫn dắt. Khi tập hợp, giữ những cách nhìn khác nhau và phân tích bằng nguồn/dữ kiện. Số ý kiến nhiều chưa có nghĩa nhiều lỗi; vài người có thể cùng phát hiện một vấn đề.

### 7.2. Chuỗi công việc đề xuất

```text
Chốt bản, phạm vi, nguồn và tiêu chí
→ kiểm tra người/đầu vào đã sẵn sàng
→ đọc và ghi phát hiện riêng theo góc nhìn
→ tổng hợp, làm rõ và phân loại
→ giao sửa/làm rõ/đưa quyết định đúng nơi
→ kiểm tra bản sửa và ảnh hưởng
→ báo kết quả, giới hạn và việc còn mở
```

Đây là cách vận hành đề xuất cho tình huống, không tự là chứng nhận đã tuân thủ một chuẩn toàn diện. Nếu tổ chức chọn một quy trình inspection cụ thể, dùng tiêu chí/vai trò/bằng chứng của quy trình đó và ghi rõ điều chỉnh khi có.

### 7.3. Phân tích phát hiện mà không mở phiên tranh luận cá nhân

Mỗi phát hiện cần đủ vị trí, điều không khớp, nguồn hoặc câu hỏi, ví dụ và tác động. Người điều phối hỏi:

- có cùng đối tượng/bản và cùng dữ kiện không;
- đó là lỗi so với nguồn, mâu thuẫn, thiếu chuẩn, khuyến nghị hay ngoài phạm vi;
- cần ai xác nhận nội dung còn thiếu;
- việc nào phải sửa trước dùng và việc nào chỉ là cải tiến tùy chọn;
- có các mô hình/ca/hướng dẫn nào bị ảnh hưởng liên quan.

Không đánh giá hiệu suất hoặc tính cách tác giả bằng số phát hiện. Tác giả có thể giải thích bối cảnh nhưng không cần bảo vệ mọi câu; người review nêu vấn đề kiểm tra được thay vì phán “thiết kế tệ”. Chưa thống nhất không có nghĩa phải biểu quyết một expected mới khi nguồn còn thiếu.

### 7.4. Bản sửa cần được đối chiếu lại

Ví dụ sửa P-02 thành “dưới 20 triệu” phải xem P-03, P-09 và mô hình liên quan; sửa P-04 cần hợp đồng nguồn, nhánh lỗi và ca có tệp nhưng chưa đủ. Không đóng phát hiện vì tác giả nói đã sửa hoặc chỉ một file đã đổi.

Người được giao kiểm tra lại đọc bản sửa, so với nguồn/đề xuất đã quyết định và xem tác động liên quan. Nếu phát hiện mới hoặc bản sửa chưa đủ, giữ trạng thái mở/cần bổ sung. Một sửa nhỏ có thể kiểm tra theo phần; một đổi nghĩa rộng hơn có thể cần review lại phạm vi liên quan. Không bắt mọi lần sửa chính tả qua toàn bộ phiên họp nếu cơ chế cho phép xử lý nhẹ hơn.

### 7.5. Kết quả inspection không phải kết quả chạy sản phẩm

Có thể kết luận một phần đặc tả đã xử lý các phát hiện theo tiêu chí/phạm vi, nhưng chưa nói API thực thi đúng. Nếu bản đang dùng đã có tác động sai, công việc sửa tài liệu cần liên kết với việc xác minh thực thi/phần ảnh hưởng theo trách nhiệm, không bỏ qua vì inspection là hoạt động tĩnh.

Không gọi ít lỗi hoặc không có phát hiện là chắc không có lỗi. Có thể phạm vi nhỏ, nguồn thiếu, người chưa đọc hoặc checklist không chạm phần rủi ro. Ghi cách đã xem và giới hạn để người nhận hiểu giá trị thật của kết luận.
## 8. Review với chuyên gia theo câu hỏi và nguồn cụ thể

### 8.1. Không giao một câu “xin chuyên gia xác nhận toàn bộ”

Chọn người theo kiến thức thực sự cần:

| Câu hỏi | Người/góc nhìn cần | Đầu ra mong đợi |
|---|---|---|
| Danh mục nào áp dụng, ai xác minh và FULL có nghĩa gì? | người giữ nghiệp vụ/danh mục, người xác minh, bên nguồn | nghĩa, phạm vi, căn cứ, trách nhiệm và điều chưa rõ |
| API biểu diễn tiền, lỗi và gửi lại thế nào? | bên gửi/nhận, người xây, QA | hợp đồng/phiên bản, hành vi, ví dụ và ca cần kiểm chứng |
| Cấp chuyển tới cá nhân nào trong phạm vi A? | người phụ trách vận hành/phân công và quyền liên quan | ánh xạ vai trò/người nhận, giới hạn và đường bàn giao |
| Mốc nào là vào hàng đợi/bắt đầu xử lý? | người thực hiện nghiệp vụ, vận hành/dữ liệu và kỹ thuật | định nghĩa nghiệp vụ và nguồn sự kiện/log, cách đối soát |
| Yêu cầu/thiết kế có phục vụ đúng nhu cầu không? | người làm việc, chủ sở hữu mục tiêu, các bên chịu tác động | nhu cầu, cơ chế giá trị, giả định và phép học còn cần |

Một chuyên gia kỹ thuật không tự xác nhận chính sách; người giữ quy tắc không tự chứng minh API đã thực thi đúng. Một người có thể có cả hai kiến thức/quyền, nhưng kết luận vẫn phải gắn phạm vi và căn cứ. Người dùng kể trải nghiệm có giá trị, chưa tự có đủ thông tin để kết luận nguyên nhân ở nhiều hệ thống.

### 8.2. Gói một câu hỏi thành hồ sơ ngắn

Ví dụ **đề xuất** cho câu hỏi nguồn chứng từ:

```text
QuestionId: Q-FULL-01
Đối tượng: P-04/SPEC-P@0.3 và ánh xạ đầu vào API đang dự kiến.
Nguồn đã biết: thiếu chứng từ phải bổ sung trước cấp; FULL là đã xác minh đủ.
Chưa biết: hasAttachment có đi kèm kết quả xác minh danh mục không?
Ví dụ phân biệt: có một tệp nhưng thiếu giấy bắt buộc; có tệp chưa được kiểm tra.
Cần xác nhận: nghĩa trường, người/nguồn xác minh, danh mục/phiên bản,
                trạng thái chưa rõ/lỗi, thời điểm và dấu vết.
Ảnh hưởng: điều kiện chọn cấp, luồng bổ sung, tác vụ và tập/mốc báo cáo.
Người theo dõi: vai trò được giao; chưa có tên/ngày thực tế trong bài.
```

Có thể trả lời bằng trao đổi và bằng chứng bất đồng bộ nếu đủ rõ. Nếu cần cùng nhìn dữ liệu hoặc cách hiểu đang khác nhau, dùng phiên tập trung. Không đòi chuyên gia đọc cả tập tài liệu khi chỉ một hợp đồng/ca đủ để trả lời; cũng không cắt bỏ bối cảnh làm họ xác nhận một câu không có nghĩa sử dụng.

### 8.3. Đánh giá câu trả lời và giới hạn

Phân biệt:

- “Tôi nghĩ trường này là đủ”: ý kiến/giả định cần đối chiếu nguồn.
- “Hợp đồng phiên bản X định nghĩa chỉ có tệp”: bằng chứng về nghĩa trường trong phạm vi đó.
- “Dữ liệu mẫu cho thấy có tệp chưa đủ danh mục”: ví dụ phản bác ánh xạ tự động sang FULL; chưa phủ mọi trường hợp nguồn.
- “Tôi được giao xác nhận danh mục và quy tắc này”: quyền chuyên môn cần có căn cứ, không chỉ tự suy từ lời nói.
- “Ca tích hợp đã chạy trên bản Y”: cần actual/bằng chứng cụ thể; khác với chỉ đồng ý thiết kế.

Nếu hai nguồn khác nhau, ghi phiên bản/phạm vi và nội dung mâu thuẫn, giao đúng người làm rõ. Không dùng biểu quyết để thay một nguồn chính sách hoặc một sự thật dữ liệu chưa được xác minh. Nếu phải chọn một phương án khi còn bất định, đó là quyết định trong quyền với giả định/rủi ro/giới hạn rõ, không phải phát hiện đã được chứng minh đúng.

### 8.4. Đưa hiểu biết về lại bộ nội dung chung

Một câu trả lời có thể ảnh hưởng P-04, P-06, hợp đồng API, ca, hướng dẫn bổ sung và tập đủ điều kiện/mốc hàng đợi. Người giữ nội dung cần cập nhật các liên kết tương ứng; không để câu trả lời nằm riêng trong tin nhắn chuyên gia rồi mọi bản khác vẫn dùng nghĩa cũ.

Nếu dịch vụ chỉ có thông tin tệp, các lựa chọn để xem xét có thể là nguồn bổ sung kết quả xác minh, bước người xác minh có trách nhiệm hoặc thu hẹp phương án mới trong khi luồng hiện hành xử lý phần còn lại. Những lựa chọn này là đề xuất, cần xác nhận khả thi/quyền/phạm vi, không tự có một phương án thắng trong dữ kiện bài. Phần phụ thuộc chưa được định tuyến bằng FULL giả định.

## 9. Ghi phát hiện, quyết định xử lý và kiểm tra lại

### 9.1. Một phát hiện không chỉ là bình luận

Mẫu nhật ký **đề xuất**:

```text
findingId / reviewId:
artifactId@version và vị trí:
loại: sai lệch theo nguồn / mâu thuẫn / câu hỏi / khuyến nghị / ngoài phạm vi:
mô tả cụ thể, dữ kiện hoặc ví dụ:
nguồn/tiêu chí và mức chắc chắn:
ảnh hưởng/rủi ro đối với nội dung hoặc công việc:
kết luận phân tích và hành động cần:
người nhận theo vai trò, phụ thuộc và điểm xem lại:
bản sửa / liên kết thay đổi / cách kiểm tra lại:
trạng thái, bằng chứng và giới hạn khi đóng:
```

Có thể thêm mức ảnh hưởng theo định nghĩa được nhóm thống nhất. Không tự gắn mức ưu tiên bằng cảm tính hoặc số tiền phiếu. Một từ “nghiêm trọng” cần lý do: ví dụ tạo tác vụ duyệt trước khi đủ chứng từ là hành vi trái điều kiện, không chỉ khác văn phong.

Các bình luận trùng cùng nguyên nhân có thể nối vào một phát hiện để sửa nhất quán, giữ nguồn/vị trí của từng bình luận. Đừng gộp hai vấn đề chỉ vì cùng chữ “chứng từ”: nghĩa FULL khác việc thông báo không giúp người nộp biết thiếu gì. Một sửa đổi có thể liên quan cả hai nhưng bằng chứng đóng việc khác nhau.

### 9.2. Nhật ký minh họa từ SPEC-P

Tất cả kết luận bên dưới là **đối chiếu học tập trên bản nháp**, chưa là phát hiện từ một review thật.

| ID | Vị trí và phát hiện | Căn cứ/tác động | Hành động và bằng chứng cần |
|---|---|---|---|
| F01 | P-01 cho làm tròn, chỉ yêu cầu dương | nguồn yêu cầu nguyên dương trước; có thể cho tiền lẻ đi cấp | sửa điều kiện/ca, xem hợp đồng; đối chiếu -100, 0, 12500000.50 và nhánh không cấp |
| F02 | P-02/P-03 chồng biên, P-09 expected trưởng bộ phận | đúng 20000000/FULL phải giám đốc; chuẩn kiểm tra có thể đang sai | sửa đồng bộ văn bản/bảng/ca; giữ lịch sử và kiểm tra bản mới theo nguồn |
| F03 | P-04 đồng nhất có tệp với đủ | chưa có căn cứ xác minh; bỏ điều kiện chứng từ thực | sửa cách diễn đạt, Q-FULL-01 làm rõ nguồn/nhánh; kiểm tra các nơi dùng FULL |
| F04 | P-05/P-06 tạo việc/chọn cấp trước chứng từ | thiếu chứng từ phải bổ sung trước cấp; thông báo đúng chưa đủ | sửa luồng/hành động/ca; xem 20000000/MISSING và tác vụ không được tạo |
| F05 | P-07 trộn toàn hành trình với chờ cấp duyệt, thiếu mốc điền 0 | chỉ tiêu chưa rõ, có thể giấu ca còn mở | xác nhận mốc/định nghĩa/tập và dữ liệu nguồn; bổ sung ca mở/chưa rõ |
| F06 | P-08 dùng cấp hiện tại và bỏ log thiếu không báo | xóa dấu sai đầu, làm mẫu số không minh bạch | xác nhận định nghĩa lần đầu; sửa lịch sử/truy vấn/ca và báo bao phủ/chưa rõ |
| F07 | P-10 suy cùng bảng ngưỡng nghĩa API không cần xem | nguồn/adapter/tác vụ có thể khác; thiếu bằng chứng tích hợp | bổ sung phân tích hợp đồng/kênh/gửi lại/quan sát, không chỉ ca hàm |
| F08 | chưa có danh mục/người nhận/định danh đầy đủ | là các câu hỏi phạm vi/vận hành, chưa tự có chuẩn chi tiết | giao đúng góc nhìn xác nhận, ghi quyết định/ca phù hợp trước dùng phần phụ thuộc |

F03 có hai phần: một diễn đạt không có căn cứ đang cần sửa và câu hỏi cụ thể về nguồn còn mở. F05/F06 cần giữ mục tiêu đo từ nguồn đã cho nhưng chi tiết mốc/mẫu số là đề xuất cần xác nhận. Không ghi toàn bộ chi tiết đo trong bài như đã là quy định của tổ chức.

### 9.3. Tách đề xuất sửa, kết luận chuyên môn và phê duyệt

Người review có thể nêu lỗi và gợi ý sửa. Người giữ nguồn xác nhận chuẩn; tác giả/người được giao cập nhật; người kiểm tra lại xác nhận phần sửa theo tiêu chí; người có quyền quyết định phạm vi/áp dụng xử lý quyết định tương ứng. Những việc này có thể cùng người hoặc cùng phiên, nhưng cần biết điều gì đang được kết luận.

Không biến mỗi finding thành một cổng xin phép. Sửa diễn đạt/liên kết trong quyền đã được giao có thể làm và kiểm tra phù hợp. Nếu cần đổi chính sách, phạm vi hoặc cam kết ngoài quyền, giữ đề nghị riêng với nguồn/quyết định tương ứng. Trong bài không có quyền đổi ngưỡng 20 triệu hay bỏ chứng từ trước cấp.

Khi người có vị trí cao muốn bỏ một finding nhưng nguồn cho thấy hành vi vẫn sai, ghi rõ phần chưa được giải quyết và chuyển đúng người có trách nhiệm theo cơ chế đã chọn. Nhãn “chấp nhận” không làm số tiền không nguyên thành hợp lệ hay cho phép hoàn tiền trùng. Không gọi đồng thuận trong phòng là bằng chứng sản phẩm đạt.

### 9.4. Theo dõi trạng thái có nghĩa

Trạng thái **đề xuất**:

```text
Mới ghi → Cần phân tích → Đã xác định hành động
                         → Cần nguồn/quyết định
                         → Không phải lỗi, giữ lý do
                         → Trùng, giữ liên kết
Đã xác định hành động → Đang sửa → Đã sửa, chờ kiểm tra
                                 → Đã kiểm tra theo tiêu chí/phạm vi
```

Một vấn đề được hoãn có thể còn mở ở phần dùng bị ảnh hưởng; đừng dùng trạng thái đóng để che điều kiện chưa đạt. Nếu chọn loại đề xuất khỏi phạm vi, ghi quyết định và tác động tới những phần khác. Nếu kết luận không phải lỗi, lưu nguồn/lý do để người sau không phải tranh lại cùng câu hỏi mà thiếu lịch sử.

Đóng review không tự đóng mọi công việc phát sinh. Có thể chuyển vấn đề sang đầu mối khác với người nhận và giới hạn kết luận rõ, nhưng chưa gọi phần phụ thuộc đã đủ điều kiện sử dụng khi còn sai/nghĩa chưa rõ.

### 9.5. Điều kiện kết thúc đề xuất

Trước khi kết luận một phạm vi review, kiểm tra:

- đúng bản/phạm vi và các góc nhìn đã được xem như kế hoạch hoặc giới hạn được ghi;
- phát hiện đã được phân tích, có trạng thái, người nhận và cách xử lý;
- các lỗi phải sửa cho mục đích dùng tiếp đã được sửa và kiểm tra lại theo tiêu chí;
- câu hỏi/rủi ro còn mở có giới hạn và hành động, phần phụ thuộc chưa bị gọi là đạt;
- kết luận nêu tiêu chí, nguồn, phiên bản, phần chưa xem và bằng chứng;
- các nội dung liên quan được cập nhật hoặc có công việc rõ để không dùng nhầm bản;
- người cần biết hiểu bước tiếp và trách nhiệm.

Một kết luận có thể là đủ chất lượng cho việc học/thử cụ thể, cần sửa rồi kiểm tra lại, cần nguồn bổ sung hoặc đủ cho mục đích đã xét. Không mặc định phải chờ tất cả cải tiến tùy chọn mới sử dụng phần đủ điều kiện; cũng không cho một lỗi bắt buộc biến mất nhờ nhiều bình luận khác đã đóng.

Nếu sau sửa có thay đổi ý nghĩa/phạm vi đáng kể, xác định phần cần xem lại và người phù hợp. Không chỉ so văn bản đã khác mà bỏ quan hệ tới mô hình/ca/dữ liệu/hướng dẫn. Giữ bản cũ với lịch sử, đừng đổi tên bằng chứng cũ như thể nó thuộc bản mới.

## 10. Đo hoạt động review và đọc phép đo trong đặc tả

### 10.1. Số đo review dùng để cải thiện cách làm

Các quan sát **đề xuất** gồm phần nội dung/góc nhìn đã được xem, mức chuẩn bị, phát hiện phân loại theo nguyên nhân, câu hỏi còn treo, thời gian tới người nhận/sửa/kiểm tra lại và sai lệch lọt tới bước sau. Định nghĩa tập và mốc trước khi so sánh; số trang hoặc số bình luận không tự là chất lượng.

Ví dụ **hoàn toàn giả lập**: có 10 bình luận thô, trong đó 2 là bản trùng của các bình luận khác, còn 8 phát hiện riêng. Sau phân tích, 5 là lỗi theo nguồn, 2 là câu hỏi chưa đủ chuẩn và 1 là khuyến nghị. Trong 5 lỗi, 3 đã được kiểm tra lại là xử lý đủ, 1 tác giả báo sửa nhưng chưa kiểm tra, 1 còn mở.

Có thể báo `3/5 = 60%` lỗi đã được kiểm tra xử lý theo tiêu chí của tập này. Không báo `4/5` như việc tác giả nói đã sửa là bằng chứng đóng. Không dùng cả 10 bình luận làm 10 lỗi hoặc gom 2 câu hỏi thành lỗi đã xác nhận. Tỷ lệ này không là ngưỡng chấp nhận, không đánh giá năng lực cá nhân và không chứng minh 60% đặc tả đúng.

Nhiều lỗi được tìm có thể phản ánh review hữu ích hoặc bản nháp nhiều vấn đề; ít lỗi có thể do bản tốt hoặc chưa xem đủ. Cần bối cảnh và giới hạn, không đặt mục tiêu giảm số phát hiện khiến người tham gia ngại nêu vấn đề.

### 10.2. Review định nghĩa chờ bằng ca cụ thể

Nguồn yêu cầu đo chờ chưa tự chốt mọi mốc. Định nghĩa **đề xuất** cho hàng đợi cấp duyệt:

```text
Chờ đã kết thúc = bắt đầu xử lý tại cấp duyệt − vào hàng đợi cấp duyệt
Tuổi mở tại báo cáo = mốc báo cáo − vào hàng đợi cấp duyệt
```

Mốc vào hàng đợi cấp duyệt ở sau tiền/chứng từ đạt; bắt đầu xử lý khác phê duyệt xong. Chờ tiếp nhận/xác minh/bổ sung cần chỉ số/mốc riêng nếu muốn đo. P-07 đang dùng gửi biểu mẫu tới phê duyệt xong, chưa được gọi đó là cùng chỉ số mà không xác nhận định nghĩa.

Ví dụ độc lập **giả lập**, cùng ngày/múi giờ:

| Ca | Dữ kiện | Kết quả đề xuất để đối chiếu |
|---|---|---|
| W1 | vào hàng đợi 08:00, bắt đầu 08:30 | chờ đã kết thúc 30 phút |
| W2 | vào 08:10, xác nhận còn chờ tại 11:00 | tuổi mở 170 phút; chưa có chờ đã kết thúc |
| W3 | thiếu mốc bắt đầu và chưa rõ trạng thái | cần xác minh, chưa tự coi còn mở/chờ 0 |

Không gán W2 bằng 0 hoặc trộn 170 với 30 như cùng đại lượng. Review cần nêu mốc/tập/đơn vị và cách giữ số chưa rõ; kiểm thử báo cáo cần actual từ log/khóa/truy vấn phù hợp. Tính tay đúng trên ví dụ chưa chứng minh hệ thống đã ghi đúng mốc.

### 10.3. Review sai cấp lần đầu và mẫu số

Định nghĩa **đề xuất**:

```text
Tỷ lệ sai cấp lần đầu =
  phiếu tiền hợp lệ, đủ chứng từ chọn sai cấp ngay lần đầu
  / phiếu tiền hợp lệ, đủ chứng từ đã định tuyến lần đầu × 100%
```

Sửa cấp sau không xóa lần đầu. Đổi dữ kiện hợp lệ cần lịch sử để phân biệt với sai trên cùng dữ kiện. Phiếu sai tiền/thiếu chứng từ vẫn chọn cấp là vi phạm tiếp nhận riêng, cần báo nếu có dù ngoài mẫu số đủ điều kiện này. Mẫu số 0 là chưa có dữ liệu phù hợp, không tự là 0%.

Tập **hoàn toàn giả lập** có 50 phiếu đủ điều kiện, 48 có log cấp lần đầu, trong đó 47 đúng/1 sai; 2 thiếu log chưa biết cấp thực. Expected cho báo cáo đề xuất:

```text
Sai cấp quan sát được = 1/48 × 100% ≈ 2.08%
Bao phủ log cấp lần đầu = 48/50 × 100% = 96%
Tỷ lệ sai cấp toàn 50 = chưa xác định từ dữ liệu này
```

Không dùng 1/50 như hai phiếu thiếu log đều đúng. 96% là kết quả phép tính, không là ngưỡng chấp nhận. Với P-08, cần giữ số log thiếu và cấp lần đầu; việc chỉ báo cấp hiện tại có thể giấu lỗi đã sửa.

Một ca sai và hai log thiếu cần đối soát, xác định nguyên nhân/phần ảnh hưởng và xử lý trước khi dựa vào dữ liệu đó để kết luận toàn tập. Nhiều ca đúng không bù điều kiện bắt buộc. Không tự coi tỷ lệ nhỏ là quyền mở phạm vi, cũng không đoán nguyên nhân chỉ từ bảng số.

### 10.4. Không đồng nhất chất lượng review với giá trị thay đổi

Muốn nói review làm giảm lỗi hoặc thay đổi giảm chờ, cần đường cơ sở/đối chứng phù hợp, định nghĩa nhất quán và xem loại việc, nhân sự, lưu lượng, hỗ trợ cùng yếu tố khác. Trước khi đủ, có thể báo các phát hiện/kết quả trong phạm vi và giới hạn, chưa khẳng định nhân quả hay suy rộng mọi đơn vị/kênh.

Review không dừng ở số đo: dùng phát hiện để cải thiện nguồn, thuật ngữ, ví dụ, cách chuẩn bị và việc theo dõi. Khi có actual sai trên hệ thống đang dùng, cần người có trách nhiệm đối soát/khắc phục tác động. Sửa tài liệu hay quay lại mã không tự thu hồi tác vụ, thông báo hoặc dữ liệu đã tạo; giữ lịch sử và đường xử lý hồ sơ còn mở.
## 11. Chọn câu hỏi review trong các tình huống độc lập

Các ca dưới đây độc lập với SPEC-P và với nhau. Các cách chia phiên, mã và vai trò bổ sung là **đề xuất giả lập**. Không thực hiện giao dịch, đánh giá sản phẩm hay lựa chọn nhà cung cấp thật.

### 11.1. Hoàn tiền: cùng xem ý định và tác động

Đơn hàng `900000` đồng có hai lần hoàn `300000` và `200000`, yêu cầu thứ hai gửi trùng. Kết quả mong đợi đã hoàn `500000`, còn `400000`; gửi trùng không tạo lần hoàn thứ ba.

Walkthrough đi qua lần đầu, lần thứ hai và lần gửi lại để cùng phân biệt ý định yêu cầu, số lần nhận và số lần ghi tiền. Inspection xem đặc tả/ca có cho phép mỗi lần nhận tạo một giao dịch mới không. Review chuyên gia cần người hiểu định danh, nguồn ghi tiền, trạng thái chưa rõ và đối soát; cùng số tiền chưa đủ nhận diện trùng. Cùng mã khác nội dung cần hành vi được xác nhận theo hợp đồng.

Đóng vấn đề về thiết kế chưa chứng minh sản phẩm chỉ ghi tiền một lần. Cần ca replay/mất phản hồi và bằng chứng giao dịch/kết quả/số dư ở nguồn phù hợp, không chỉ ảnh thành công hoặc số dư cache. Không mở kênh có gửi lại còn ghi tiền lần hai để chờ review sau. Đây là phân tích học tập, không hoàn tiền thật.

### 11.2. Fit-Gap: review hai phương án CRM theo cùng chuẩn

So sánh **hai phương án CRM**, đặt tên giả lập CRM-A/CRM-B. Chuẩn bị cùng nhu cầu/tiêu chí và phiên bản phương án. Walkthrough một hành trình để người làm việc nhận ra phần đáp ứng/thiếu; review chuyên gia xem cấu hình, tích hợp, dữ kiện và chi phí giải quyết gap; inspection phần tiêu chí/nhận định quan trọng nếu cần kiểm tra chặt.

Mỗi ô “đáp ứng” cần bằng chứng phù hợp, không chỉ một trang giới thiệu. Chưa có dữ liệu đáp ứng/chi phí thì chưa chọn bên thắng; một hành trình chưa chứng minh toàn bộ CRM. Không thay nhu cầu theo chức năng phương án ưa thích. Hai CRM này không phải ba hồ sơ nhà cung cấp ở ca sau.

### 11.3. Nhà cung cấp: review thứ tự đủ điều kiện trước điểm

Có **ba hồ sơ riêng, độc lập với Fit-Gap**. Loại bên chưa chứng minh đủ điều kiện trước khi chấm. Giả lập NCC-1/NCC-3 đã chứng minh đủ, NCC-2 chưa chứng minh một điều kiện.

Review cần nguồn điều kiện, nội dung/hiệu lực bằng chứng, kết luận của lần xét, tập được chấm và phép tính nếu có. Người chuyên môn xác nhận phần thuộc lĩnh vực/quyền của họ; người có quyền lựa chọn quyết định theo cơ chế quản trị. Không cho giá/điểm cao bù điều kiện chưa chứng minh hoặc dùng đa số trong phòng thay nguồn điều kiện.

Trong tình huống này chỉ NCC-1/NCC-3 vào chấm, chưa có điểm/trọng số nên chưa xếp hai bên. Nếu cho phép bổ sung/xét lại, giữ lần xét và lịch sử. Chưa chứng minh tại một lần xét không có nghĩa mãi mãi không thể đáp ứng.

### 11.4. API giao hàng: walkthrough chuỗi nhận, review hợp đồng và đối soát

Sự kiện có thể sai thứ tự, trùng hoặc thất lạc; đối soát theo mã vận đơn và mã sự kiện. Giả lập nguồn xác nhận thứ tự nghiệp vụ `E1 → E2 → E3` cho `WB001`; đích nhận `E1, E3, E3, E2`.

Walkthrough cho thấy bốn lần nhận và ba khóa duy nhất `(mã vận đơn, mã sự kiện)`; E3 trùng, E2 muộn. Review chuyên gia nguồn/đích cần xác nhận ngữ nghĩa, căn cứ thứ tự, tập kỳ vọng, thời hạn đối soát và trách nhiệm; không suy thứ tự từ tên mã hoặc mạng nhận. Inspection đặc tả/ca xem có áp mù bản nhận sau thành trạng thái hiện tại hoặc tạo tác động lặp không.

Có thể giữ lịch sử bốn lần nhận để điều tra đồng thời chỉ có một tác động cho cùng sự kiện theo thiết kế được xác nhận. Cùng khóa khác nội dung cần xử lý xung đột. Không tự cập nhật lùi vì E2 cũ đến sau, cũng không bỏ mọi thông tin muộn khi còn cần cho lịch sử.

Chưa thấy E2 ngay sau E3 chưa đủ gọi mất; cần kỳ vọng và thời hạn đã thỏa thuận. Sau chuỗi, E2 đã đến. Mã rỗng trong bản nhận khác một sự kiện không đến. Review gói của một vận đơn không tự chứng minh mọi nguồn; kiểm chứng sản phẩm còn cần log và tác động thực.

## 12. Bài tập thực hành

Làm trước khi đọc mục 13. Các quan sát/kết quả bổ sung là giả lập; không có buổi review hoặc kiểm thử thật được yêu cầu ở đây.

### Bài 1 — Chọn hình thức và lập kế hoạch

Dùng SPEC-P@0.3 tại mục 4.2. Lập thẻ kế hoạch có mục tiêu, phạm vi, nguồn, hình thức, người/góc nhìn, cách chuẩn bị, tiêu chí và bước theo dõi. Giải thích:

- phần nào phù hợp walkthrough để xây hiểu biết;
- phần nào cần inspection có hệ thống và vì sao;
- câu hỏi nào cần chuyên gia nào, còn thiếu nguồn/quyền gì;
- phần có thể xử lý bất đồng bộ và phần chưa đủ để kết luận;
- vai trò tác giả, điều phối, người ghi và người kiểm tra lại; nếu dùng inspection theo mô tả mục 2.1, giữ giới hạn vai trò tương ứng.

Không bắt mọi nội dung qua đủ ba cuộc họp hoặc coi người dự là người có quyền phê duyệt mọi phần.

### Bài 2 — Dẫn walkthrough và ghi phát hiện

Dùng ba ca `-100/MISSING`, `20000000/MISSING` và `20000000/FULL` để dẫn qua SPEC-P. Bổ sung ca tiền lẻ và ngay dưới biên nếu cần. Với mỗi ca, ghi kết quả theo nguồn, vị trí bản nháp có vấn đề, điều cần quan sát nếu kiểm tra thực thi và câu hỏi còn mở.

Viết ít nhất năm finding có ID, bản/vị trí, căn cứ, ví dụ, tác động, hành động và vai trò nhận. Phân biệt lỗi theo nguồn với câu hỏi chưa có chuẩn và khuyến nghị. Nêu vì sao cấp rỗng hoặc thông báo bổ sung chưa đủ chứng minh toàn luồng đúng.

### Bài 3 — Review chuyên gia và xử lý bất đồng

Trong tình huống độc lập giả lập, chuyên gia kỹ thuật nói “hasAttachment đủ để đi cấp”, người xác minh nói “có tệp chưa chắc đủ danh mục”, tác giả muốn biểu quyết chọn cách đầu cho kịp lịch. Nguồn bài vẫn yêu cầu đủ chứng từ trước cấp.

Hãy viết hồ sơ câu hỏi ngắn, nêu người/nguồn/bằng chứng cần và cách ghi mức chắc chắn. Đề xuất cách điều phối mà không biến chuyên gia thành quyền quyết định chính sách tự động. Nêu phần có thể làm tiếp độc lập, phần chưa được dùng và các nơi phải cập nhật khi có câu trả lời.

### Bài 4 — Kiểm tra lại và báo kết quả

Có 10 bình luận thô, 2 là bản trùng, còn 8 phát hiện riêng. Trong 8 có 5 lỗi, 2 câu hỏi và 1 khuyến nghị. Trong 5 lỗi: 3 đã kiểm tra lại xử lý đủ, 1 tác giả báo sửa/chưa kiểm tra, 1 còn mở.

Hãy tính tỷ lệ lỗi đã được kiểm tra xử lý, nêu đúng mẫu số và phần còn mở. Phản bác câu “4/5 đã đóng nên 80% đặc tả đúng”. Viết kết luận review nêu bản/phạm vi/nguồn/giới hạn và công việc tiếp. Nếu lỗi còn mở vi phạm chứng từ trước cấp, có được dùng nhiều finding khác đã đóng để bù không?

### Bài 5 — Review đặc tả số đo

P-07/P-08 giữ nguyên bản nháp. Dữ liệu riêng cùng ngày/múi giờ: W1 vào hàng đợi 08:00/bắt đầu 08:30; W2 vào 08:10/được xác nhận còn chờ lúc 11:00; W3 thiếu cả mốc bắt đầu và trạng thái.

Tập độc lập khác có 50 phiếu đủ điều kiện, 48 đủ log cấp lần đầu, 47 đúng/1 sai, 2 thiếu log chưa biết cấp thực.

Hãy:

1. Viết finding cho định nghĩa chờ và thiếu mốc/cấp lần đầu.
2. Tính đại lượng chờ phù hợp, sai cấp quan sát được và bao phủ log.
3. Nêu phần chưa kết luận được, người cần xác nhận định nghĩa và bằng chứng sản phẩm còn cần.
4. Giải thích vì sao các số đo không chứng minh review hiệu quả hoặc thay đổi đã giảm chờ; không dùng tỷ lệ nhỏ để chấp nhận vi phạm bắt buộc.

### Bài 6 — Chuyển cách review sang các ca độc lập

Với từng ca tại mục 11, chọn một mục tiêu walkthrough, một phần cần kiểm tra có hệ thống và một câu hỏi chuyên gia. Viết một finding hoặc câu hỏi có nguồn/dữ kiện cụ thể, hành động và bằng chứng đóng việc. Nêu một kết luận chưa được phép từ dữ kiện hiện có.

Giữ đúng kết quả hoàn 500000/còn 400000, hai CRM, ba hồ sơ nhà cung cấp riêng và khóa vận đơn + sự kiện. Không coi một bản tài liệu có chữ ký là bằng chứng mọi tầng thực thi đã đạt.

## 13. Tự đối chiếu

### Bài 1

Một phương án hợp lý là walkthrough hành trình tiếp nhận tới cấp/log để các bên cùng hiểu, inspection phần P-01–P-06/P-09 theo nguồn và ca biên, review chuyên gia nghĩa FULL/API cùng phần đo. Có thể gộp hoặc chia khác theo mục tiêu/rủi ro; lời giải cần lý do, không chỉ đúng tên ba cách làm.

Nguồn chính là mục 4.1; bản xét SPEC-P@0.3, phạm vi một loại tại A qua biểu mẫu/API. Nguồn FULL, người nhận và định danh chưa đủ là câu hỏi phải giữ. Người tham gia theo câu hỏi gồm BA/tác giả, nghiệp vụ/người xác minh, kỹ thuật/bên nguồn, QA, vận hành/dữ liệu. Người có quyền chính sách/áp dụng được xác định theo căn cứ riêng, chưa có tên thực tế để tự điền.

Tác giả dẫn walkthrough và sửa nội dung; người điều phối/ghi giúp không bỏ sót phát hiện. Với inspection theo mô tả tham chiếu, tác giả không làm review leader hoặc scribe. Người review đọc riêng theo phần/góc nhìn; người được giao kiểm tra lại đối chiếu bản sửa và ảnh hưởng. Có thể đọc/góp ý bất đồng bộ khi đủ nguồn, chưa gọi toàn bộ đã được xem nếu thiếu góc nhìn quan trọng.

Tiêu chí kết thúc phải gắn mục đích tiếp theo và phần còn mở. Đúng quy trình họp chưa chứng minh sản phẩm chạy đúng; không tìm thấy lỗi chưa chứng minh không có lỗi.

### Bài 2

| Ca | Kết quả và phát hiện chính |
|---|---|
| -100/MISSING | sai tiền trước, chưa cấp; P-01/P-06 không giữ điều kiện/thứ tự. Cấp rỗng riêng lẻ chưa chứng minh tiền được xử lý trước chứng từ. |
| 20000000/MISSING | bổ sung, cấp rỗng, chưa tạo việc duyệt; P-05/P-06 trái nguồn. Cần xem cả tác vụ, không chỉ thông báo. |
| 20000000/FULL | giám đốc; P-02/P-03 chồng biên, P-09 expected sai. Không lấy expected bản nháp làm nguồn cho chính nó. |
| 12500000.50/FULL | không nguyên đồng, không làm tròn, chưa cấp; sửa P-01 và các ca/hợp đồng liên quan. |
| 19999999/FULL | trưởng bộ phận; giúp kiểm tra cặp ngay dưới/đúng biên trong điều kiện FULL có nghĩa rõ. |

Có thể lập F01–F08 như mục 9.2 hoặc các mã khác nếu giữ đúng vấn đề. Cần vị trí/bản, nguồn, ví dụ, tác động, hành động và người nhận theo vai trò. P-04 đồng nhất có tệp với đủ không có căn cứ; nghĩa nguồn, danh mục, lỗi và nhánh chưa rõ vẫn cần người xác nhận. Chi tiết đo cũng là đề xuất cần xác nhận, không tự có toàn bộ chuẩn từ câu “đo chờ/sai cấp”.

Nếu kiểm tra thực thi, cần dữ kiện, kết quả, tác vụ, log và phiên bản/kênh; bất đồng bộ cần điều kiện/thời hạn đối soát theo hợp đồng. Lỗi công cụ/chưa hoàn tất không được gọi nghiệp vụ đã chặn đúng. Các bảng ca trong bài chưa là báo cáo đã chạy.

### Bài 3

Hồ sơ nên gần Q-FULL-01: nêu P-04/ánh xạ nguồn, quy tắc đã biết, hai trường hợp có tệp nhưng chưa đủ/chưa kiểm tra, câu hỏi nghĩa/nguồn/người xác minh/danh mục/phiên bản/lỗi/dấu vết và các phần ảnh hưởng. Người xác minh/chủ nghiệp vụ và bên nguồn cần cung cấp căn cứ; kỹ thuật/QA xem hợp đồng và bằng chứng, không chỉ lời tin tưởng.

Không biểu quyết biến một trường dữ liệu thành nghĩa nghiệp vụ khác. Phân biệt ý kiến, hợp đồng và mẫu dữ liệu; khi mâu thuẫn thì giữ bản/phạm vi và người làm rõ. Có thể cùng người có quyền xem các lựa chọn như bổ sung nguồn, người xác minh phù hợp hoặc thu hẹp phần mới có trách nhiệm. Chưa tự có một phương án được chọn.

Phần tiền/biên trên dữ liệu thử đủ nghĩa hoặc nội dung độc lập có thể tiếp tục trong phạm vi phù hợp. Phần chọn cấp thật chưa được dựa vào FULL giả định. Khi có kết luận, xem văn bản/từ điển, luồng, hợp đồng/ánh xạ, ca, thông báo, log/tập đo và hướng dẫn, giữ nguồn/phiên bản. Không để câu trả lời chỉ tồn tại trong cuộc nói chuyện.

### Bài 4

Tỷ lệ lỗi đã kiểm tra xử lý là `3/5 = 60%` trên tập 5 lỗi đã xác nhận, không phải 8 phát hiện hay 10 bình luận. Một lỗi báo sửa/chưa kiểm tra và một lỗi mở chưa đủ căn cứ đóng. Hai câu hỏi và một khuyến nghị có trạng thái/hành động riêng; hai bình luận trùng giữ liên kết, không làm tăng số lỗi duy nhất.

`4/5` chưa đúng với tiêu chí đã kiểm tra. Ngay cả tỷ lệ 3/5 cũng không là phần trăm đặc tả đúng: không biết toàn bộ nghĩa vụ/lỗi chưa tìm, phần chưa xem và chất lượng nguồn. Không dùng nó đánh giá cá nhân hoặc làm ngưỡng chấp nhận tự đặt.

Kết luận cần ghi bản/phạm vi/tiêu chí/nguồn đã xem, phát hiện và trạng thái, người nhận/kiểm tra lại, phần chưa đủ căn cứ và bước tiếp. Không dùng lỗi khác đã đóng để bù vi phạm chứng từ trước cấp. Có thể tiếp tục phần độc lập đủ điều kiện, nhưng chưa gọi phần phụ thuộc đạt hoặc cho sử dụng hành vi sai chỉ vì phiên họp đã hết giờ.

### Bài 5

Finding P-07 cần chỉ rõ đang dùng gửi biểu mẫu tới phê duyệt xong, không cùng nghĩa chờ cấp duyệt được đề xuất; thiếu mốc cuối điền 0 làm sai. Cần nghiệp vụ/vận hành/dữ liệu xác nhận mốc/tập, kỹ thuật/QA kiểm tra nguồn, khóa, log và ca. Nếu cần đo toàn hành trình, đặt tên/định nghĩa riêng, không chỉ đổi nhãn.

W1 chờ đã kết thúc 30 phút. W2 tuổi mở 170 phút tại 11:00, chưa có chờ đã kết thúc. W3 chưa rõ, cần xác minh; không tự ghi mở/chờ 0. Không trộn tuổi mở và chờ đã kết thúc; báo số ca/trạng thái/phạm vi thời gian.

Finding P-08 cần giữ cấp lần đầu, dữ kiện/bản và log thiếu thay vì chỉ cấp hiện tại. Sai cấp quan sát được `1/48×100%≈2.08%`; bao phủ log `48/50×100%=96%`; tỷ lệ toàn 50 chưa xác định vì hai phiếu chưa rõ. Không dùng 1/50 hoặc coi log thiếu chắc đúng. Mẫu số 0 là chưa có dữ liệu phù hợp. Vi phạm tiếp nhận của phiếu sai tiền/thiếu chứng từ nếu có báo riêng.

Các mốc/mẫu số chi tiết là đề xuất cần xác nhận. Tính đúng trên dữ liệu giả chưa chứng minh log/truy vấn/tác vụ thực đúng. Cần đối soát ca sai/log thiếu và phần ảnh hưởng, không tự kết luận nguyên nhân. Một review có ít/nhiều phát hiện chưa chứng minh hiệu quả; cải thiện chờ/lỗi cần đường cơ sở/đối chứng và xem cơ cấu việc, nhân sự, lưu lượng, hỗ trợ. Tỷ lệ nhỏ không cho phép bỏ điều kiện bắt buộc.

### Bài 6

| Ca | Tự đối chiếu |
|---|---|
| Hoàn tiền | walkthrough hai ý định và lần gửi lại; inspection quy tắc/ca không ghi thêm; chuyên gia làm rõ định danh/kết quả/nguồn đối soát. Expected tổng hoàn 500000/còn 400000. Cần cùng giao dịch và một lần ghi tiền cho yêu cầu lặp; chưa kết luận từ màn hình hoặc tài liệu đã được đồng ý. |
| Fit-Gap | walkthrough một hành trình với cả hai CRM; kiểm tra cùng nhu cầu/tiêu chí/nhận định/phiên bản; chuyên gia làm rõ tích hợp/cấu hình/gap và chi phí. Chưa có dữ liệu đáp ứng/chi phí thì chưa chọn bên thắng; một hành trình không chứng minh toàn bộ. |
| Nhà cung cấp | walkthrough lọc rồi chấm cho ba hồ sơ riêng; inspection điều kiện/bằng chứng/tập chấm/phép tính; chuyên gia xác nhận nội dung phù hợp. Chỉ hai hồ sơ đã chứng minh đủ vào chấm, bên chưa chứng minh bị loại trước. Điểm/giá không bù, chưa có điểm/trọng số thì chưa xếp hai bên còn lại. |
| API giao hàng | walkthrough chuỗi 4 lần nhận/3 khóa, E3 trùng/E2 muộn; kiểm tra đặc tả áp dụng trạng thái/ngăn tác động lặp; chuyên gia nguồn–đích làm rõ ngữ nghĩa/thứ tự/kỳ vọng/thời hạn. Chưa thấy E2 ngay chưa đủ gọi mất; sau chuỗi E2 đã đến. Không suy từ mạng hoặc coi một vận đơn chứng minh mọi nguồn. |

## 14. Những lỗi làm review thành hình thức

| Lỗi | Điều chỉnh đề xuất |
|---|---|
| Mời “review toàn bộ” không rõ câu hỏi/bản | chốt mục tiêu, phần xem, nguồn và kết luận cần |
| Dùng mọi hình thức cho mọi nội dung | chọn theo rủi ro, mục đích, đối tượng và nguồn lực |
| Tác giả đọc hết, người khác chỉ nghe | dùng ca, góc nhìn, câu hỏi và phần đọc riêng khi phù hợp |
| Có chuyên gia là đủ cho mọi lĩnh vực | chọn theo kiến thức/nguồn/quyền và giữ giới hạn |
| Chưa có nguồn thì biểu quyết expected | ghi câu hỏi, người xác nhận và phần phụ thuộc |
| Mọi bình luận được tính là lỗi | phân tích sai lệch/câu hỏi/khuyến nghị/trùng và giữ căn cứ |
| Tranh luận con người thay nội dung | dùng vị trí, dữ kiện, nguồn và ảnh hưởng cụ thể |
| Tác giả báo sửa được coi đã đóng | kiểm tra bản sửa và các liên quan, giữ bằng chứng |
| Họp xong được coi đã duyệt/đã test | tách review, quyết định có quyền và thực thi/bằng chứng |
| Ít lỗi hoặc checklist đầy nghĩa không còn lỗi | báo phần đã xem, phương pháp, nguồn và giới hạn |
| Thiếu log thành đúng, ca mở thành chờ 0 | đối soát và báo phần chưa rõ/tuổi mở/bao phủ riêng |
| Không có người nhận hoặc bản sửa rõ | giữ nhật ký, trách nhiệm, phiên bản và điều kiện xem lại |

Một review hữu ích nối được câu hỏi với nguồn, ví dụ, phát hiện và hành động có người nhận. Walkthrough giúp làm lộ cách hiểu, inspection giúp tìm sai lệch có hệ thống, còn chuyên gia cung cấp góc nhìn và căn cứ đúng phần việc. Kết luận chỉ có giá trị trong phạm vi đã xem và tiếp tục được duy trì qua sửa đổi, kiểm tra lại và bằng chứng thực thi.
