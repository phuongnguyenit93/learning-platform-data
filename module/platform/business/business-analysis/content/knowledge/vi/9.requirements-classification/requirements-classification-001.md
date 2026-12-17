# Phân biệt yêu cầu kinh doanh, yêu cầu của bên liên quan, yêu cầu giải pháp và yêu cầu chuyển đổi

Một danh sách yêu cầu thường trộn mục tiêu, nhu cầu của người tham gia, hành vi hệ thống và công việc đưa giải pháp vào vận hành. Nếu xem chúng là cùng một loại, nhóm dễ đánh giá sai mức hoàn thành: đã xây tính năng nhưng chưa biết nó phục vụ mục tiêu nào, hoặc giải pháp đã sẵn sàng nhưng người dùng và dữ liệu chưa chuyển sang được.

Bốn loại yêu cầu giúp BA giữ rõ **vì sao thay đổi, ai cần gì, giải pháp phải đáp ứng điều gì và cần gì để chuyển từ hiện trạng sang trạng thái tương lai**. Trong module BUSINESS_ANALYSIS, cách phân biệt này hỗ trợ khảo sát nhu cầu, BPMN, DMN, đặc tả, nghiệm thu, đối soát SQL và đánh giá giá trị sau thay đổi.

Sau bài học, bạn có thể:

- Phân loại một phát biểu theo mục đích, thay vì theo người nói hoặc độ dài.
- Phân biệt yêu cầu giải pháp chức năng và phi chức năng.
- Tách quy tắc nghiệp vụ, đề xuất, kế hoạch công việc khỏi yêu cầu đã được xác nhận.
- Truy vết bốn loại yêu cầu và thiết kế bằng chứng kiểm tra phù hợp.
- Nhận ra nhu cầu chuyển đổi mà danh sách tính năng thường bỏ sót.

## 1. Bốn loại trả lời bốn câu hỏi

| Loại | Câu hỏi chính | Nội dung |
|---|---|---|
| **Yêu cầu kinh doanh — Business requirements** | Vì sao cần thay đổi, tổ chức muốn đạt kết quả gì? | Mục tiêu và kết quả cấp tổ chức/sáng kiến làm căn cứ cho thay đổi |
| **Yêu cầu của bên liên quan — Stakeholder requirements** | Những bên nào cần gì để đáp ứng mục tiêu kinh doanh? | Nhu cầu của cá nhân/nhóm có quan hệ với thay đổi, trong bối cảnh và phạm vi xác định |
| **Yêu cầu giải pháp — Solution requirements** | Giải pháp cần có khả năng hoặc chất lượng nào? | Hành vi, thông tin và điều kiện/thuộc tính cần đáp ứng, gồm chức năng và phi chức năng |
| **Yêu cầu chuyển đổi — Transition requirements** | Cần khả năng hoặc điều kiện nào để chuyển từ hiện trạng sang tương lai? | Nhu cầu có tính chuyển tiếp như chuyển dữ liệu, đào tạo ban đầu, sẵn sàng vận hành và duy trì công việc khi chuyển |

Các loại có quan hệ nhưng không phải bốn bước làm xong một lần theo thứ tự. BA có thể bắt đầu từ một yêu cầu giải pháp được đề xuất, rồi truy ngược nhu cầu và mục tiêu; cũng có thể phát hiện yêu cầu chuyển đổi khi đã hiểu trạng thái tương lai.

Không dùng mức chi tiết làm tiêu chí duy nhất. Yêu cầu của bên liên quan có thể rất cụ thể; yêu cầu giải pháp có thể còn ở mức khái quát. Cần nhìn phát biểu đang mô tả loại nhu cầu nào.

## 2. Yêu cầu kinh doanh: kết quả mà thay đổi cần phục vụ

Yêu cầu kinh doanh giải thích lý do đầu tư và kết quả mong muốn. Ví dụ bản nháp:

> Cải thiện việc giao đúng cấp và khả năng theo dõi thời gian chờ của phiếu đề nghị chi trong phạm vi sáng kiến.

Phát biểu này có định hướng nhưng chưa đủ làm mục tiêu định lượng cuối cùng. Cần làm rõ đối tượng, dữ liệu nền, kỳ đánh giá, mức mục tiêu nếu có và người xác nhận.

### Những điều dễ nhầm

- “Xây hệ thống giao duyệt” là hướng giải pháp, chưa nói kết quả kinh doanh.
- “Hoàn thành 20 màn hình” là khối lượng đầu ra, không tự là giá trị kinh doanh.
- “Giảm sai cấp” là kết quả cần phân tích; không tự cho biết cách làm hoặc mức giảm đã được chấp thuận.
- “Tiết kiệm một khoản tiền” cần căn cứ về loại chi phí, giả định và cách đo, không chỉ tính từ thời gian chờ.

Yêu cầu kinh doanh được đánh giá bằng kết quả thực tế phù hợp với mục tiêu, thường sau thay đổi. Việc một tính năng vượt kiểm thử chưa tự chứng minh kết quả đó đã đạt.

## 3. Yêu cầu của bên liên quan: nhu cầu trong công việc

Bên liên quan không chỉ là người dùng cuối. Có thể gồm người thực hiện, chủ quy trình, người ra quyết định, vận hành, dữ liệu, hỗ trợ hoặc đối tác liên quan.

Ví dụ:

- Người đề nghị cần biết phiếu thiếu chứng từ nào để bổ sung đúng.
- Người tiếp nhận cần cách hiểu thống nhất về điều kiện đủ hồ sơ.
- Người duyệt cần nhận phiếu thuộc thẩm quyền với thông tin phù hợp.
- Chủ quy trình cần biết mức sai cấp và chờ để chọn điểm cải tiến.
- Người làm báo cáo cần dữ liệu có định danh và mốc rõ để tính đúng chỉ số.

Các phát biểu này mô tả nhu cầu. Giải pháp có thể đáp ứng bằng quy trình, thông tin, hướng dẫn, con người hoặc công cụ. Không mặc định mỗi nhu cầu phải thành một màn hình.

### Người nói không quyết định loại yêu cầu

Một khách hàng nói “hãy thêm nút tra cứu” đang đề xuất một khả năng của giải pháp. BA cần hỏi nhu cầu phía sau, không phân loại mọi câu do bên liên quan nói là yêu cầu của bên liên quan.

Ngược lại, một chuyên viên kỹ thuật có thể nêu nhu cầu vận hành hoặc dữ liệu hợp lệ. Cần xem nội dung, nguồn và phạm vi, không phân loại theo chức danh.

## 4. Yêu cầu giải pháp: khả năng và chất lượng cần đáp ứng

### 4.1. Yêu cầu chức năng

Yêu cầu chức năng mô tả hành vi hoặc thông tin giải pháp phải quản lý. Ví dụ:

> Khi tiếp nhận phiếu, giải pháp kiểm tra số tiền là số nguyên dương trước các bước kiểm tra chứng từ và chọn cấp duyệt.

Hoặc:

> Khi số tiền hợp lệ nhưng thiếu chứng từ, giải pháp trả lại để bổ sung và chưa xác định cấp duyệt.

Không nhất thiết mọi hành vi đều do phần mềm thực hiện. Phạm vi giải pháp có thể gồm biểu mẫu, quy trình và trách nhiệm vận hành. Nếu giải pháp là hệ thống, phải nói rõ phần hệ thống thực hiện và phần con người cung cấp/quyết định.

### 4.2. Yêu cầu phi chức năng

Yêu cầu phi chức năng mô tả phẩm chất hoặc điều kiện mà giải pháp cần đáp ứng, như hiệu năng, khả dụng, khả năng sử dụng, độ tin cậy hoặc điều kiện vận hành phù hợp.

“Phải nhanh và dễ dùng” chưa đủ kiểm chứng. Cần xác định chức năng/nhiệm vụ, điều kiện sử dụng, cách đo và mức chấp nhận. Ví dụ một **mẫu cần hoàn thiện**, chưa phải cam kết:

> Với [tập dữ liệu và tải đã thống nhất], [tỷ lệ] yêu cầu kiểm tra đầu vào có phản hồi trong [thời gian], đo từ [mốc] đến [mốc].

Các chỗ trống là nội dung cần xác nhận; không tự điền con số để làm yêu cầu có vẻ đầy đủ. Khi có dữ kiện đo và mục tiêu đã thống nhất, mới có thể viết tiêu chí nghiệm thu cụ thể.

### 4.3. Một phát biểu có thể cần tách

“Báo cáo hiển thị đúng thời gian chờ và phải trả kết quả nhanh” chứa khả năng báo cáo, quy tắc tính và chất lượng phản hồi. Nên tách để truy vết và kiểm tra từng phần.

Việc gọi một yêu cầu là phi chức năng không làm nó kém quan trọng hoặc được để đến cuối. Một thuộc tính có thể ảnh hưởng lựa chọn phương án ngay từ đầu. Ngược lại, không phải mọi câu chứa thời gian đều là phi chức năng: quy tắc “gửi thông báo khi đến một sự kiện” có thể mô tả hành vi chức năng.

## 5. Yêu cầu chuyển đổi: đưa tương lai vào vận hành

Yêu cầu chuyển đổi giải quyết nhu cầu trong giai đoạn chuyển, thường không còn cần theo cùng cách sau khi chuyển xong. Ví dụ:

- Chuyển các phiếu đang mở cùng mã và dấu thời gian cần thiết sang cách vận hành mới.
- Đối chiếu số lượng, trạng thái và dữ kiện quan trọng trước khi chấp nhận dữ liệu chuyển.
- Chuẩn bị người tiếp nhận để họ có thể thực hiện quy trình mới khi bắt đầu áp dụng.
- Làm rõ công việc và dữ liệu nào xử lý ở cách cũ hoặc mới tại mốc chuyển.
- Bảo đảm các đầu mối vận hành biết trách nhiệm và cách xử lý trường hợp chưa rõ trong giai đoạn chuyển.

Đây là các hướng cần phân tích, không tự là yêu cầu của mọi dự án. Chỉ tạo khi có nhu cầu và phạm vi phù hợp.

### Phân biệt yêu cầu chuyển đổi với hoạt động và yêu cầu lâu dài

| Phát biểu | Cách hiểu |
|---|---|
| Người tiếp nhận có thể xử lý đúng các tình huống cốt lõi khi bắt đầu áp dụng quy trình mới | Nhu cầu chuyển đổi về sự sẵn sàng, cần tiêu chí kiểm chứng |
| Tổ chức một buổi đào tạo vào thứ Hai | Hoạt động/lịch dự kiến để đáp ứng nhu cầu; chưa tự chứng minh người tham gia đã sẵn sàng |
| Hệ thống cung cấp hướng dẫn để người dùng tra cứu trong vận hành lâu dài | Khả năng giải pháp, không tự là chuyển đổi chỉ vì có nội dung hướng dẫn |
| Chuyển dữ liệu phiếu đang mở và kiểm tra đầy đủ trước mốc sử dụng | Nhu cầu chuyển đổi, cần phạm vi và bằng chứng đối chiếu |
| Dùng công cụ X để chạy chuyển dữ liệu | Đề xuất cách thực hiện; phải tách khỏi nhu cầu nếu chưa quyết định |

Một công cụ dùng để chuyển đổi có thể được giữ lại cho mục đích khác. Phân loại dựa trên nhu cầu đang được mô tả, không chỉ tên công cụ hoặc việc xảy ra một lần.

## 6. Quy tắc nghiệp vụ nằm ở đâu?

Quy tắc nghiệp vụ có thể làm căn cứ hoặc ràng buộc yêu cầu. Không cần ép nó thành một loại thứ năm ngang với bốn loại trên, cũng không coi mọi câu quy tắc tự là một chức năng hệ thống.

Ví dụ:

> Với phiếu hợp lệ, đủ chứng từ, từ 20.000.000 đồng thuộc giám đốc.

Đây là quy tắc phân cấp. Từ đó có thể dẫn ra yêu cầu giải pháp xác định cấp, dữ liệu số tiền/chứng từ và tiêu chí nghiệm thu phiếu đúng ngưỡng. Nhu cầu người duyệt nhận đúng việc là lớp bên liên quan; giảm sai cấp là kết quả kinh doanh.

Cần giữ nguồn và hiệu lực của quy tắc. Người cung cấp một nhu cầu không tự có quyền thay đổi thẩm quyền hoặc điều kiện nghiệp vụ.

## 7. Liên kết bốn loại bằng truy vết

Có thể dùng một chuỗi lập luận:

```text
Kết quả kinh doanh mong muốn
  → Nhu cầu các bên liên quan
      → Khả năng và phẩm chất giải pháp
          → Bằng chứng nghiệm thu

Trạng thái hiện tại + trạng thái tương lai
  → Nhu cầu chuyển đổi
      → Bằng chứng sẵn sàng sử dụng
```

Quan hệ thường nhiều–nhiều: một khả năng hỗ trợ nhiều nhu cầu, một nhu cầu cần nhiều khả năng. Yêu cầu chuyển đổi cũng phục vụ khả năng đưa thay đổi vào sử dụng, không chỉ “đính kèm” sau đặc tả.

### Ví dụ liên kết

| Mức | Phát biểu minh họa |
|---|---|
| Kinh doanh | Cải thiện đúng cấp và khả năng theo dõi trong phạm vi đã chọn; mức mục tiêu còn cần xác nhận |
| Bên liên quan | Người duyệt cần nhận phiếu thuộc thẩm quyền; chủ quy trình cần biết tỷ lệ sai cấp |
| Giải pháp chức năng | Kiểm tra điều kiện, xác định cấp theo ngưỡng và ghi cấp giao đầu cùng dữ kiện cần thiết |
| Giải pháp phi chức năng | Các phẩm chất cần được xác định theo điều kiện vận hành và tiêu chí đo cụ thể, chưa tự đặt số |
| Chuyển đổi | Nếu có phiếu đang mở phải đưa sang cách mới, cần giữ định danh/trạng thái và đối soát phần chuyển theo quyết định đã chọn |
| Kiểm chứng | Ca biên và dữ liệu ghi nhận; đối soát chuyển đổi; đánh giá sau thay đổi bằng cách đo thống nhất |

Nếu không giải thích được một yêu cầu phục vụ mục tiêu hoặc nhu cầu nào, cần hỏi lại sự cần thiết hoặc phạm vi. Nếu một nhu cầu không có khả năng đáp ứng hoặc cách chuyển đổi phù hợp, cần tìm khoảng thiếu.

## 8. Tình huống giả lập: phân loại yêu cầu phiếu đề nghị chi

### Dữ kiện nghiệp vụ bắt buộc

1. **Trước tiên kiểm tra số tiền là số nguyên dương.** Giá trị thiếu, 0, âm hoặc có phần thập phân chưa đủ điều kiện.
2. Nếu số tiền hợp lệ nhưng **thiếu chứng từ**, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ, đủ chứng từ và **dưới 20.000.000 đồng** thuộc trưởng bộ phận.
4. Phiếu hợp lệ, đủ chứng từ và **từ 20.000.000 đồng** thuộc giám đốc.
5. Cần đo **thời gian chờ** và **tỷ lệ sai cấp**.

Đúng 20 triệu đồng thuộc giám đốc nếu đủ điều kiện. Phiếu 25 triệu đồng thiếu chứng từ chưa được chọn cấp. Danh mục chứng từ, nguồn người giữ vai trò, cơ chế ủy quyền và mức mục tiêu vận hành chưa được cung cấp.

### Đề bài

Các phát biểu sau là dữ liệu giả lập để luyện phân loại. Chúng không tự là yêu cầu đã được tổ chức chấp nhận.

| Mã | Phát biểu |
|---|---|
| R01 | Giảm giao sai cấp và theo dõi được chờ trong quy trình phiếu chi; chưa có dữ liệu nền hoặc mức mục tiêu |
| R02 | Người đề nghị cần biết chính xác mục cần bổ sung khi hồ sơ thiếu |
| R03 | Giải pháp kiểm tra số tiền nguyên dương trước chứng từ và chọn cấp |
| R04 | Giải pháp trả lại phiếu có số tiền hợp lệ nhưng thiếu chứng từ, chưa chọn cấp duyệt |
| R05 | Với phiếu hợp lệ, đủ chứng từ, xác định trưởng bộ phận dưới 20 triệu và giám đốc từ 20 triệu |
| R06 | Báo cáo cho phép chủ quy trình xem số phiếu giao lần đầu sai cấp và tập phiếu dùng tính tỷ lệ |
| R07 | Chức năng tra cứu phải nhanh và dễ dùng |
| R08 | Nếu chuyển phiếu đang mở sang cách mới, giữ mã phiếu, trạng thái và các mốc cần thiết; đối soát trước khi chấp nhận phần dữ liệu chuyển |
| R09 | Người tiếp nhận phải sẵn sàng xử lý đúng các tình huống cốt lõi ở mốc áp dụng cách mới |
| R10 | Trong vận hành lâu dài, người đề nghị có thể tra cứu hướng dẫn chuẩn bị hồ sơ |
| R11 | Họp đào tạo vào thứ Hai, sử dụng công cụ trình chiếu X |
| R12 | Cần mua một ứng dụng mới vì đó là cách nhanh nhất; chưa có phân tích phương án |
| R13 | Chủ chỉ số cần biết dữ liệu nào còn thiếu để không kết luận sai về thời gian chờ |

Hãy thực hiện:

1. Phân loại R01–R13; tách phát biểu nếu có nhiều lớp, nêu mục nào chưa đủ để coi là yêu cầu sẵn sàng thực hiện.
2. Giải thích vì sao R09 khác R11 và R10 không tự là yêu cầu chuyển đổi.
3. Chọn một chuỗi từ yêu cầu kinh doanh đến nhu cầu bên liên quan, khả năng giải pháp và bằng chứng.
4. Nêu thông tin cần bổ sung cho R01, R07 và R08.
5. Xác định kết quả đúng của các ca: 0 đồng; 19.999.999 đồng đủ chứng từ; 20.000.000 đồng đủ chứng từ; 25.000.000 đồng thiếu chứng từ.
6. Nêu hai yêu cầu chuyển đổi có thể cần khảo sát thêm nếu tổ chức thật có dữ liệu/công việc đang mở; không tự coi chúng đã thuộc cam kết.

### Tự đối chiếu: phân loại

| Phát biểu | Phân loại và điểm cần lưu ý |
|---|---|
| R01 | Yêu cầu kinh doanh ở mức định hướng; cần hoàn thiện phạm vi, thời gian, dữ liệu nền và mục tiêu được xác nhận |
| R02 | Nhu cầu của bên liên quan; có thể dẫn tới yêu cầu phản hồi hoặc hướng dẫn cụ thể |
| R03 | Yêu cầu giải pháp chức năng, dựa trên quy tắc điều kiện tiên quyết |
| R04 | Yêu cầu giải pháp chức năng; giữ đúng thứ tự thiếu chứng từ trước phân cấp |
| R05 | Hành vi giải pháp áp dụng quy tắc phân cấp; cần truy về nguồn quy tắc |
| R06 | Yêu cầu giải pháp chức năng về báo cáo/thông tin; cần định nghĩa chỉ số và nguồn |
| R07 | Ý định về phẩm chất phi chức năng nhưng mơ hồ, chưa có điều kiện/cách đo/mức chấp nhận |
| R08 | Nhu cầu chuyển đổi có điều kiện; chưa biết tập phiếu, trường, cách ánh xạ và tiêu chí đối soát chi tiết |
| R09 | Nhu cầu chuyển đổi về sự sẵn sàng; cần tình huống và cách xác nhận năng lực thực hiện |
| R10 | Khả năng giải pháp phục vụ vận hành lâu dài; không phải chuyển đổi chỉ vì có hướng dẫn |
| R11 | Hoạt động và lựa chọn công cụ/lịch dự kiến, chưa tự chứng minh R09 được đáp ứng |
| R12 | Đề xuất giải pháp và khẳng định cần kiểm chứng; chưa là mục tiêu kinh doanh hoặc phương án đã chọn |
| R13 | Nhu cầu bên liên quan về độ rõ của phép đo và giới hạn; có thể dẫn tới yêu cầu báo cáo chất lượng dữ liệu |

Phân loại giúp xác định việc phải làm tiếp. Nó không xác nhận tính đúng, ưu tiên hoặc sự chấp nhận của phát biểu. Một yêu cầu chức năng vẫn có thể sai quy tắc; một nhu cầu kinh doanh vẫn có thể thiếu căn cứ.

### Tự đối chiếu: thông tin cần bổ sung

- **R01:** nhóm phiếu và ranh giới, lý do ưu tiên, dữ liệu nền, kỳ đánh giá, định nghĩa chỉ số, mức mục tiêu nếu chọn và người có quyền xác nhận. Không tự đặt một tỷ lệ giảm mặc định.
- **R07:** tác vụ và nhóm người dùng, tải/dữ liệu/thiết bị có liên quan, cách quan sát, mốc đo và mức chấp nhận được thống nhất. Không dùng “đã hài lòng trong cuộc họp” thay cho mọi tiêu chí.
- **R08:** phiếu nào được chuyển, mốc chốt, nguồn, định danh, trạng thái, trường bắt buộc, cách đối chiếu, xử lý sai lệch và người chấp nhận. Không tự làm tròn số tiền hoặc đánh dấu đủ chứng từ để dữ liệu chuyển qua kiểm tra.

Hai nhu cầu chuyển đổi có thể cần khảo sát là: phân định công việc nào xử lý theo cách cũ/mới tại mốc áp dụng; và chuẩn bị đầu mối hỗ trợ, xử lý sai lệch dữ liệu trong giai đoạn chuyển. Tính cần thiết và phạm vi phải được xác nhận, không tự thêm như yêu cầu bắt buộc của mọi tổ chức.

### Tự đối chiếu: truy vết và ca kiểm tra

Một chuỗi phù hợp là R01 → nhu cầu người duyệt nhận đúng việc và R13 → R03/R04/R05/R06 → ca biên, dữ liệu đối soát và kế hoạch đo sau thay đổi. Có thể cần nhiều liên kết chứ không ép mỗi mục đi một đường duy nhất.

| Ca | Kết quả đúng |
|---|---|
| 0 đồng | Không phải số nguyên dương; chưa chuyển duyệt |
| 19.999.999 đồng, đủ chứng từ | Trưởng bộ phận |
| 20.000.000 đồng, đủ chứng từ | Giám đốc |
| 25.000.000 đồng, thiếu chứng từ | Trả lại bổ sung trước chọn cấp |

Các ca giúp kiểm chứng hành vi chức năng theo quy tắc. Chúng chưa chứng minh mục tiêu giảm sai cấp toàn kỳ đã đạt hoặc người dùng sẵn sàng vận hành. Mỗi loại kết quả cần bằng chứng tương ứng.

## 9. Chọn bằng chứng theo loại yêu cầu

| Loại yêu cầu | Bằng chứng có thể cần |
|---|---|
| Kinh doanh | Dữ liệu nền, kết quả sau thay đổi, phạm vi so sánh và các yếu tố ảnh hưởng |
| Bên liên quan | Tình huống công việc, quan sát, phản hồi và kiểm tra nhu cầu có được đáp ứng không |
| Giải pháp chức năng | Đầu vào/điều kiện/kết quả, trạng thái, giao tiếp và dữ liệu đối soát |
| Giải pháp phi chức năng | Cách đo và điều kiện thử phù hợp thuộc tính, kết quả so mức chấp nhận |
| Chuyển đổi | Đối soát dữ liệu chuyển, bằng chứng sẵn sàng thực hiện và điều kiện bàn giao vận hành |

Với hai chỉ số của bài, có thể dùng định nghĩa làm việc:

- **Thời gian chờ lượt giao đầu tiên:** từ giao đến lúc người được giao bắt đầu xử lý lượt đó, theo thời gian trôi qua. Lượt chưa bắt đầu báo riêng tuổi chờ tại thời điểm quan sát.
- **Tỷ lệ sai cấp khi giao lần đầu:** số phiếu hợp lệ, đủ chứng từ có cấp giao đầu tiên khác cấp chuẩn, chia tổng số phiếu hợp lệ, đủ chứng từ đã giao lần đầu trong cùng tập đo, nhân 100%.

Phiếu sai số tiền hoặc thiếu chứng từ chưa giao không thuộc mẫu số này. Mẫu số bằng 0 thì báo chưa có dữ liệu để tính. Mỗi phiếu tính một lần cho chỉ số giao đầu tiên; nguồn nhiều dòng cần xử lý đúng định danh.

Yêu cầu giải pháp về ghi sự kiện giúp tạo bằng chứng, nhưng không tự tạo mức cải thiện. Yêu cầu chuyển đổi giúp giữ dữ liệu cần dùng ở mốc áp dụng, nhưng phải xem dữ liệu trước–sau có cùng nghĩa không. Nếu đổi công thức hoặc ranh giới đo, cần giải thích giới hạn so sánh.

## 10. Kiểm tra trước khi dùng kết quả phân loại

- Đã phân loại theo nội dung và mục đích, tránh theo người nói hoặc độ chi tiết chưa?
- Kết quả kinh doanh có khác danh sách tính năng không?
- Nhu cầu các bên, gồm người dùng gián tiếp, có được thể hiện không?
- Khả năng chức năng và phẩm chất phi chức năng có đủ rõ để kiểm chứng không?
- Quy tắc nghiệp vụ có nguồn và được liên kết thay vì đổi nghĩa khi viết lại không?
- Công việc đưa giải pháp vào sử dụng có nhu cầu chuyển đổi nào chưa được phân tích không?
- Hoạt động/lịch/công cụ đề xuất có bị nhầm thành yêu cầu đã chấp nhận không?
- Có truy vết và loại bằng chứng phù hợp cho mỗi lớp không?

Phân loại hữu ích khi giúp nhóm nối lý do thay đổi với nhu cầu, khả năng giải pháp và điều kiện chuyển sang sử dụng. Các nhãn chỉ là công cụ; kết quả cần là yêu cầu có căn cứ, phạm vi rõ và cách xác nhận đúng với điều nó muốn đạt.