# Phỏng vấn cá nhân và đào sâu ví dụ thực tế

Trong phỏng vấn, câu “chúng tôi xử lý theo quy trình” thường chưa đủ để BA hiểu công việc. Cần biết một giao dịch cụ thể đã đi qua ai, được kiểm tra bằng thông tin nào, khi có ngoại lệ thì làm gì và bằng chứng nằm ở đâu. Ví dụ thực tế giúp chuyển mô tả khái quát thành dữ kiện có thể đối chiếu, đồng thời làm lộ những phần người thực hiện đã quen đến mức không chủ động kể ra.

Bài học thuộc chương **Kỹ thuật khảo sát** của module **BUSINESS_ANALYSIS**. Phỏng vấn cá nhân tạo đầu vào cho BPMN, DMN, Fit–Gap, đặc tả, nghiệm thu và đối soát SQL. Nó cũng giúp hiểu trách nhiệm giữa các hệ thống, căn cứ đánh giá nhà cung cấp và cách xác định giá trị sau thay đổi.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Chọn mục tiêu và người tham gia phù hợp cho một phiên phỏng vấn cá nhân.
- Dẫn người tham gia qua một giao dịch từ đầu đến cuối.
- Đặt câu hỏi trung tính để làm rõ quy tắc, dữ liệu, bàn giao và ngoại lệ.
- Phân biệt lời kể, quan sát, giả thuyết và quyết định có hiệu lực.
- Tổng hợp kết quả với nguồn, giới hạn và việc xác minh tiếp theo.

## 2. Khi nào phỏng vấn cá nhân hữu ích?

Phỏng vấn cá nhân tạo không gian để hiểu sâu góc nhìn và kinh nghiệm của một người. Nó phù hợp khi BA cần tìm hiểu một vai trò, theo một ngoại lệ hoặc chuẩn bị thông tin trước khi các bên cùng rà soát.

| Nhu cầu tìm hiểu | Phỏng vấn có thể giúp gì? | Cần bổ sung điều gì khi cần? |
|---|---|---|
| Hiểu thao tác của một vai trò | Tình huống, trình tự, lý do chọn cách làm. | Quan sát, tài liệu và dấu vết giao dịch. |
| Tìm điểm gây khó | Khó khăn, công việc sửa lại và tác động được người tham gia trải nghiệm. | Dữ liệu tần suất và phạm vi ảnh hưởng. |
| Làm rõ quy tắc ngầm | Điều kiện người làm đang dùng để quyết định. | Nguồn chính thức và người đủ quyền xác nhận. |
| Phân tích ngoại lệ | Cách phát hiện, phối hợp và khôi phục một ca cụ thể. | Ý kiến các bên khác và nhật ký liên quan. |
| Chuẩn bị workshop | Thu các cách hiểu riêng trước khi cùng so sánh. | Tình huống phân biệt và cơ chế ra quyết định. |

Một người kể rõ công việc của mình chưa đại diện cho toàn bộ đơn vị. Phỏng vấn cũng chưa tự chứng minh dữ liệu đầy đủ hoặc một nguyên nhân đúng. BA cần biết điều gì người đó trực tiếp trải nghiệm, điều gì họ nghe lại và phần nào phải tìm nguồn khác.

## 3. Chuẩn bị phiên theo một quyết định cụ thể

Trước phiên, ghi mục tiêu bằng thông tin cần thu và mục đích sử dụng. Ví dụ: “Làm rõ cách người kiểm tra xử lý một phiếu thiếu chứng từ đến khi gửi lại, để mô hình hóa trách nhiệm, trạng thái và dữ liệu liên kết.”

Cần chuẩn bị:

- Vai trò người được phỏng vấn và phần công việc họ trực tiếp biết.
- Phạm vi, thời lượng dự kiến và kết quả cần có.
- Thông tin đã biết, quy tắc có hiệu lực và câu hỏi còn mở.
- Một giao dịch mẫu hoặc đề nghị người tham gia chọn ví dụ được phép dùng.
- Dàn câu hỏi theo chủ đề, cùng câu đào sâu có thể cần.
- Cách ghi chép, ghi âm nếu có, nơi lưu và cách gửi lại xác nhận đã thống nhất.

Chọn ví dụ có mục đích. Một ca thuận cho biết đường đi thông thường; một ca bị trả lại hoặc xử lý lại giúp thấy ngoại lệ; một ca đúng ngưỡng giúp làm rõ ranh giới. Nếu dùng dữ liệu giả lập, ghi rõ để không biến kết quả của bài tập thành bằng chứng vận hành thật.

### 3.1. Một dàn 45 phút minh họa

| Khoảng thời gian | Nội dung | Kết quả cần hướng tới |
|---|---|---|
| 0–5 phút | Mục đích, vai trò, phạm vi và cách ghi nhận. | Người tham gia hiểu điều cần trao đổi. |
| 5–10 phút | Tổng quan công việc và chọn ví dụ. | Có một đối tượng, tình huống và điểm bắt đầu cụ thể. |
| 10–30 phút | Đi qua giao dịch, đào sâu các điểm quyết định và bàn giao. | Luồng, dữ liệu, ngoại lệ và câu hỏi mới. |
| 30–38 phút | Đối chiếu một tình huống khác hoặc ca ranh giới. | Phân biệt quy tắc với thói quen của ca đầu. |
| 38–45 phút | Đọc lại nội dung quan trọng, giới hạn và việc tiếp theo. | Kết quả được kiểm tra ở mức phù hợp, việc mở có đầu mối. |

Đây là lịch gợi ý. Khi phát hiện vấn đề quan trọng, có thể điều chỉnh trọng tâm và để chủ đề ít ưu tiên sang phiên sau. Đừng đọc hết danh sách câu hỏi bằng mọi giá mà bỏ qua dữ kiện vừa xuất hiện.

## 4. Mở đầu để người tham gia biết mình cần đóng góp gì

Có thể mở đầu ngắn:

> Tôi muốn hiểu cách anh/chị thực hiện khâu kiểm tra và trả lại bổ sung, đặc biệt khi hồ sơ chưa đầy đủ. Ta sẽ đi qua một phiếu cụ thể, tách cách đang làm khỏi đề xuất thay đổi. Tôi ghi chú và đọc lại những điểm ảnh hưởng quy tắc; các câu hỏi ngoài phạm vi của anh/chị sẽ được ghi để tìm đúng đầu mối xác nhận.

Cần hỏi vai trò và phạm vi thực tế, kể cả khi BA đã có chức danh của người tham gia. Một người có thể kiêm nhiều việc hoặc chỉ làm một bước. Câu “anh/chị phụ trách cả quy trình đúng không?” dễ tạo đồng ý quá rộng; câu “ở phiếu này, anh/chị trực tiếp thực hiện bước nào?” cụ thể hơn.

Nếu có ghi âm, thực hiện theo điều kiện đã thống nhất và sự đồng ý phù hợp trước khi bắt đầu ghi. Bản ghi hỗ trợ kiểm tra nội dung; nó không tự làm lời kể thành quy định hay quyết định phê duyệt.

## 5. Đi từ kể chuyện đến dòng giao dịch

Một câu khởi đầu hữu ích: “Anh/chị có thể chọn một phiếu gần đây trong phạm vi được phép chia sẻ và đi qua từ lúc nhận đến khi bàn giao không?” Khi không thể dùng giao dịch thật, dùng tình huống giả lập đã chuẩn bị và nói rõ giới hạn.

Với từng bước, lần lượt làm rõ:

```text
Điều gì kích hoạt?
       ↓
Ai nhận dữ liệu gì và từ đâu?
       ↓
Người đó kiểm tra hoặc quyết định dựa vào điều kiện nào?
       ↓
Thực hiện trên công cụ hoặc kênh nào?
       ↓
Kết quả được lưu và chuyển cho ai?
       ↓
Nếu không đủ điều kiện hoặc có lỗi thì xử lý ra sao?
```

Không cần hỏi tất cả câu ở mọi bước. Chọn câu giúp lấp khoảng trống đang có. Sau một đoạn, BA có thể tóm tắt: “Tôi đang có ba bước và hai điểm chuyển. Xin kiểm tra tôi đã bỏ sót thao tác ngoài hệ thống nào không.”

### 5.1. Hỏi “đã xảy ra gì” trước “nên làm gì”

Người tham gia có thể nhanh chóng chuyển từ kể hiện trạng sang đề xuất. Cần ghi nhận đề xuất nhưng tách khỏi dữ kiện: “Tôi ghi mong muốn đó để phân tích. Quay lại phiếu này, lúc chưa có chức năng đề nghị, anh/chị đã xử lý bước tiếp theo thế nào?”

Nếu không tách, BA có thể vẽ mô hình hiện trạng bằng những bước chưa từng tồn tại. Ngược lại, cũng không nên bỏ đề xuất vì đang khảo sát hiện trạng; lưu nó cùng mục đích và tác động cần xem sau.

### 5.2. Hỏi bằng chứng mà không biến phiên thành chất vấn

Có thể hỏi: “Ở bước này, có trạng thái, thông báo hoặc dấu vết nào giúp chúng ta kiểm tra cách hiểu không?” Hoặc: “Nếu không có sẵn trong phiên, nguồn nào có thể cung cấp sau?”

Mục đích là tạo căn cứ cho phân tích, không phải yêu cầu người tham gia nhớ chính xác mọi thời điểm. “Không nhớ” hoặc “chưa có dữ liệu” là kết quả hợp lệ để ghi thành việc cần xác minh. Không lấp khoảng trống bằng suy đoán của BA.

## 6. Các nhóm câu hỏi đào sâu

| Chủ đề | Câu hỏi gợi ý | Đầu ra có thể hình thành |
|---|---|---|
| Trình tự | Sau khi nhận phiếu này, điều đầu tiên anh/chị làm là gì? Trước bước đó có ai xử lý không? | Luồng hiện trạng và điểm bắt đầu. |
| Quy tắc | Điều kiện nào khiến anh/chị chọn bước này? Nếu đúng mốc thì sao? | Quy tắc, bảng quyết định và ca biên. |
| Dữ liệu | Anh/chị dựa vào trường, chứng từ hoặc thông tin nào? Nguồn nào được coi là căn cứ? | Từ điển và yêu cầu dữ liệu. |
| Trách nhiệm | Ai làm bước tiếp theo, ai có quyền xác nhận và ai sửa khi sai? | Vai trò, bàn giao và câu hỏi thẩm quyền. |
| Ngoại lệ | Có lần nào bước đó không thực hiện được không? Xin đi qua một ca. | Luồng trả lại, gửi lại hoặc khôi phục. |
| Thời gian | Bắt đầu và kết thúc khoảng chờ ở sự kiện nào? Có nguồn ghi không? | Định nghĩa đo và khoảng trống dữ liệu. |
| Tác động | Ca này tạo thêm công việc cho ai, công việc gì và biết bằng cách nào? | Ảnh hưởng, giả thuyết giá trị và nhu cầu kiểm chứng. |
| Biến thể | Với kênh hoặc loại phiếu khác, bước nào thay đổi? | Phạm vi và khác biệt cần khảo sát thêm. |

### 6.1. Làm rõ tần suất

Các từ “thường”, “hay”, “rất lâu” phản ánh trải nghiệm nhưng chưa phải phép đo. Có thể hỏi: “Anh/chị đang nói về nhóm phiếu nào và khoảng thời gian nào? Có nguồn để kiểm tra số lượng không?”

Nếu người tham gia ước lượng, ghi rõ đó là ước lượng của họ cùng phạm vi. Không chuyển “có lẽ một nửa số ca tôi gặp” thành “tỷ lệ toàn hệ thống là 50%”.

### 6.2. Đào sâu lý do mà không ép nguyên nhân

Thay vì lặp câu “tại sao” theo giọng truy xét, có thể hỏi: “Điều gì khiến bước đó chưa thể tiếp tục?”, “Lúc đó còn thiếu thông tin nào?” hoặc “Bên nào đang chờ đầu vào từ đâu?”

Một nguyên nhân được kể cần được xem trong ngữ cảnh và đối chiếu nếu nó quyết định hướng giải pháp. Dừng ở câu trả lời đầu tiên có thể bỏ qua phụ thuộc phía trước; hỏi tiếp mà không có bằng chứng cũng không biến suy luận thành nguyên nhân đã xác nhận.

## 7. Tránh những cách hỏi làm lệch câu trả lời

| Câu hỏi dễ làm lệch | Vấn đề | Cách hỏi trung tính hơn |
|---|---|---|
| Có phải giám đốc làm mọi phiếu chậm không? | Cài sẵn người chịu lỗi và kết luận toàn bộ. | Trong phiếu này, các khoảng từ gửi đến bắt đầu xử lý nằm ở bước nào? |
| Anh/chị có muốn hệ thống tự động và dễ dùng không? | Gộp hai ý và dùng từ hầu như ai cũng đồng ý. | Công việc nào đang cần hỗ trợ? Xin mô tả một ca gây khó. |
| Phiếu 20 triệu thì trưởng bộ phận duyệt đúng không? | Gợi sẵn kết quả trái mốc được giao. | Theo quy tắc hiện hành, đúng 20 triệu và đủ điều kiện sẽ chuyển cấp nào? |
| Không có ai dùng email để bổ sung chứ? | Cách hỏi dễ làm người tham gia tránh nói ngoại lệ. | Chứng từ bổ sung đi qua những kênh nào, với phiếu này thì sao? |
| Chắc hệ thống có đủ nhật ký rồi? | Đưa giả định vào câu hỏi xác nhận. | Những sự kiện nào được lưu, ở nguồn nào; có mẫu để kiểm tra không? |

Câu hỏi mở giúp phát hiện thông tin; câu hỏi đóng hữu ích để kiểm tra một điểm cụ thể sau khi đã làm rõ. Không có quy tắc mọi câu đều phải mở. Quan trọng là tránh biến kết quả muốn nghe thành tiền đề của câu hỏi.

## 8. Tình huống xuyên suốt: đào sâu một phiếu thiếu chứng từ

### 8.1. Quy tắc bắt buộc

1. **Trước tiên kiểm tra số tiền là số nguyên dương**, theo đơn vị đồng.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, **trả lại bổ sung trước khi chọn cấp duyệt**.
3. Với phiếu hợp lệ và đủ chứng từ: **trưởng bộ phận** duyệt dưới 20.000.000 đồng; **giám đốc** duyệt từ 20.000.000 đồng.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

Đây là dữ kiện của tình huống, không phải các lựa chọn BA được tự thay trong phiên. Tiêu chí chi tiết đủ chứng từ, quyền xác nhận và cơ chế ủy quyền chưa được cung cấp; cần làm rõ nếu thuộc phạm vi.

### 8.2. Đoạn phỏng vấn giả lập

Giả sử BA phỏng vấn Bình, người trực tiếp kiểm tra chứng từ, về phiếu P-A số tiền 25.000.000 đồng đang thiếu chứng từ. Các lời kể sau chỉ phục vụ luyện kỹ thuật phỏng vấn.

**BA:** Với P-A, khi nhận phiếu anh kiểm tra gì trước?

**Bình:** Tôi xem số tiền, sau đó xem hồ sơ. Tiền đúng nhưng hồ sơ thiếu thì trả lại.

**BA:** Tôi ghi số tiền đúng ở đây nghĩa là số nguyên dương, rồi mới kiểm tra chứng từ. Với P-A còn thiếu, chưa chọn giám đốc dù số tiền từ 20 triệu đồng. Cách ghi này đúng với quy tắc tình huống chứ?

**Bình:** Đúng. Tôi báo lại cho người gửi để bổ sung.

**BA:** Trong ca này, báo bằng kênh nào và thông tin bổ sung được gắn với phiếu ra sao?

**Bình:** Tôi gửi email có mã phiếu. Nhưng tôi không chắc các đơn vị khác đều làm giống vậy.

**BA:** Tôi ghi đây là cách anh đã mô tả cho P-A, chưa kết luận các đơn vị khác. Khi người gửi bổ sung, ai kiểm tra lại và có dấu vết nào cho biết hồ sơ đủ?

**Bình:** Tôi kiểm tra lại. Tiêu chí đủ theo từng loại phiếu thì cần hỏi chủ quy trình, hiện tôi chỉ giải thích cách mình làm.

Đoạn trao đổi tạo ra nhiều kết quả khác nhau: quy tắc đã được nhắc lại; một cách sử dụng email được kể trong phạm vi một ca; câu hỏi về tiêu chí và quyền cần người khác xác nhận. Không được tóm tắt thành “mọi đơn vị dùng email và Bình phê duyệt danh mục chứng từ”.

### 8.3. Nên hỏi tiếp điều gì?

- Có thể xem thông báo hoặc mẫu đã được phép dùng để kiểm tra cách gắn mã phiếu không?
- Khi bổ sung thiếu tiếp, trạng thái và lượt xử lý thay đổi như thế nào?
- Ai được sửa kết quả kiểm tra và giữ lịch sử ra sao?
- Nguồn nào xác nhận tiêu chí đủ và ai có quyền giải quyết trường hợp chưa rõ?
- Thời điểm hồ sơ đủ, vào hàng chờ và bắt đầu xử lý có được ghi riêng không?

Cần chọn những câu nằm trong mục tiêu phiên và phần Bình có thể biết. Khi câu hỏi chuyển sang cấu trúc dữ liệu hoặc quyền chính sách, ghi đầu mối và phiên tiếp theo, tránh ép Bình đưa câu trả lời thay người khác.

## 9. Khảo sát cách đo bằng ví dụ, không chỉ hỏi tên báo cáo

Có thể đưa định nghĩa đề xuất để các bên xem xét:

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt

Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Hỏi người vận hành bằng một lượt cụ thể: “Mốc nào cho biết phiếu đã vào hàng chờ? Mở phiếu có đồng nghĩa bắt đầu xử lý không? Nguồn nào ghi hai mốc?” Kỹ thuật/dữ liệu kiểm tra nguồn và chủ chỉ số xác nhận nghĩa đo.

Cần làm rõ giờ liên tục hay giờ làm việc, lượt gửi lại, phần còn chờ và dữ liệu thiếu. Phiếu không hợp lệ hoặc thiếu chứng từ vẫn được định tuyến là vi phạm điều kiện tiếp nhận, theo dõi riêng. Nếu mẫu số bằng 0, báo không có tập phiếu để tính, không tự coi là sai cấp 0%.

Chỉ có thời điểm gửi và quyết định cuối chưa đủ để tính thời gian chờ theo công thức trên. Người được phỏng vấn nói “thường chờ một giờ” là nguồn giả thuyết hoặc ước lượng; chưa thay thế dữ liệu đường cơ sở. Không tự cam kết giảm một tỷ lệ khi chưa hiểu hiện trạng.

## 10. Kết thúc phiên và chuyển thành đầu ra phân tích

Trước khi kết thúc, đọc lại những quy tắc, khác biệt và câu hỏi có ảnh hưởng lớn. Hỏi người tham gia xem BA đã hiểu sai, bỏ sót đầu vào/đầu ra hoặc người cần tham vấn nào không. Ghi rõ những nội dung người đó chỉ có thể cung cấp thông tin, chưa đủ quyền xác nhận cuối cùng.

Sau phiên, tổng hợp theo cấu trúc:

| Nhóm nội dung | Điều cần lưu |
|---|---|
| Bối cảnh | Vai trò, phạm vi, thời điểm và cách chọn ví dụ. |
| Luồng và dữ liệu | Các bước, người, kênh, điều kiện, mã và dấu vết. |
| Nguồn và mức chắc chắn | Lời kể, quan sát, tài liệu hoặc dữ liệu; điều đã xác minh và giới hạn. |
| Mâu thuẫn hoặc câu hỏi | Ví dụ phân biệt, người cần trả lời và mốc cần kết quả. |
| Đề xuất | Nhu cầu phía sau, tác động và quyết định còn cần. |
| Việc tiếp theo | Đầu mối, đầu ra và cách xác nhận hoàn tất. |

Có thể chuyển thông tin vào bản BPMN sơ bộ, bảng quy tắc hoặc từ điển dữ liệu nhưng phải giữ liên kết với nguồn. Một bản ghi phỏng vấn được người tham gia xác nhận chưa tự là phê duyệt mọi yêu cầu được suy ra từ đó.

Nếu phát hiện mô tả thực tế trái quy tắc, ghi cả điều đang xảy ra và điều phải đạt. Từ đó phân tích nguyên nhân, mức ảnh hưởng và phương án; không sửa quy tắc theo lời kể hoặc che hành vi thực tế để mô hình trông đúng.

## 11. Bài thực hành: thiết kế và thực hiện phỏng vấn mô phỏng

### 11.1. Dữ liệu giả lập

Bạn có 40 phút phỏng vấn Mai, người lập phiếu. Mai biết thao tác gửi và bổ sung, chưa được giao quyền ban hành tiêu chí chứng từ hoặc thay ngưỡng duyệt. Bảng sau là các tình huống giả lập để dùng đặt câu hỏi, không phải nhật ký đã kiểm tra của một tổ chức thực.

| Phiếu | Số tiền (đồng) | Chứng từ tại tiếp nhận | Thông tin ban đầu |
|---|---:|---|---|
| P01 | 0 | Đủ | Mai nói ứng dụng báo dữ liệu không hợp lệ. |
| P02 | 25.000.000 | Thiếu | Mai nói đã nhận yêu cầu bổ sung qua email. |
| P03 | 19.999.999 | Đủ | Mai nói “đã lên giám đốc”; chưa xem lịch sử cấp. |
| P04 | 20.000.000 | Đủ | Chưa có thông tin thao tác hoặc cấp thực tế. |

Mai còn nói: “Tôi thường phải chờ rất lâu”, “hình như mọi người đều bổ sung qua email” và “nên bỏ kiểm tra hồ sơ để đỡ bị trả lại”. Chưa có dữ liệu thời gian, tần suất hoặc quyết định thay chính sách.

Thực hiện trước khi xem tự đối chiếu:

1. Viết mục tiêu phiên gắn với đầu ra phân tích và hai giới hạn của nguồn Mai.
2. Chọn một phiếu làm ví dụ chính và một phiếu đối chiếu; giải thích lựa chọn.
3. Viết ít nhất tám câu hỏi theo trình tự, gồm câu mở đầu, đào sâu dữ liệu, ngoại lệ và đọc lại cách hiểu.
4. Chuyển ba phát biểu cuối của Mai thành câu hỏi trung tính để tìm bằng chứng hoặc nhu cầu.
5. Xác định kết quả đúng của bốn phiếu, phân biệt với những điều Mai kể chưa được kiểm tra.
6. Soạn năm dòng tổng hợp và ít nhất ba việc xác minh sau phiên.

### 11.2. Tự đối chiếu

Mục tiêu có thể là làm rõ hành trình gửi và bổ sung phiếu để mô hình hóa kênh, bàn giao và mã liên kết. Mai có thể xác nhận thao tác và trải nghiệm của mình; chưa đủ để kết luận cách mọi đơn vị làm hoặc phê duyệt quy tắc.

Có thể chọn P02 làm ví dụ chính vì nó làm rõ trả lại, bổ sung và kiểm tra lại. P03 hoặc P04 làm ví dụ đối chiếu để kiểm tra nghĩa “lên giám đốc” và ranh giới cấp. P01 giúp kiểm tra phản hồi khi số tiền không hợp lệ. Lựa chọn khác vẫn phù hợp nếu phục vụ mục tiêu và nói rõ phần chưa bao phủ.

Một trình tự câu hỏi tham khảo:

1. Trong P02, chị trực tiếp thực hiện những bước nào từ khi có nhu cầu lập phiếu?
2. Chị nhập và gửi số tiền, chứng từ ở đâu; ứng dụng phản hồi gì trước khi tiếp nhận?
3. Khi được yêu cầu bổ sung, chị nhận thông tin gì, từ ai và theo kênh nào?
4. Mã hoặc thông tin nào giúp chị biết email nói về đúng phiếu đó?
5. Chị gửi bổ sung thế nào và biết hồ sơ đã được kiểm tra lại bằng cách nào?
6. Có lần nào vẫn bị trả lại tiếp hoặc email không được gắn đúng không? Xin đi qua một ca được phép dùng.
7. Chị nhìn thấy trạng thái gì sau bổ sung; nguồn nào có thể giúp kiểm tra lịch sử?
8. Trong P03, “lên giám đốc” nghĩa là màn hình đã chọn người, người đó bắt đầu xem hay đã có quyết định?
9. Với P04 đúng 20 triệu đồng và đủ chứng từ, chị hiểu bước chọn cấp theo quy tắc thế nào?
10. Tôi ghi lại luồng gửi–trả lại–bổ sung và các điểm chưa xác minh; chị kiểm tra giúp phần nào chưa phản ánh đúng thao tác của mình?

Ba câu làm rõ phát biểu:

- Với “rất lâu”: “Chị đang tính từ sự kiện nào đến sự kiện nào, trong nhóm phiếu nào; có một ca và nguồn thời gian để kiểm tra không?”
- Với “mọi người”: “Chị đã trực tiếp biết cách làm của những nhóm nào; ai có thể giúp kiểm tra các kênh khác?”
- Với đề nghị bỏ kiểm tra: “Điểm nào đang khiến chị phải bổ sung nhiều lần và thông tin gì sẽ giúp chuẩn bị đúng hơn?” Ghi đề nghị riêng, không bỏ điều kiện bắt buộc.

| Phiếu | Kết quả đúng theo quy tắc | Tình trạng bằng chứng thực tế trong bài |
|---|---|---|
| P01 | Số tiền không hợp lệ; chưa chọn cấp. | Có lời kể về thông báo; chưa có bằng chứng đầy đủ về toàn bộ hành vi. |
| P02 | Trả lại bổ sung; chưa chọn cấp trước khi đủ chứng từ. | Có lời kể nhận email; chưa chứng minh mọi bước và lịch sử định tuyến. |
| P03 | Chuyển trưởng bộ phận. | Lời “lên giám đốc” gợi sai lệch hoặc khác nghĩa; cần kiểm tra lịch sử trước kết luận sai cấp thực tế. |
| P04 | Chuyển giám đốc. | Chưa có dữ liệu cấp thực tế. |

Bảng chưa đủ để tính tỷ lệ sai cấp hoặc thời gian chờ. Một dòng kể lại có thể giúp xác định việc cần điều tra, chưa tự là dữ liệu đã được đối soát.

Tổng hợp tham khảo: “Mai mô tả bổ sung P02 qua email có mã tham chiếu cần xác minh. Cách làm của các nhóm khác chưa được khảo sát. ‘Lên giám đốc’ ở P03 cần làm rõ nghĩa và lịch sử cấp. Phát biểu về chờ chưa có mốc và nguồn dữ liệu. Đề nghị bỏ kiểm tra được ghi cùng nhu cầu giảm trả lại; quy tắc hiện hành vẫn giữ số tiền – chứng từ – chọn cấp.”

Việc tiếp theo gồm đối chiếu mẫu email và liên kết với phiếu; hỏi người kiểm tra về bước sau bổ sung; tìm chủ quy tắc xác nhận tiêu chí; kiểm tra lịch sử cấp P03 với kỹ thuật/dữ liệu; và làm rõ nguồn đo chờ với chủ chỉ số. Mỗi việc cần đầu mối và mốc trước quyết định liên quan.

## 12. Chuyển kỹ thuật sang những tình huống khác

**Hoàn tiền:** đơn 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng, yêu cầu thứ hai gửi trùng. Phỏng vấn theo một yêu cầu: ai tạo, mã nào nhận diện, bản gửi lại đến thế nào, ai thấy kết quả và nguồn nào chứng minh đã ghi giao dịch. Nếu hai lần hợp lệ hoàn tất và bản trùng không tạo giao dịch mới, tổng hoàn 500.000 đồng, còn 400.000 đồng. Không hỏi theo tiền đề ba lần nhận là ba lần hoàn.

**Fit–Gap:** với hai CRM, phỏng vấn người dùng bằng công việc và ngoại lệ cần thực hiện, rồi dùng cùng tình huống để kiểm tra phương án. “Muốn có báo cáo tốt” cần được đào sâu thành ai ra quyết định gì và cần dữ liệu nào.

**Nhà cung cấp:** ba hồ sơ độc lập với Fit–Gap cần câu hỏi về bằng chứng điều kiện trước chấm điểm. Bên chưa chứng minh đủ điều kiện bị loại ở bước đó; câu trả lời trong phỏng vấn chưa tự thay hồ sơ hoặc bằng chứng cần có. Nếu có cơ chế bổ sung, phải làm rõ theo quyền và quy tắc đã thống nhất.

**API giao hàng:** chọn một mã vận đơn, lần theo mã sự kiện, thời điểm phát/nhận/xử lý và trường hợp sai thứ tự, trùng hoặc thiếu. Phỏng vấn các bên theo phạm vi họ biết, đối chiếu nguồn kỳ vọng và điều kiện chờ trước kết luận thất lạc. Không gán lỗi chỉ dựa vào bên kể chuyện đầu tiên.

## 13. Tự kiểm tra chất lượng phiên phỏng vấn

Một phiên hữu ích giúp BA giải thích được điều đã học, nguồn nào hỗ trợ, phần nào chưa rõ và quyết định tiếp theo là gì. Có thể tự hỏi: đã theo một ví dụ cụ thể chưa; có phân biệt hiện trạng với đề xuất không; có hỏi ngoại lệ và ranh giới không; có đưa giả định vào câu hỏi không; và có ghi đúng giới hạn quyền của người trả lời không?

Trong hồ sơ năng lực, có thể lưu dàn phỏng vấn, một ví dụ đào sâu và bản tổng hợp đã tách dữ kiện với giả định bằng dữ liệu giả lập hoặc nội dung được phép dùng. Giá trị nằm ở cách câu hỏi tạo ra hiểu biết và quyết định có căn cứ, không phải số câu đã hỏi hay độ dài biên bản.