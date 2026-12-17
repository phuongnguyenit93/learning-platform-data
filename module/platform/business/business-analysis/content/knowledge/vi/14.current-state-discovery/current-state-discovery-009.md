# Xác nhận mô hình As-Is bằng walkthrough với người thực hiện

Một mô hình As-Is có thể được vẽ rõ nhưng vẫn thiếu bước làm thật, nhầm trạng thái hoặc bỏ nhánh trả lại. Walkthrough là buổi **đi qua mô hình bằng các trường hợp cụ thể** với người thực hiện và nguồn liên quan, để kiểm tra mô hình phản ánh hiện trạng đến đâu.

Mục tiêu là xác minh cách công việc đang diễn ra, không phải ép người tham gia đồng ý với sơ đồ hoặc sửa mọi bước thành quy trình mong muốn. Trong module BUSINESS_ANALYSIS, walkthrough giúp củng cố BPMN hiện trạng, quy tắc, mô hình thông tin, đặc tả và dữ liệu đối soát trước khi phân tích chênh lệch hay lựa chọn thay đổi.

Sau bài học, bạn có thể:

- Chuẩn bị ranh giới, bản mô hình, người tham gia và hồ sơ phù hợp.
- Điều phối đi qua từng bước dựa trên hành động và dấu vết.
- Phân biệt mô hình sai, hiện trạng vi phạm quy tắc và phần chưa đủ bằng chứng.
- Ghi phát hiện, cập nhật mô hình và xác nhận lại phần đã thay đổi.
- Bàn giao mức xác minh cùng giới hạn, thay vì chỉ một dòng “đã được người dùng đồng ý”.

## 1. Walkthrough xác nhận điều gì?

Có ít nhất ba câu hỏi khác nhau:

| Câu hỏi | Ý nghĩa | Nguồn phù hợp |
|---|---|---|
| Mô hình có mô tả đúng cách đang làm không? | Tính đúng của mô hình hiện trạng trong phạm vi | Người thực hiện, quan sát, hồ sơ, nhật ký |
| Cách đang làm có tuân thủ quy tắc không? | Đối chiếu hiện trạng với điều phải theo | Quy tắc có hiệu lực và nguồn có thẩm quyền, cùng dấu vết thực tế |
| Cách làm này có nên được giữ hoặc đổi không? | Quyết định về trạng thái tương lai | Nhu cầu, tác động, phương án, chi phí và người có quyền quyết định |

Một người xác nhận “đúng là tôi đã làm như vậy” trả lời câu đầu trong phạm vi trải nghiệm của họ, chưa tự trả lời hai câu sau. Một chủ quy trình có thể xác nhận quy tắc, nhưng chưa tự chứng minh mọi hồ sơ thực tế đều tuân thủ.

### Không xóa sai lệch khỏi As-Is

Nếu bằng chứng cho thấy phiếu đã được giao sai cấp, mô hình As-Is cần giữ hành vi hoặc chú thích điều kiện đã quan sát, đồng thời ghi phát hiện vi phạm. Không sửa thành giao đúng như thể việc đó đã xảy ra.

Ngược lại, một lời kể về cách làm khác chưa tự đủ để thêm nhánh như sự thật phổ biến. Ghi nguồn, trường hợp và mức chưa biết; kiểm tra tiếp nếu nó ảnh hưởng quyết định.

## 2. Khi nào nên thực hiện?

Walkthrough có ích sau khi có một bản mô hình nháp đủ để người tham gia cùng đi qua, trước khi sử dụng nó làm căn cứ chốt vấn đề, phân tích chênh lệch hoặc đặc tả thay đổi. Có thể thực hiện nhiều vòng cho các phần khác nhau.

Không phải đợi sơ đồ đẹp và đầy đủ mọi chi tiết. Một bản nháp có ký hiệu/cách đọc được giải thích và câu hỏi rõ thường phù hợp hơn một bản hoàn thiện hình thức nhưng người viết không muốn sửa.

Cũng không nên tổ chức khi chưa biết hỏi gì hoặc chỉ cần người tham gia đọc nguyên một tài liệu dài. Cần lựa chọn ranh giới và trường hợp có mục đích.

### Đơn vị xác minh phải rõ

Buổi làm việc có thể xác minh một nhánh, một vai trò, một nhóm hồ sơ hoặc cả đoạn quy trình. Kết quả phải nêu phạm vi đó. Không dùng việc đi qua hai hồ sơ ca A để gọi mô hình toàn tổ chức đã được kiểm chứng.

## 3. Chuẩn bị đầu vào

### 3.1. Gói chuẩn bị tối thiểu

| Nội dung | Điều cần có |
|---|---|
| Mục tiêu | Quyết định nào cần dùng mô hình sau walkthrough? |
| Ranh giới | Đối tượng, điểm đầu/cuối, hệ thống/vai trò và kỳ khảo sát |
| Bản mô hình | Mã, phiên bản, trạng thái, nguồn và phần chưa xác nhận |
| Hồ sơ/trường hợp | Mã liên hệ, dữ kiện, mốc và dấu vết phù hợp câu hỏi |
| Quy tắc đối chiếu | Nguồn và phạm vi điều phải theo, tách khỏi hiện trạng |
| Câu hỏi ưu tiên | Những chỗ có thể làm đổi luồng, trách nhiệm, trạng thái hoặc số liệu |
| Cách ghi kết quả | Phát hiện, bằng chứng, cập nhật, câu hỏi và người theo dõi |
| Điều kiện tham gia | Lịch, công cụ, khả năng tiếp cận và cách dùng thông tin |

Nếu dùng hồ sơ có thông tin không phục vụ câu hỏi, chọn phần cần thiết hoặc hình thức phù hợp với phạm vi được phép. Dữ liệu giả lập giúp kiểm tra logic, nhưng không thay bằng chứng một tổ chức thật đã làm như vậy.

### 3.2. Chọn trường hợp để thử nhiều nhánh

Có thể cân nhắc:

- Hồ sơ đi thuận lợi.
- Đầu vào không hợp lệ.
- Thiếu chứng từ và phải bổ sung.
- Đúng ngưỡng tiền hoặc điều kiện biên khác.
- Có giao lại, sửa dữ kiện hoặc xử lý ngoài công cụ chính.
- Còn đang chờ ở thời điểm quan sát.
- Trường hợp người tham gia nói mô hình chưa bao phủ.

Không cần mọi buổi đi qua hết tất cả. Chọn theo rủi ro hiểu sai và phần mô hình cần dùng. Ghi nhánh/tình huống chưa được kiểm tra để có kế hoạch bổ sung hoặc giới hạn kết luận.

## 4. Chọn người theo trải nghiệm và loại xác nhận

| Vai trò | Đóng góp |
|---|---|
| Người trực tiếp thực hiện | Mô tả hành động, thông tin, công cụ và ngoại lệ thực tế |
| Người bàn giao trước/sau | Kiểm tra đầu vào, đầu ra và điểm chuyển trách nhiệm |
| Người hiểu dữ liệu/nhật ký | Giải thích mã, trạng thái, thời điểm và mức đầy đủ của nguồn |
| Chủ quy trình/quy tắc theo phân quyền | Xác nhận ranh giới, quy tắc và xử lý nội dung thuộc thẩm quyền |
| BA/người điều phối | Hỏi, giữ ranh giới, liên kết bằng chứng và tổng hợp mô hình |
| Người ghi nhận nếu cần | Ghi phát hiện và trạng thái để không mất nội dung khi thảo luận |

Không chỉ mời người quản lý rồi cho rằng họ thay mọi trải nghiệm. Một người có thể giữ nhiều vai trò; vẫn cần rõ họ xác nhận cách làm trực tiếp hay quy tắc.

Nếu có chênh lệch quyền lực khiến người thực hiện khó nói, có thể đi qua riêng trước hoặc cho ghi nhận cá nhân rồi tổng hợp. Không coi im lặng trước quản lý là đồng ý với mọi bước.

Người tham gia cũng cần biết buổi làm việc tập trung hiểu công việc và nguồn, không mặc định dùng một ca lỗi để đánh giá cá nhân. Điều đó không làm mất việc ghi nhận đúng sai lệch; nó giúp tìm cơ chế thay vì dừng ở phán xét con người.

## 5. Điều phối đi qua từng bước

### 5.1. Xác nhận cùng một phạm vi và trường hợp

Mở đầu bằng mục tiêu, phiên bản mô hình, hồ sơ và mốc chốt. Hỏi người tham gia có trực tiếp biết phần nào, nguồn nào còn cần người khác giải thích.

Nêu quy ước: tách điều đã làm, điều theo quy định và đề xuất cải tiến. Những câu hỏi ngoài phạm vi được ghi để xem lại cuối buổi, không làm cuộc trao đổi mất mục tiêu hoặc bị bỏ quên.

### 5.2. Hỏi từ sự kiện đến bằng chứng

Với mỗi bước, có thể hỏi:

1. Điều gì khiến bước này bắt đầu, mã hồ sơ/lượt nào liên quan?
2. Ai thực hiện hoặc nguồn nào tạo sự kiện?
3. Lúc đó họ có dữ liệu và trạng thái gì?
4. Họ mở công cụ nào, thực hiện hành động nào?
5. Điều kiện nào quyết định bước tiếp theo; đã dùng căn cứ gì?
6. Kết quả được ghi ở đâu, người/bên nào nhận?
7. Nếu không làm tiếp được hoặc kết quả khác, điều gì thực sự xảy ra?

Đừng hỏi theo cách gợi đáp án như “sau đó anh/chị luôn kiểm tra đầy đủ rồi mới gửi, đúng không?”. Có thể hỏi “với phiếu này, sau khi nhận anh/chị làm gì tiếp, nguồn nào cho thấy việc đó?”.

### 5.3. Kiểm tra điểm bàn giao

Hỏi cả bên gửi và bên nhận khi cần. “Tôi đã gửi” chưa tự là “người nhận đã được giao”; một ô có tên người chưa chắc là sự kiện giao. Cần nghĩa, mã liên hệ và nguồn xác nhận phù hợp.

Nếu công cụ chính không giữ bước, tìm cách người dùng thực hiện qua thư, bảng tính hoặc thao tác khác. Ghi đó là hiện trạng có nguồn, chưa tự quyết định cần giữ hay bỏ.

### 5.4. Cho phép dừng ở phần chưa biết

Khi nguồn không đủ, ghi câu hỏi cùng tác động. Không ép người tham gia chọn một lời giải thích chỉ để sơ đồ không còn ô trống. Một hành động “kiểm tra nguồn mốc bắt đầu với chủ ứng dụng” có ích hơn một mốc được đoán.

Không sửa mọi câu ngay trong buổi nếu có thể làm mất thời gian xác minh nội dung. Ghi phát hiện, đánh dấu trên mô hình và đọc lại ý nghĩa trước khi kết thúc; sửa hình thức sau theo bản ghi.

## 6. Phân loại phát hiện để sửa đúng việc

| Loại phát hiện | Ví dụ | Cách xử lý |
|---|---|---|
| Mô hình thiếu/sai so với bằng chứng | Không có nhánh trả lại dù hồ sơ có trả/bổ sung | Sửa mô hình As-Is, giữ nguồn và phạm vi |
| Hiện trạng trái quy tắc | Đúng 20 triệu đủ hồ sơ nhưng giao trưởng bộ phận | Giữ hành vi thực, ghi vi phạm, khảo sát nguyên nhân/tác động |
| Thuật ngữ hoặc sự kiện chưa rõ | “Đã duyệt” thực ra chỉ là đã giao | Làm rõ glossary và tên trạng thái/mốc |
| Nguồn mâu thuẫn | Bảng hiện tại khác lịch sử sự kiện | Đối chiếu đơn vị, phiên bản, mốc và cách cập nhật |
| Thiếu bằng chứng | Không có mốc hoặc chưa biết ai thực hiện | Câu hỏi có chủ đề, nguồn/người có thể trả lời |
| Đề xuất tương lai | Muốn tự động nhắc hoặc đổi cấp | Giữ riêng nhu cầu/ý tưởng, chưa đưa vào As-Is như đã có |
| Vấn đề phạm vi | Người đọc đang hiểu kết thúc ở thanh toán trong khi mô hình chỉ đến giao | Xác nhận lại ranh giới và tên mô hình |

Một phát hiện có thể liên quan nhiều loại. Cần chỉ rõ phần mô hình phải sửa và phần hiện trạng cần xử lý; không gộp thành “sửa quy trình” mà chưa biết đối tượng thay đổi.

### Mẫu ghi phát hiện

Mỗi mục có thể gồm mã, vị trí mô hình, phát biểu, nguồn/trường hợp, quy tắc đối chiếu, tác động, trạng thái, người theo dõi và mốc nếu đã thống nhất. Nêu mức bằng chứng, không chỉ gắn nhãn “đúng/sai”.

Ví dụ: “Nhánh M-04 đang ghi trả lại là kết thúc toàn hồ sơ. P04 có cùng mã gửi lại sau bổ sung và giao lần đầu, nên mô hình cần vòng liên hệ trong phạm vi theo dõi hồ sơ đến giao. Chưa xác nhận các loại gửi lại khác.”

## 7. Tình huống giả lập phiếu đề nghị chi

### 7.1. Quy tắc bắt buộc

1. **Trước tiên kiểm tra số tiền phải là số nguyên dương.** Giá trị thiếu, 0, âm hoặc có phần thập phân chưa đủ điều kiện.
2. Nếu số tiền hợp lệ nhưng **thiếu chứng từ**, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ, đủ chứng từ và **dưới 20.000.000 đồng** do trưởng bộ phận duyệt.
4. Phiếu hợp lệ, đủ chứng từ và **từ 20.000.000 đồng** do giám đốc duyệt.
5. Cần đo **thời gian chờ** và **tỷ lệ sai cấp**.

Đúng 20 triệu đủ hồ sơ thuộc giám đốc. Phiếu 25 triệu thiếu hồ sơ phải trả lại, chưa chọn cấp. Không làm tròn ngầm số không nguyên để cho đi tiếp.

Bài chưa có danh mục chứng từ, người giữ vai trò, ủy quyền hoặc đầy đủ hành vi sửa/gửi lại. Các dữ kiện bổ sung sau chỉ mô tả các trường hợp giả lập để thực hành walkthrough.

### 7.2. Ranh giới buổi làm việc

Mục tiêu là xác minh đoạn **từ nhận phiếu đến giao cấp lần đầu**, giữ nhánh tiền sai và vòng bổ sung của cùng hồ sơ khi có bằng chứng. Phần bắt đầu xử lý được liên hệ để đo chờ. Quyết định duyệt, thanh toán và hạch toán chưa thuộc phạm vi.

Mốc quan sát là **10:30 cùng ngày**, các thời điểm cùng múi giờ. Nguồn xác nhận mã phiếu ổn định và trạng thái các trường hợp được nêu. Đây là dữ liệu luyện tập, không đại diện một tổ chức thật.

## 8. Thực hành: walkthrough một mô hình nháp

### Đề bài

Bản nháp As-Is có các nội dung:

| Mã | Nội dung mô hình nháp |
|---|---|
| M1 | Điểm bắt đầu: nhận phiếu đã hợp lệ và đủ chứng từ |
| M2 | Mọi phiếu không quá 20 triệu giao trưởng bộ phận, trên 20 triệu giao giám đốc |
| M3 | Nếu thiếu hồ sơ thì trả lại và kết thúc toàn bộ hồ sơ, không có quan hệ gửi lại |
| M4 | Điểm cuối “đã giao” được đặt tên “đã duyệt và hoàn tất” |
| M5 | Mô hình chỉ có các đường đến kết thúc; không ghi hồ sơ đang mở ở mốc chốt |
| M6 | Ghi chú: mọi sai cấp là do người tiếp nhận chưa được đào tạo; chưa có nguồn kiểm chứng |

Trong buổi đi qua hồ sơ, người thực hiện và nguồn sự kiện cung cấp:

| Phiếu | Dữ kiện đã xác nhận | Kết quả/lịch sử |
|---|---|---|
| P01 | 19.000.000 đồng, đủ chứng từ | Giao đầu trưởng bộ phận 09:00; bắt đầu lượt đó 09:15 |
| P02 | 20.000.000 đồng, đủ chứng từ | Thực tế giao đầu trưởng bộ phận 09:05; bắt đầu lượt đó 09:25; sau đó được chuyển lại đúng cấp, chưa có mốc bắt đầu ở cấp đúng trong mẫu |
| P03 | 0 đồng | Tiếp nhận kiểm tra tiền không hợp lệ và phản hồi; chưa chọn/giao cấp |
| P04 | 25.000.000 đồng | Đầu tiên thiếu chứng từ, trả lại 09:20; cùng mã gửi lại 10:00; đủ hồ sơ 10:02; giao đầu giám đốc 10:05; bắt đầu 10:25 |
| P05 | 18.000.000 đồng, đủ chứng từ | Giao đầu trưởng bộ phận 09:30; nguồn xác nhận đến 10:30 vẫn chưa bắt đầu |

Nguồn trích đã đủ các sự kiện được nêu trong phạm vi bài, không có dòng trùng. Chưa có nguyên nhân P02 sai hoặc lý do P05 chưa bắt đầu. Chưa có thẩm quyền thay đổi các quy tắc đã cho.

Hãy thực hiện:

1. Chọn thứ tự đi qua hồ sơ và giải thích nhánh nào mỗi hồ sơ kiểm tra.
2. Viết ít nhất tám câu hỏi trung tính để đi qua vai trò, dữ liệu, hành động và bằng chứng.
3. Với M1–M6, phân loại lỗi mô hình, hiện trạng trái quy tắc hoặc giả thuyết chưa có căn cứ.
4. Mô tả cách cập nhật As-Is và cách giữ riêng quy tắc chuẩn; chú ý P02 không được xóa khỏi hiện trạng.
5. Lập bản ghi phát hiện có nguồn, tác động và bước tiếp theo.
6. Tính chờ lượt đầu và sai cấp trong mẫu; báo riêng lượt đang chờ và giới hạn.
7. Viết phạm vi xác nhận cuối buổi, câu hỏi còn mở và điều chưa được gọi là đã chấp nhận.

## 9. Tự đối chiếu: cách điều phối

Có thể bắt đầu P01 để thống nhất cách đọc và nghĩa sự kiện; tiếp P03 để thử nhánh đầu vào sai; P04 để đi qua trả lại/gửi lại; P02 để tách cách đang làm khỏi quy tắc; P05 để kiểm tra trạng thái còn mở. Thứ tự khác vẫn phù hợp nếu giải thích được mục đích và giữ thời gian cho các nhánh quan trọng.

Các câu hỏi trung tính có thể là:

- Với phiếu này, sự kiện nào cho biết đã vào phạm vi tiếp nhận?
- Lúc kiểm tra tiền, người thực hiện có giá trị/đơn vị và công cụ nào?
- Khi số tiền 0, bước thực tế tiếp theo và nguồn ghi kết quả là gì?
- Dữ kiện nào cho biết hồ sơ thiếu hay đủ tại thời điểm tương ứng?
- Sau trả P04, người đề nghị nhận thông tin gì và lần gửi lại liên hệ bằng mã nào?
- Cấp P02 đã được chọn/giao theo thao tác hoặc cơ chế nào, có nguồn nào xác nhận?
- “Bắt đầu” của lượt là hành động nào, ai/nguồn nào tạo mốc?
- Khi P05 chưa bắt đầu, người theo dõi biết bằng cách nào và ai tiếp nối công việc?
- Khi giao lại P02, lịch sử được giữ ở đâu; tên hiện tại có ghi đè không?
- Phần nào người tham gia đã trực tiếp làm, phần nào cần người khác hoặc nguồn khác kiểm tra?

Không hỏi “P02 chắc do thiếu đào tạo phải không?” hoặc “nếu mọi người không phản đối thì coi M6 đúng”. Những câu đó đẩy giả thuyết thành kết luận mà không có bằng chứng.

## 10. Tự đối chiếu: sửa mô hình và giữ bằng chứng

| Mục | Phát hiện | Cách cập nhật |
|---|---|---|
| M1 | Điều kiện bắt đầu loại mất P03 và phần thiếu hồ sơ của P04 | Bắt đầu từ tiếp nhận dữ kiện, đặt kiểm tra tiền và chứng từ trong luồng |
| M2 | Quy tắc nháp dùng “không quá/trên” trái dữ kiện “dưới/từ”; P02 thực tế giao sai | Giữ quy tắc chuẩn riêng; As-Is ghi hành vi P02 có nguồn, chưa khái quát mọi phiếu đúng ngưỡng đều sai |
| M3 | P04 có vòng bổ sung cùng mã, không kết thúc toàn hồ sơ tại trả lại theo ranh giới đã chọn | Bổ sung liên hệ trả–gửi lại–kiểm tra lại theo trường hợp; giữ phần chưa biết về các dạng gửi lại khác |
| M4 | Giao chưa đồng nghĩa quyết định duyệt hoặc thanh toán | Đặt tên đúng sự kiện/kết quả giao; đánh dấu phần ngoài ranh giới |
| M5 | P05 đang mở, chưa có kết thúc bắt đầu xử lý | Ghi vị trí/trạng thái tại mốc quan sát, không vẽ như đã hoàn tất |
| M6 | Nguyên nhân do đào tạo chưa được chứng minh | Chuyển thành giả thuyết nếu cần giữ, có câu hỏi/nguồn; không coi là thuộc tính hiện trạng đã xác nhận |

M2 cần sửa ở **hai lớp**: mô tả quy tắc nháp sai nghĩa và thực tế P02 vi phạm quy tắc đúng. Không sửa một mũi tên thành giám đốc rồi tuyên bố As-Is đã tuân thủ. Nếu chưa biết cơ chế chung, mô hình tổng quan có thể dùng bước “xác định/giao cấp thực tế” cùng ghi chú trường hợp sai và câu hỏi chi tiết.

### Bản ghi phát hiện mẫu

| Mã | Nguồn/phạm vi | Phát hiện và tác động | Việc tiếp theo |
|---|---|---|---|
| F01 | P03, M1 | Mô hình bỏ đầu vào không hợp lệ nên chưa mô tả bước kiểm tra đã thực hiện | Sửa điểm đầu/nhánh, xác nhận tên phản hồi và ranh giới sửa/gửi lại |
| F02 | P04, M3 | Trả lại không là kết thúc toàn hồ sơ trong trường hợp theo dõi đến giao đầu | Bổ sung vòng liên hệ và nguồn trạng thái; xác nhận phần gửi lại trong phạm vi |
| F03 | P02, quy tắc ngưỡng | Một ca giao sai cấp tại đúng 20 triệu; ảnh hưởng phân tích hiện trạng | Đi qua thao tác/cơ chế và dấu vết, chưa kết luận nguyên nhân đào tạo |
| F04 | P05, M5 | Mô hình chỉ giữ kết thúc bỏ trạng thái còn chờ | Ghi mốc chốt và dữ liệu còn mở, làm rõ người theo dõi/trách nhiệm |
| F05 | M4 và nguồn giao | Tên kết thúc vượt bằng chứng từ giao sang đã duyệt | Sửa nghĩa, liên kết glossary; nếu cần mở phạm vi phải thêm nguồn/đầu mối |

Vai trò theo dõi, người xác nhận và mốc cụ thể cần được thống nhất trong nhiệm vụ thật. Bảng minh họa không tự phân công cho một người vắng mặt.

## 11. Tự đối chiếu: chỉ số và giới hạn

Định nghĩa làm việc:

- **Chờ lượt giao đầu:** thời điểm người được giao bắt đầu xử lý trừ thời điểm giao lượt đó, theo thời gian trôi qua. Lượt chưa bắt đầu báo riêng tuổi chờ tại mốc chốt.
- **Tỷ lệ sai cấp giao đầu:** số phiếu hợp lệ, đủ chứng từ có cấp giao đầu khác cấp chuẩn, chia tổng phiếu hợp lệ, đủ chứng từ đã giao đầu trong cùng tập, nhân 100%.

Phiếu sai tiền hoặc thiếu chứng từ chưa giao không thuộc mẫu số này. Mẫu số bằng 0 thì báo chưa có dữ liệu để tính. Mỗi phiếu tính một lần; giao lại/lần gửi lại không tự tạo phiếu mới.

Trong mẫu, P01, P02, P04 và P05 đủ điều kiện tại lần giao đầu. P04 đã bổ sung đủ trước giao, nên khác một phiếu được giao khi vẫn còn thiếu hồ sơ.

```text
Tỷ lệ sai cấp giao đầu = 1 / 4 × 100% = 25%

Chờ đã quan sát đủ:
  P01 = 09:15 − 09:00 = 15 phút
  P02 = 09:25 − 09:05 = 20 phút
  P04 = 10:25 − 10:05 = 20 phút
Trung bình ba lượt đã bắt đầu = 55 / 3 ≈ 18,33 phút

P05 tuổi chờ = 10:30 − 09:30 = 60 phút
```

P05 vẫn thuộc mẫu số sai cấp vì đã giao và biết đúng/sai cấp, nhưng chưa có thời gian chờ hoàn tất. Báo một lượt còn chờ ít nhất 60 phút, không tính 0 hoặc giả định đã bắt đầu lúc 10:30. P03 không thuộc tập đủ điều kiện đã giao.

Chờ P02 là lượt đầu dù cấp sai; chưa có dữ kiện để đo đến khi giám đốc bắt đầu sau chuyển lại. Khoảng bổ sung P04 cũng không nằm trong chờ sau giao; nếu cần đo toàn hành trình phải có điểm đầu và định nghĩa riêng.

Các số chỉ mô tả mẫu giả lập. Walkthrough kiểm tra mô hình và phép hiểu, không tự biến mẫu thành tỷ lệ toàn kỳ hoặc chứng minh nguyên nhân. SQL có thể tái lập trên nguồn phù hợp sau khi xác nhận đơn vị, khóa, mốc và phạm vi; không dùng bảng hiện tại đã ghi đè lịch sử thay giao đầu.

## 12. Kết thúc, cập nhật và xác nhận lại

### 12.1. Đọc lại phần quan trọng ngay cuối buổi

Tóm tắt:

- Những nhánh và sự kiện có bằng chứng trong phạm vi đã đi qua.
- Những chỗ mô hình phải sửa.
- Hiện trạng khác quy tắc và nguyên nhân còn chưa biết.
- Các câu hỏi, nguồn/người cần kiểm tra và phần chịu ảnh hưởng.
- Quyết định nào được phép đưa ra và phần nào chưa được xác nhận.

Cho người tham gia kiểm tra cách hiểu của BA, không ép họ chấp nhận một phát biểu rộng hơn trải nghiệm hoặc thẩm quyền. “Tôi biết đúng P04” không tự thành “mọi hồ sơ toàn công ty đều đi vòng này”.

### 12.2. Sửa có phiên bản và truy vết

Cập nhật mô hình theo bản ghi phát hiện, giữ liên kết nguồn và đánh dấu phần còn mở. Kiểm tra các thay đổi có ảnh hưởng glossary, quy tắc, trạng thái, dữ liệu hoặc chỉ số không.

Gửi/trao đổi lại đúng phần cần xem, nhất là các cập nhật làm đổi ý nghĩa. Nếu một nhánh mới chưa có đủ bằng chứng hoặc cần vai trò khác, tổ chức xác minh bổ sung theo mục tiêu. Không tự gắn nhãn đã xác nhận chỉ vì bản sửa đã được gửi.

### 12.3. Ghi phạm vi xác nhận

Một bản ghi phù hợp cho bài có thể là:

> Mô hình được đối chiếu với năm trường hợp P01–P05 và các sự kiện được cung cấp đến 10:30. Đã xác minh nhánh tiền sai, một vòng bổ sung cùng mã, giao đầu, ca đúng ngưỡng giao sai và lượt còn chờ. Cần cập nhật M1–M5; nguyên nhân M6 chưa có bằng chứng. Chưa khảo sát quyết định duyệt, thanh toán, mọi kênh/ca hoặc mức phổ biến toàn kỳ.

Phải ghi người/nguồn xác nhận phần nào trong công việc thật. Không gọi đây là chấp thuận cho phép tiếp tục duyệt sai hoặc thay quy tắc. Xác nhận mô hình As-Is không hợp thức hóa vi phạm đã phát hiện.

## 13. Áp dụng nguyên tắc với các kịch bản khác

Trong hoàn tiền giả lập, đơn 900.000 đồng có hai khoản 300.000 và 200.000 đồng, yêu cầu thứ hai gửi trùng. Walkthrough cần hỏi người thực hiện đang đi qua lần nhận, yêu cầu hay giao dịch. Nếu sổ đã đối soát đầy đủ xác nhận đúng hai giao dịch thành công và không có khoản/điều chỉnh khác, tổng hoàn là 500.000 đồng, phần giá trị đơn chưa hoàn là 400.000 đồng theo phép trừ.

Không cho mô hình “ba lần nhận → ba lần hoàn” đi qua chỉ vì mỗi dòng có số tiền. Cần định danh, trạng thái và bằng chứng tiền ra. Nếu phát hiện hoàn trùng, phải sửa và kiểm chứng lại ca bị lọt trước khi gọi khả năng đã đáp ứng; một cuộc họp đồng ý không thay bằng chứng.

Với API giao hàng, đi qua cặp mã vận đơn–mã sự kiện, thời điểm nghiệp vụ/nhận và các bản tin trùng, sai thứ tự hoặc chưa có ở đích. Không dùng tổng số dòng bằng nhau để xác nhận đầy đủ. Không suy từ sự kiện chưa nhận tại mốc chốt ra thất lạc vĩnh viễn khi chưa có độ trễ và nguồn kiểm tra phù hợp.

Những ví dụ độc lập không cộng vào số liệu phiếu chi. Chúng nhấn mạnh vai trò của walkthrough: đi qua **đúng đối tượng và bằng chứng**, không chỉ đi theo mũi tên đã vẽ.

## 14. Kiểm tra trước khi dùng As-Is làm căn cứ tiếp theo

- Phiên bản, ranh giới, đơn vị và nguồn của mô hình có rõ không?
- Người tham gia có trực tiếp biết các nhánh, và quyền xác nhận đã được phân biệt chưa?
- Các trường hợp sai/thiếu/làm lại/còn mở có được cân nhắc không?
- Mỗi bước đã có câu trả lời về tác nhân, dữ liệu, hành động, kết quả và nguồn chưa?
- Mô hình sai và hiện trạng vi phạm quy tắc có được tách rõ không?
- Giả thuyết nguyên nhân hoặc ý tưởng tương lai có bị ghi như hiện trạng đã xác nhận không?
- Các trạng thái và mốc có giữ đúng nghĩa, không vượt bằng chứng không?
- Phát hiện có tác động, người theo dõi và việc xác minh tiếp không?
- Bản sửa đã được kiểm tra lại đúng phần thay đổi, với phạm vi xác nhận trung thực chưa?

Walkthrough dùng được giúp BA và người thực hiện kiểm tra cùng một trường hợp qua từng hành động, điều kiện và kết quả. Khi mô hình được cập nhật bằng bằng chứng và giữ rõ giới hạn, nó trở thành cơ sở đáng dùng hơn cho phân tích chênh lệch, đặc tả và lựa chọn thay đổi.