# Xác nhận hoàn thành chương trình trước khi cấp bằng

> **Trọng tâm bài học:** Đối chiếu kết quả có hiệu lực với từng yêu cầu của đúng chương trình, rồi xác nhận trên một bộ căn cứ có thể tái hiện. **Nguyên tắc cốt lõi:** Đủ tín chỉ hiển thị chưa chứng minh hoàn thành học thuật, và xác nhận hoàn thành chưa thay thế quyết định công nhận tốt nghiệp hoặc việc cấp bằng.

## Mục tiêu học tập

- Phân biệt hoàn thành học phần, hoàn thành chương trình, đủ điều kiện trình xét, công nhận tốt nghiệp và cấp văn bằng.
- Lập ma trận yêu cầu của chương trình với kết quả, quyết định công nhận và bằng chứng được phép dùng.
- Tính tín chỉ hợp lệ theo từng khối mà không cộng trùng lần học, lần thi hoặc kết quả công nhận.
- Xử lý kết quả chưa chốt, chuẩn đầu ra chờ xác minh và thay đổi nguồn trước hoặc sau xác nhận.
- Thiết kế hồ sơ bàn giao có phiên bản, đúng thẩm quyền và kiểm soát việc gửi lặp.

## 1. Mục đích và ranh giới của bước xác nhận

Trước khi lập hồ sơ cấp bằng, cơ sở đào tạo cần chứng minh người học đã hoàn thành **đúng chương trình áp dụng cho mình**, bằng kết quả hợp lệ, được xác nhận bởi đúng thẩm quyền. Đây không phải phép cộng mọi tín chỉ có trên bảng điểm.

Trong phạm vi quản lý đào tạo, cần phân biệt:

| Kết quả nghiệp vụ | Câu hỏi cần trả lời | Không được suy diễn |
|---|---|---|
| Hoàn thành một học phần | Người học có kết quả đạt hợp lệ cho yêu cầu học phần này không? | Có điểm không đồng nghĩa đã đạt |
| Hoàn thành chương trình | Tất cả yêu cầu của phiên bản chương trình áp dụng đã được đáp ứng chưa? | Đủ tổng tín chỉ chưa chắc đủ từng khối hoặc chuẩn đầu ra |
| Đủ điều kiện trình xét tốt nghiệp | Hồ sơ có đáp ứng các điều kiện học vụ và điều kiện xét được chính sách quy định không? | Hoàn thành học thuật không tự động vượt qua mọi điều kiện xét |
| Quyết định công nhận tốt nghiệp | Chủ thể có thẩm quyền đã phê duyệt kết quả xét chưa? | Một báo cáo tự động không thay thế quyết định |
| Cấp văn bằng | Hồ sơ cấp bằng đã được duyệt và văn bằng đã được phát hành theo quy trình chưa? | Quyết định tốt nghiệp chưa đồng nghĩa bằng đã được cấp hoặc trao |

Một số cơ sở có thể gộp các bước trong cùng một đợt xử lý. Khi phân tích hệ thống, vẫn cần lưu được từng kết quả, căn cứ, thời điểm và người có thẩm quyền.

**Mọi mã trường, chương trình, chính sách, ngưỡng điểm, số tín chỉ và thời hạn trong bài là tình huống giả định để học phân tích nghiệp vụ.** Không dùng chúng như quy định học vụ chung hoặc quy định pháp luật. Khi triển khai, phải xác minh văn bản thực tế của cơ sở đào tạo, đối tượng áp dụng, phiên bản và thẩm quyền phê duyệt.

## 2. Xác định bộ căn cứ trước khi xét

Giả sử cơ sở đào tạo **Trường An Minh**, mã AM, xét người học ngành Hệ thống thông tin khóa K23. Hồ sơ phải chỉ rõ tối thiểu:

- Chương trình áp dụng: `AM-HTTT-K23-CT2023.1`.
- Phiên bản chính sách xét: `AM-XTN-2026.2`, có phạm vi áp dụng được phê duyệt cho đợt xét và khóa K23.
- Quy tắc tính kết quả tích lũy, điểm trung bình và học lại đang được viện dẫn.
- Bộ quy đổi hoặc công nhận tín chỉ được phép sử dụng.
- Danh mục chuẩn đầu ra và loại minh chứng được chấp nhận.
- Mốc chốt dữ liệu, đợt xét, các trường hợp chuyển tiếp và ngoại lệ có quyết định riêng.

Không chọn chương trình chỉ bằng ngành học hiện tại. Hai người cùng ngành nhưng khác khóa, lộ trình chuyển ngành, chương trình liên kết hoặc quyết định chuyển tiếp có thể chịu yêu cầu khác nhau.

Một hồ sơ áp dụng chương trình cần trả lời được:

> Vì sao sinh viên này thuộc phiên bản này, từ thời điểm nào, do quyết định nào và các yêu cầu đang xét là gì?

Nếu người học được chuyển từ chương trình cũ sang chương trình mới, phải có quyết định chuyển tiếp và bảng đối chiếu yêu cầu. Không âm thầm đổi toàn bộ lịch sử theo bản chương trình mới nhất.

### Ví dụ về phạm vi chính sách

Chính sách `AM-XTN-2026.2` của tình huống quy định cho hồ sơ K23:

- Hoàn thành 120 tín chỉ theo đúng cơ cấu của `CT2023.1`.
- Điểm trung bình tích lũy dùng trong đợt xét tối thiểu 2,00 trên thang 4.
- Đạt chuẩn ngoại ngữ và kỹ năng số bằng minh chứng còn giá trị theo tiêu chí của trường tại mốc xét.
- Không còn học phần bắt buộc chưa đạt; kết quả của học phần dùng để hoàn thành yêu cầu phải được chốt.
- Hoàn tất đối soát hồ sơ và các điều kiện hành chính được chính sách này xác định là điều kiện trình xét.

Nếu cơ sở khác chỉ yêu cầu hoàn tất một nghĩa vụ khi nhận bằng, nghĩa vụ đó **không được tự động biến thành điều kiện hoàn thành học thuật**. Mỗi điều kiện phải được gắn đúng cổng kiểm soát.

## 3. Dữ liệu xét phải giữ đúng hạt nghiệp vụ

Nhiều sai lệch bắt đầu từ việc gộp các đối tượng có tên gần giống nhau:

| Đối tượng | Ý nghĩa trong việc xác nhận |
|---|---|
| Học phần | Đơn vị của chương trình, có mã, số tín chỉ và yêu cầu hoàn thành |
| Lớp học phần | Lần tổ chức giảng dạy cụ thể của học phần, có lịch, giảng viên và sức chứa |
| Kỳ học | Khoảng tổ chức đào tạo, không tự xác định kết quả nào được tích lũy |
| Lần đăng ký | Quan hệ giữa người học và lớp học phần trong một kỳ; có thể được chấp nhận, chờ, hủy hoặc rút |
| Lần thi | Một lần đánh giá gắn với hồ sơ học tập; không mặc nhiên tạo thêm một lần đăng ký hoặc tín chỉ mới |
| Kết quả được công nhận | Kết quả đã được xử lý theo chính sách để sử dụng cho yêu cầu chương trình |
| Yêu cầu chương trình | Điều kiện cần thỏa, ví dụ học phần bắt buộc, số tín chỉ tự chọn trong một danh mục hoặc chuẩn đầu ra |

Một học phần 3 tín chỉ có hai lần đăng ký và ba lần thi vẫn không tạo thành 9 tín chỉ tích lũy. Kết quả sau học lại hoặc thi lại phải được xử lý theo chính sách cụ thể: kết quả nào quyết định đạt, kết quả nào tham gia điểm trung bình và lịch sử nào vẫn phải được giữ.

Công nhận tín chỉ từ cơ sở khác không nhất thiết có lớp học phần nội bộ hoặc lần thi nội bộ. Bằng chứng của nó là hồ sơ nguồn, quyết định công nhận và ánh xạ sang yêu cầu của chương trình đang áp dụng. Không tạo lớp hoặc điểm thi giả để làm đẹp dữ liệu.

## 4. Lập bản đồ đáp ứng chương trình

Thay vì bắt đầu bằng một con số tổng, hãy lập ma trận:

> Yêu cầu chương trình → kết quả ứng viên → quy tắc lựa chọn → kết quả được dùng → bằng chứng → trạng thái.

Chương trình giả định `AM-HTTT-K23-CT2023.1` có cơ cấu:

| Khối yêu cầu | Tín chỉ phải hoàn thành | Điều kiện kiểm tra kèm theo |
|---|---:|---|
| Đại cương | 18 | Đủ học phần được chỉ định |
| Cơ sở ngành | 36 | Đủ học phần bắt buộc |
| Chuyên ngành bắt buộc | 45 | Không thay bằng học phần tự chọn |
| Tự chọn chuyên ngành | 12 | Thuộc danh mục được chấp nhận của phiên bản |
| Thực tập | 6 | Có kết quả đã được duyệt |
| Đồ án tốt nghiệp | 3 | Có kết quả cuối cùng đã được chốt |
| **Tổng** | **120** | **Từng khối đều phải đạt** |

Hai quy tắc quan trọng:

1. Không dùng phần dư ở khối này bù thiếu khối khác nếu không có quy tắc hoặc quyết định cho phép.
2. Không dùng cùng một kết quả để tính tín chỉ hai lần cho hai khối, trừ cơ chế đáp ứng nhiều yêu cầu được văn bản cho phép và được mô hình hóa rõ. Việc một kết quả hỗ trợ nhiều tiêu chí không có nghĩa số tín chỉ được nhân đôi.

Đối với khối tự chọn, cần kiểm tra cả tín chỉ tối thiểu và danh mục hợp lệ. Một học phần tự chọn ngoài danh mục có thể được thể hiện trên bảng điểm nhưng không được dùng để hoàn thành khối này.

### Khi học phần bị thay thế hoặc đổi mã

Cần phân biệt:

- Đổi mã nhưng giữ quan hệ tương đương đã được phê duyệt.
- Thay thế một học phần bằng một học phần khác cho một nhóm khóa cụ thể.
- Công nhận một gói học phần cho một yêu cầu.
- Miễn học nhưng vẫn phải đáp ứng một hình thức đánh giá khác.
- Công nhận tín chỉ kèm hoặc không kèm điểm quy đổi.

Không suy ra tương đương chỉ từ tên giống nhau hay cùng số tín chỉ. Một bảng quy đổi phải có phạm vi, phiên bản, cách tính điểm và thẩm quyền duyệt.

## 5. Những kiểm tra học vụ phải theo về đến hồ sơ hoàn thành

Bước xác nhận không chạy lại toàn bộ quy trình đăng ký. Tuy nhiên, nó cần nhận diện kết quả có nguồn gốc chưa được giải quyết và biết chuyển việc về đúng nghiệp vụ.

| Tình huống ở quá trình học | Điều cần kiểm tra ở bước xác nhận | Cách xử lý đúng |
|---|---|---|
| Đăng ký khi chưa đủ điều kiện tiên quyết | Quy tắc áp dụng cho khóa K23; có chấp thuận ngoại lệ hợp lệ hay lỗi chưa được xử lý không? | Chuyển đơn vị học vụ xác minh hiệu lực kết quả; không tự hợp thức hóa hoặc tự xóa điểm |
| Hai lớp có lịch trùng | Trạng thái xử lý xung đột và phê duyệt học vụ liên quan | Chặn yêu cầu phụ thuộc nếu hiệu lực kết quả chưa rõ, kèm lý do cụ thể |
| Hai người tranh suất cuối | Lần đăng ký nào thực sự được chấp nhận và được phép tham gia học? | Dùng trạng thái cuối cùng của giao dịch đăng ký, không dùng ý định đăng ký |
| Có tên trong danh sách chờ | Có được chuyển thành đăng ký chính thức trước khi phát sinh kết quả hợp lệ không? | Danh sách chờ tự nó không tạo tín chỉ |
| Học lại | Lần đăng ký nào được dùng cho tích lũy và điểm trung bình theo chính sách? | Chọn theo quy tắc, giữ lịch sử các lần còn lại |
| Phúc khảo đang mở | Kết quả nào có thể thay đổi; có ảnh hưởng đến điều kiện chương trình không? | Đánh dấu yêu cầu phụ thuộc là chưa xác định theo chính sách chốt của đợt xét |
| Công nhận tín chỉ | Quyết định đã có hiệu lực; ánh xạ đúng chương trình, không trùng kết quả nội bộ? | Chỉ tính phần được duyệt, theo đúng cách tính điểm của trường |

Không phải mọi sự kiện lịch sử đều làm mất hiệu lực kết quả. Ví dụ, trùng lịch đã có quyết định điều chỉnh hợp lệ không nên trở thành lỗi vĩnh viễn ở bước cấp bằng. Ngược lại, không được bỏ qua một tranh chấp đăng ký chưa giải quyết chỉ vì đã có dòng điểm.

Với phúc khảo, phải xác định phạm vi ảnh hưởng. Nếu hồ sơ đã thỏa yêu cầu bằng một kết quả khác và điểm đang phúc khảo không được dùng để tính bất kỳ điều kiện nào của đợt xét, chính sách có thể cho phép tiếp tục. Không áp dụng máy móc quy tắc “có đơn phúc khảo bất kỳ là chặn toàn bộ”.

## 6. Tách kết quả học thuật và điều kiện trình xét

Nên duy trì các chiều kết quả độc lập thay vì một cờ `duDieuKien` không giải thích được:

| Chiều kiểm tra | Ví dụ kết quả | Chủ thể xác nhận theo phân quyền của cơ sở |
|---|---|---|
| Cấu trúc chương trình | Đạt / chưa đạt / chưa đủ căn cứ | Đơn vị đào tạo hoặc người được phân quyền |
| Kết quả học tập | Điểm đã chốt; tín chỉ và điểm trung bình đã đối soát | Đơn vị quản lý kết quả |
| Chuẩn đầu ra | Minh chứng hợp lệ / chờ xác minh / không đạt | Đơn vị có thẩm quyền phụ trách chuẩn |
| Thông tin hồ sơ | Họ tên, ngày sinh, định danh, ngành, hình thức đào tạo đã khớp | Đơn vị quản lý hồ sơ |
| Điều kiện khác của đợt xét | Hoàn tất / chưa hoàn tất / không áp dụng | Đơn vị sở hữu điều kiện đó |
| Phê duyệt | Chưa trình / chờ duyệt / đã duyệt / bị trả lại | Người hoặc hội đồng có thẩm quyền |

“Chưa đủ căn cứ” không đồng nghĩa “không đạt”. Người học đã nộp chứng chỉ nhưng chờ xác minh cần một công việc xác minh và thời hạn xử lý, không phải một kết luận đã trượt chuẩn.

Thông tin công nợ, kỷ luật, thư viện hoặc hồ sơ đầu vào chỉ được sử dụng theo đúng vai trò mà chính sách áp dụng quy định. Cần ghi rõ điều kiện nào ảnh hưởng đến:

- Xác nhận hoàn thành học thuật.
- Trình xét hoặc công nhận tốt nghiệp.
- Phát hành văn bằng.
- Trao hoặc nhận văn bằng.

Không để một hệ thống tự ý mở rộng điều kiện vì “trường thường làm như vậy”.

## 7. Quy trình xác nhận theo hồ sơ và đợt xét

### Bước 1: Tạo hồ sơ ứng viên

Chọn người học thuộc phạm vi đợt xét; xác định chương trình và chính sách áp dụng. Ghi lý do đưa vào danh sách, không dựa duy nhất vào trạng thái “năm cuối”.

### Bước 2: Chốt bộ dữ liệu dùng để đánh giá

Lưu mốc chốt, phiên bản dữ liệu điểm, quyết định công nhận tín chỉ, chuẩn đầu ra và điều kiện liên quan. Dữ liệu phải đủ để tái hiện kết luận về sau.

“Mốc chốt” là thời điểm tham chiếu có kiểm soát, không phải cấm sửa dữ liệu nguồn mãi mãi. Nếu dữ liệu nguồn thay đổi, phải biết hồ sơ nào cần đánh giá lại.

### Bước 3: Đánh giá từng yêu cầu

Đối chiếu ma trận yêu cầu chương trình. Với mỗi điều kiện, lưu:

- Kết luận: đạt, chưa đạt, chờ xác minh hoặc không áp dụng.
- Kết quả và minh chứng đã dùng.
- Quy tắc, phiên bản chính sách.
- Lý do nếu không đạt hoặc chưa xác định.
- Đơn vị xử lý và bước tiếp theo.

### Bước 4: Xử lý sai lệch và ngoại lệ

Phân luồng về nơi có thẩm quyền: điểm chưa chốt về đơn vị quản lý kết quả; tín chỉ chưa được công nhận về đơn vị xét công nhận; thông tin cá nhân sai về quản lý hồ sơ.

Người tổng hợp không được tự sửa điểm, tự cấp tín chỉ, tự miễn chuẩn hoặc chuyển một dòng “chờ” thành “đạt”. Ngoại lệ phải có căn cứ, phạm vi, người duyệt và thời điểm hiệu lực.

### Bước 5: Xác nhận và lập hồ sơ trình xét

Chỉ người được phân quyền mới xác nhận. Kết quả xác nhận cần gắn với một ảnh chụp dữ liệu cụ thể và mã hồ sơ. Danh sách trình duyệt là danh sách có phiên bản, không phải bảng dữ liệu thay đổi âm thầm sau khi ký.

### Bước 6: Bàn giao sang công nhận tốt nghiệp và cấp bằng

Bàn giao đúng hồ sơ được duyệt; nhận lại trạng thái xử lý và mã quyết định nếu có. Chưa được trình hoặc chưa được duyệt thì không tạo trạng thái “đã tốt nghiệp” chỉ vì công cụ tính toán báo đủ tín chỉ.

Nếu dữ liệu thay đổi trước khi bàn giao, cần đánh giá lại hoặc xin xác nhận lại tùy mức ảnh hưởng. Nếu đã có quyết định, chuyển sang quy trình điều chỉnh có thẩm quyền thay vì sửa lịch sử của đợt đã chốt.

## 8. Sản phẩm mẫu: vì sao có 123 tín chỉ vẫn chưa thể xác nhận?

Sinh viên **Minh**, khóa K23, thuộc `AM-HTTT-K23-CT2023.1`. Tại mốc chốt đợt D1, dữ liệu như sau:

| Khối | Kết quả được phép dùng ở D1 | Yêu cầu | Tình trạng |
|---|---:|---:|---|
| Đại cương | 18 | 18 | Đạt |
| Cơ sở ngành | 36 | 36 | Đạt |
| Chuyên ngành bắt buộc | 45 | 45 | Đạt |
| Tự chọn chuyên ngành | 12 | 12 | Đạt |
| Thực tập | 6 | 6 | Đạt |
| Đồ án tốt nghiệp | 0 | 3 | Chờ chốt kết quả sau phúc khảo |
| **Tổng được dùng** | **117** | **120** | **Chưa đủ căn cứ hoàn thành** |

Phần chi tiết gây nhầm lẫn:

- Khối tự chọn có 9 tín chỉ học nội bộ và 3 tín chỉ được công nhận từ cơ sở khác bằng quyết định đã có hiệu lực. Chính sách giả định cho tính 3 tín chỉ công nhận vào khối này, nhưng không đưa vào điểm trung bình.
- Trong 45 tín chỉ chuyên ngành, học phần Cơ sở dữ liệu 3 tín chỉ đã học hai lần. Lần đầu chưa đạt, lần học lại đã đạt. `AM-XTN-2026.2` quy định tín chỉ chỉ tích lũy một lần; kết quả học lại được dùng cho điểm trung bình trong tình huống này.
- Minh học thêm một học phần 3 tín chỉ ngoài danh mục tự chọn áp dụng cho K23. Kết quả này vẫn được lưu trên bảng điểm nhưng không bù được đồ án.
- Đồ án 3 tín chỉ có điểm ban đầu đạt, nhưng đang phúc khảo. Chính sách của đợt D1 yêu cầu chốt kết quả đồ án trước khi dùng để xác nhận.
- Các đăng ký dùng trong hồ sơ đã được chấp nhận; một lớp từng ở danh sách chờ đã chuyển sang đăng ký chính thức bằng giao dịch hợp lệ. Một xung đột lịch trước đó đã có quyết định xử lý, được lưu làm bằng chứng.

Nếu cộng sai 117 tín chỉ được dùng, 3 tín chỉ ngoài danh mục và 3 tín chỉ đồ án chưa chốt, người lập báo cáo sẽ thấy **123** và kết luận nhầm là dư 3 tín chỉ. Con số 123 không phải kết quả tích lũy hợp lệ cho chương trình tại D1.

### Sau khi xử lý

Giả sử kết quả phúc khảo được chốt là đạt, không thay đổi số tín chỉ; điểm trung bình tích lũy được tính lại là 2,45/4 và mọi chuẩn đầu ra đã có minh chứng hợp lệ.

Khi đó:

- Đồ án được dùng: 3 tín chỉ.
- Tổng đáp ứng chương trình: 120 tín chỉ.
- Từng khối yêu cầu đều đạt.
- Điểm trung bình đáp ứng ngưỡng 2,00.
- Hồ sơ có thể được xác nhận hoàn thành học thuật sau khi người có thẩm quyền kiểm tra.

Nếu còn một điều kiện trình xét chưa hoàn tất theo chính sách AM, hồ sơ phải thể hiện **“đã hoàn thành học thuật, chưa đủ điều kiện trình xét”** cùng lý do. Không được đổi thành “chưa hoàn thành chương trình” nếu điều kiện đó không thuộc hoàn thành học thuật; cũng không được báo “đã được cấp bằng”.

### Phiếu đầu ra từ D1 đến lần đánh giá được xác nhận

Phiếu học tập `AM-XN-MINH-01` tổng hợp chính dữ kiện của Minh, không bổ sung điểm hoặc quyết định còn thiếu vào lần D1. Các mã ảnh nguồn dưới đây chỉ nhận diện hai bộ dữ liệu giả định của ví dụ; khi vận hành phải tham chiếu ảnh nguồn thực tế.

| Thành phần | D1 / ảnh nguồn AM-S1 | Đánh giá lại / ảnh nguồn AM-S2 |
|---|---|---|
| Phạm vi | Minh; AM; K23; AM-HTTT-K23-CT2023.1; AM-XTN-2026.2 | Giữ đúng người học và các phiên bản áp dụng |
| Tín chỉ từng khối | Đại cương 18; cơ sở 36; bắt buộc 45; tự chọn 12; thực tập 6; đồ án 0 được dùng | 18; 36; 45; 12; 6; đồ án 3 đã chốt đạt |
| Tổng và khoản không dùng | Tổng 117; chưa tính đồ án 3 đang phúc khảo; không tính 3 ngoài danh mục hoặc lần học chưa đạt trùng học phần | Tổng 120; 3 ngoài danh mục và lần học cũ vẫn lưu lịch sử, không tăng tổng |
| Công nhận tín chỉ | 3 trong khối tự chọn có quyết định và ánh xạ hợp lệ, không tính điểm trung bình theo chính sách giả định | Giữ quyết định, ánh xạ và cách loại điểm khỏi phép tính |
| Điểm trung bình, chuẩn đầu ra | Chưa dùng kết quả đồ án chưa chốt để khẳng định đủ mọi điều kiện | 2,45/4; đạt ngưỡng 2,00; minh chứng chuẩn đầu ra đã xác minh theo giả định sau xử lý |
| Kết luận và chủ xử lý | Chờ chốt kết quả đồ án; chuyển đơn vị quản lý kết quả/phúc khảo có thẩm quyền | Đề xuất hoàn thành học thuật; trình người được phân quyền kiểm tra và xác nhận |
| Căn cứ giữ lại | Ma trận từng yêu cầu; kết quả đã chốt; quyết định công nhận; hồ sơ phúc khảo đang mở | Bằng chứng kết quả đồ án cuối cùng; bảng tính mới; liên kết AM-S1 và lịch sử kết luận |
| Đầu ra tiếp theo | Chưa bàn giao như hồ sơ đạt; thông báo rõ việc đang chờ, không yêu cầu học thêm thay đồ án | Chỉ bàn giao bản đã được xác nhận và đủ điều kiện trình xét; chờ quyết định công nhận và quy trình cấp bằng riêng |

**Kết thúc nhánh bình thường:** giả sử các điều kiện trình xét khác cũng đã hoàn tất, người có thẩm quyền kiểm tra AM-S2 và xác nhận hợp lệ. Hồ sơ bàn giao phải tham chiếu đúng bản xác nhận này; bên nhận phản hồi đã tiếp nhận cùng định danh hồ sơ, không tạo lần xác nhận mới chỉ vì tin gửi lặp. Đây là phần tiếp diễn giả định, không phải kết luận rằng tại D1 Minh đã tốt nghiệp.

**Ba lựa chọn thiết kế và lý do:**

1. **Đối chiếu từng khối trước khi tổng hợp:** giữ rõ đồ án còn chờ làm cho 117 tín chỉ hợp lệ không bị thay bằng 123 từ mọi dòng bảng điểm. Người xử lý biết chính xác cần chốt kết quả nào thay vì yêu cầu học thêm tùy ý.
2. **Tách tín chỉ được dùng khỏi tập điểm tính trung bình:** quyết định công nhận cho phép tích lũy 3 tín chỉ nhưng không tự tạo điểm quy đổi. Nhờ vậy việc đủ 120 không kéo theo một mẫu số GPA không có căn cứ.
3. **Xác nhận gắn ảnh nguồn và tách khỏi bàn giao:** AM-S2 được dùng để chứng minh người có quyền đã xác nhận cái gì; gửi thành công không thay cho công nhận tốt nghiệp, còn gửi lại không tạo hai hồ sơ cấp bằng.

**Ngoại lệ cần thử:** nếu trước xác nhận, nguồn AM-S3 sửa đồ án thành chưa đạt, dừng dùng đề xuất trên AM-S2 và đánh giá lại bằng căn cứ hợp lệ, không sửa lịch sử AM-S2. Nếu học thuật đã đủ nhưng nghĩa vụ chỉ chặn trao bằng còn mở, giữ kết quả học thuật đúng và chặn đúng cổng mà chính sách quy định. Nếu đã có quyết định công nhận rồi mới phát hiện sai, giữ bản đã ban hành và chuyển thẩm quyền xử lý quyết định, không tự thu hồi bằng từ phiếu tính lại.

## 9. Quy tắc quyết định cần diễn đạt rõ

| Điều kiện quan sát | Kết luận phù hợp | Bước tiếp theo |
|---|---|---|
| Đủ tổng nhưng thiếu học phần bắt buộc | Chưa hoàn thành chương trình | Nêu đúng yêu cầu thiếu; không bù bằng tín chỉ dư |
| Đủ các khối nhưng điểm trung bình dưới ngưỡng áp dụng | Chưa đáp ứng điều kiện học thuật của đợt xét | Xác định lộ trình xử lý theo chính sách, không tự làm tròn để đạt |
| Có quyết định công nhận nhưng ánh xạ sang chương trình khác | Chưa đủ căn cứ dùng cho yêu cầu đang xét | Xin đối chiếu hoặc quyết định thích hợp |
| Đủ học thuật, chứng chỉ chuẩn đầu ra chưa xác minh | Chưa xác nhận đầy đủ chuẩn đầu ra | Chuyển xác minh; không kết luận chứng chỉ không hợp lệ khi chưa kiểm tra |
| Đủ tất cả điều kiện, chưa có người có thẩm quyền xác nhận | Đề xuất đạt, chờ xác nhận | Trình đúng người có quyền |
| Đã xác nhận, dữ liệu ảnh hưởng bị sửa | Kết quả xác nhận cần xem xét lại | Vô hiệu hóa khả năng tiếp tục dựa vào bản cũ theo quy trình; tạo bản đánh giá mới |
| Đã có quyết định tốt nghiệp rồi phát hiện sai lệch | Sự cố sau phê duyệt | Chuyển quy trình điều chỉnh; không tự thu hồi hoặc sửa quyết định |

Mỗi dòng nên dẫn đến một lý do mà người học và cán bộ xử lý có thể hiểu. “Không đủ điều kiện” mà không chỉ ra thiếu gì, theo chính sách nào và xử lý ở đâu là một kết quả khó sử dụng.

Với điểm trung bình, cần xác định chính xác tập điểm được tính, trọng số, cách quy đổi và thời điểm làm tròn. Không suy ngưỡng đạt từ số hiển thị đã làm tròn trên màn hình.

## 10. Trạng thái, quyền hạn và kiểm soát thay đổi

Có thể mô hình hóa hồ sơ xác nhận theo luồng:

```mermaid
flowchart TD
    A["Tạo hồ sơ theo người học và chương trình"] --> B["Chốt mốc và phiên bản các nguồn"]
    B --> C["Đối chiếu từng khối, kết quả và chuẩn đầu ra"]
    C --> D{"Đủ căn cứ và đạt học thuật?"}
    D -->|Thiếu căn cứ| E["Chờ xác minh, giao đúng đơn vị xử lý"]
    E -->|Có nguồn hợp lệ| B
    D -->|Chưa đạt| F["Ghi yêu cầu thiếu và hướng xử lý"]
    F -->|Có thay đổi được tiếp nhận| B
    D -->|Đạt| G["Tách kết quả học thuật và điều kiện trình xét"]
    G --> H["Lập đề xuất theo đúng phạm vi xác nhận"]
    H --> I{"Nguồn còn khớp và người xác nhận đủ quyền?"}
    I -->|Không| J["Dừng xác nhận, rà soát lại căn cứ hoặc phân quyền"]
    J --> B
    I -->|Có| K["Xác nhận đúng bản đánh giá"]
    K --> L{"Đủ căn cứ để bàn giao hồ sơ xét?"}
    L -->|Chưa| M["Giữ kết quả học thuật và theo dõi điều kiện còn mở"]
    M -->|Đã đủ, xác nhận vẫn hiệu lực| L
    L -->|Đủ| N["Bàn giao theo định danh bản xác nhận"]
    N --> O["Đối soát tiếp nhận, không tự chuyển thành đã cấp bằng"]
```

Các nhánh “chưa đạt”, “trả lại” hoặc “hủy hồ sơ” cần có lý do và quyền thực hiện. Trạng thái tổng không thay thế trạng thái từng điều kiện. Một hồ sơ đang chờ bổ sung có thể có phần lớn yêu cầu đã đạt.

### Tách người kiểm tra và người phê duyệt

Cơ sở cần quy định ai được:

- Xem dữ liệu điểm và minh chứng.
- Đề xuất kết quả xét.
- Xác nhận tính hợp lệ của công nhận tín chỉ hoặc chuẩn đầu ra.
- Phê duyệt ngoại lệ.
- Xác nhận hoàn thành chương trình.
- Bàn giao hồ sơ và điều chỉnh kết quả đã xác nhận.

Không để thao tác “bỏ qua lỗi” trở thành một quyền chung không cần căn cứ.

### Thay đổi đồng thời và hiệu lực xác nhận

Tình huống thường gặp: cán bộ A mở hồ sơ đủ điều kiện; trong lúc đó đơn vị quản lý điểm cập nhật kết quả phúc khảo. Nếu A vẫn ký trên dữ liệu cũ, xác nhận sẽ không còn phản ánh dữ liệu hiện hành.

Yêu cầu nghiệp vụ là kiểm tra phiên bản dữ liệu khi xác nhận:

1. Xác định hồ sơ đang dựa trên phiên bản nào.
2. So sánh với phiên bản nguồn trước khi hoàn tất xác nhận.
3. Nếu thay đổi có thể ảnh hưởng kết luận, dừng xác nhận và yêu cầu đánh giá lại.
4. Giữ lịch sử bản đánh giá cũ; không ghi đè bằng một kết quả mới không có dấu vết.

Lặp lại thao tác bàn giao không được sinh hai hồ sơ cấp bằng cho cùng một kết quả được duyệt. Khóa nhận diện cần gắn với hồ sơ người học, chương trình hoặc văn bằng đang xét và phiên bản quyết định liên quan; không đơn giản dùng mã sinh viên cho mọi văn bằng suốt đời.

## 11. Hồ sơ đầu ra phải đủ để giải trình

Một phiếu xác nhận hoặc bản ghi điện tử cần có:

| Nhóm thông tin | Nội dung quan trọng |
|---|---|
| Phạm vi | Cơ sở, người học, khóa, ngành, chương trình áp dụng |
| Căn cứ | Phiên bản chương trình, chính sách, quyết định chuyển tiếp và ngoại lệ |
| Dữ liệu tham chiếu | Mốc chốt, phiên bản điểm, hồ sơ tín chỉ công nhận, chuẩn đầu ra |
| Kết quả đối chiếu | Yêu cầu nào đạt, bằng kết quả nào; tổng tín chỉ theo từng khối |
| Kết quả tính toán | Điểm trung bình, cách tính, số tín chỉ dùng; lý do loại trừ |
| Điểm còn mở | Nội dung chờ, chủ thể xử lý, ảnh hưởng đến bước tiếp theo |
| Xác nhận | Người đề xuất, người xác nhận, thời điểm, phiên bản hồ sơ |
| Liên kết sau xác nhận | Đợt xét, hồ sơ bàn giao, quyết định và hồ sơ văn bằng nếu đã phát sinh |

Minh chứng có thể nằm ở kho nguồn được phân quyền, không cần sao chép toàn bộ hồ sơ cá nhân vào mọi báo cáo. Người nhận chỉ được thấy dữ liệu cần cho nhiệm vụ của mình.

Khi người học hỏi “Tôi đã học đủ mà sao chưa được xác nhận?”, hệ thống cần trả lời được bằng một đối chiếu cụ thể. Ví dụ:

> Bạn đã hoàn thành 117/120 tín chỉ theo chương trình AM-HTTT-K23-CT2023.1. Đồ án 3 tín chỉ đang chờ chốt kết quả phúc khảo nên chưa được dùng trong đợt D1. Học phần ngoài danh mục không thay thế yêu cầu đồ án.

Không dùng câu “bạn thiếu 3 tín chỉ” mà bỏ qua việc nguyên nhân thực tế là chờ chốt kết quả, không phải bắt buộc đăng ký học thêm.

## 12. Các tình huống cần kiểm chứng trước khi đưa vào vận hành

Đây là các tình huống kiểm chứng hành vi nghiệp vụ, không phải quy định áp dụng chung:

1. **Đủ tổng, thiếu khối:** Có 123 tín chỉ hợp lệ nhưng thiếu một học phần bắt buộc. Hệ thống không xác nhận hoàn thành.
2. **Học lại:** Hai lần đăng ký cùng học phần 3 tín chỉ; kết quả tích lũy chỉ 3 tín chỉ, điểm trung bình theo đúng phiên bản chính sách.
3. **Thi lại:** Thêm một lần thi không làm tăng số tín chỉ hoặc tự sinh lần đăng ký mới.
4. **Công nhận và học nội bộ trùng nhau:** Cùng đáp ứng một yêu cầu; không được cộng hai lần nếu chính sách không cho phép.
5. **Danh sách chờ:** Chưa chuyển sang đăng ký chính thức; không coi sự hiện diện trong danh sách lớp dự kiến là bằng chứng hoàn thành.
6. **Nguồn kết quả có ngoại lệ:** Đăng ký vượt điều kiện tiên quyết đã có quyết định hợp lệ; không tự đánh hỏng hồ sơ chỉ vì quy tắc mặc định báo lỗi.
7. **Phúc khảo sát mốc chốt:** Kết quả thay đổi sau bản đánh giá đầu tiên; hồ sơ phụ thuộc phải được đánh giá lại trước xác nhận.
8. **Đổi chương trình:** Cùng bộ điểm nhưng chuyển sang chương trình mới bằng quyết định hợp lệ; kết quả đối chiếu có thể đổi và phải giải thích được.
9. **Chuẩn đầu ra chưa xác minh:** Phân biệt chờ xác minh với không đạt; giao đúng đơn vị xử lý.
10. **Thay đổi trong lúc ký:** Có cập nhật nguồn ảnh hưởng kết luận; không xác nhận bằng bản cũ.
11. **Bàn giao lặp:** Gửi lại cùng hồ sơ không tạo hai yêu cầu cấp văn bằng.
12. **Sai lệch sau phê duyệt:** Giữ dấu vết và chuyển quy trình điều chỉnh; không sửa âm thầm bản đã duyệt.

Báo cáo theo đợt nên tách ít nhất: đã xác nhận, chưa đạt, chờ xác minh và chưa được xử lý. Không tính nhóm chờ xác minh vào tỷ lệ không đạt học thuật.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Cộng mọi dòng bảng điểm để kết luận đủ 120 | Tính cả môn ngoài danh mục hoặc đồ án chưa chốt, che yêu cầu bắt buộc còn chờ | Lập ma trận yêu cầu với từng kết quả được dùng; báo riêng tổng hiển thị và tổng hợp lệ |
| Tính hai lần học hoặc lần thi thành nhiều khoản tín chỉ | Nhầm lịch sử đánh giá với nhiều học phần được hoàn thành | Chọn kết quả theo chính sách học lại/thi lại; giữ lịch sử nhưng tích lũy đúng số tín chỉ một lần |
| Cho tín chỉ công nhận vào GPA dù chưa có điểm quy đổi được phép | Tổng tín chỉ và tập điểm có phạm vi khác nhau, làm sai trọng số hoặc mẫu số | Lưu quyết định, ánh xạ và cách tính điểm; loại khỏi GPA khi chính sách yêu cầu, không tạo điểm giả |
| Coi minh chứng đang xác minh là trượt chuẩn hoặc tự cho đạt | Thiếu căn cứ bị biến thành kết luận học thuật sai | Giữ trạng thái chờ, nêu dữ liệu thiếu, đơn vị chịu trách nhiệm và bằng chứng cần để đóng việc |
| Dùng cờ đủ điều kiện để thông báo đã cấp bằng | Gộp kiểm tra, xác nhận, công nhận và phát hành thành một sự kiện | Tách từng kết quả và thẩm quyền; chỉ thông báo giai đoạn thực sự đã có bằng chứng |
| Tiếp tục ký hoặc bàn giao trên bản đã bị thay đổi nguồn | Xác nhận dựa vào điều kiện không còn đúng; lịch sử không tái hiện được | So phiên bản trước thao tác, dừng phần bị ảnh hưởng, lập đánh giá/xác nhận mới và giữ bản cũ |
| Gửi lại hồ sơ bằng cách tạo thêm yêu cầu cấp bằng | Nhầm lỗi chuyển giao với lần công nhận mới | Dùng cùng định danh người học, chương trình và bản xác nhận; đối soát bên nhận trước khi thử lại |

## Bài thực hành

Bài 1–3 dùng Trường An Minh, khóa K23 và các phiên bản giả định ở trên. Không cộng các hồ sơ với nhau. Năm yêu cầu dùng chung được nêu sau Hồ sơ C.

### Bài 1. Đủ số hiển thị nhưng đồ án chưa chốt

**Hồ sơ A:**

- Đại cương 18, cơ sở ngành 36, chuyên ngành bắt buộc 45, tự chọn đúng danh mục 12, thực tập 6 tín chỉ đều đạt và đã chốt.
- Đồ án 3 tín chỉ đang phúc khảo; chính sách đợt xét yêu cầu chốt trước khi dùng.
- Học thêm 3 tín chỉ ngoài danh mục.
- Điểm trung bình hiện có 2,45; chuẩn đầu ra đã được xác minh.
- Không có dữ kiện để suy đoán kết quả phúc khảo.

### Bài 2. Công nhận tín chỉ và kết quả học lại

**Hồ sơ B:**

- Đủ sáu khối, tổng 120 tín chỉ được phép dùng.
- Trong 120 tín chỉ có 3 tín chỉ được công nhận; chính sách cho tích lũy nhưng loại khỏi điểm trung bình.
- Có thêm một lần học chưa đạt của học phần đã học lại thành công, không làm tăng tín chỉ.
- Điểm trung bình tính đúng chính sách là 2,15; chuẩn đầu ra và mọi điều kiện trình xét đều hoàn tất.
- Chưa có người có thẩm quyền xác nhận, chưa có quyết định tốt nghiệp.

### Bài 3. Nguồn thay đổi sau xác nhận

**Hồ sơ C:**

- Đã được xác nhận bằng bản đánh giá V1.
- Trước khi bàn giao, một kết quả học phần bắt buộc trong V1 được sửa từ đạt thành không đạt bằng quy trình sửa điểm hợp lệ.
- Chưa có kết quả khác thay thế và chưa có quyết định tốt nghiệp.

Yêu cầu đầu ra cho Bài 1–3:

1. Xác định kết luận học thuật và bước tiếp theo cho từng hồ sơ.
2. Nêu số tín chỉ được phép dùng cho A tại mốc xét và giải thích vì sao tín chỉ ngoài danh mục không giải quyết được vấn đề.
3. Nêu ít nhất bốn loại bằng chứng cần giữ cho B.
4. Với C, cho biết điều gì phải xảy ra với V1 và hồ sơ bàn giao.
5. Viết thông báo ngắn cho A, tránh khiến người học hiểu rằng phải học thêm ngay.

### Bài 4. Thiết kế bàn giao không trùng và đúng phạm vi

Ca độc lập AM-D04 dùng AM-HTTT-K23-CT2023.1 và AM-XTN-2026.2. Nguồn S4 đã chốt đủ sáu khối: 18, 36, 45, 12, 6 và 3 tín chỉ; GPA tính đúng quy tắc là 2,30/4, chuẩn đầu ra và điều kiện trình xét đều đã được xác minh đạt. Người Q có quyền xác nhận; phiếu XN-D04-v1 trên S4 đã được Q xác nhận hợp lệ, chưa có quyết định công nhận tốt nghiệp. Hai thông điệp M1 và M2 cùng tham chiếu XN-D04-v1 được gửi đến nơi lập hồ sơ xét; M1 đã được tiếp nhận, M2 là gửi lặp nguyên vẹn. Trong nhánh độc lập, trước khi gửi bất kỳ thông điệp nào, nguồn S5 thay kết quả thực tập 6 tín chỉ từ đạt sang chưa đạt bằng quy trình hợp lệ và không có kết quả thay thế.

Yêu cầu: thiết kế tối thiểu bốn tiêu chí Given–When–Then cho nhánh bình thường, thông điệp lặp, phân quyền và nhánh S5. Mỗi tiêu chí nêu phiên bản và trạng thái đầu ra; chỉ rõ những bằng chứng phải giữ, không giả định quyết định tốt nghiệp hoặc văn bằng đã được cấp.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1 (A):** Có 117 tín chỉ được dùng tại mốc xét; đồ án chưa đủ căn cứ để tính. Còn 3 tín chỉ ngoài danh mục nhưng không thay thế đồ án bắt buộc. Kết luận là chờ chốt kết quả cho yêu cầu đồ án, chưa thể xác nhận hoàn thành. Khi có kết quả cuối cùng, đánh giá lại cả phần bị ảnh hưởng, không mặc định phúc khảo sẽ đạt.

Thông báo phù hợp:

> Hồ sơ của bạn đang chờ chốt kết quả phúc khảo đồ án 3 tín chỉ. Các khối còn lại đã được đối chiếu đủ theo chương trình K23. Sau khi có kết quả cuối cùng, trường sẽ đánh giá lại hồ sơ; hiện chưa có căn cứ yêu cầu bạn học thêm một học phần khác.

**Bài 2 (B):** Đạt các điều kiện theo dữ kiện đề bài, ở mức đề xuất đạt và chờ người có thẩm quyền xác nhận. Không được gắn trạng thái đã tốt nghiệp hoặc đã cấp bằng. Cần giữ căn cứ chương trình và chính sách, kết quả đã chốt, quyết định công nhận cùng ánh xạ, quy tắc chọn kết quả học lại, bảng tính điểm trung bình, minh chứng chuẩn đầu ra và xác nhận các điều kiện trình xét. Sau xác nhận mới bàn giao theo quy trình.

**Bài 3 (C):** V1 không còn đủ căn cứ để tiếp tục bàn giao như một hồ sơ đạt. Giữ V1 làm lịch sử, ghi lý do cần xem xét lại, dừng bước bàn giao dựa trên V1 và tạo bản đánh giá mới từ kết quả đã sửa. Nếu không có căn cứ thay thế hợp lệ, hồ sơ mới thể hiện thiếu học phần bắt buộc. Không xóa lịch sử và không gọi đây là thu hồi bằng, vì đề bài chưa có quyết định tốt nghiệp hay văn bằng đã cấp.

**Bài 4.** Bốn tiêu chí nghiệm thu mẫu:

1. **Given** XN-D04-v1 được Q xác nhận trên S4 và mọi điều kiện trình xét đạt, **When** nơi lập hồ sơ xét tiếp nhận M1, **Then** ghi một hồ sơ bàn giao tham chiếu đúng XN-D04-v1/S4; trạng thái là đã tiếp nhận để xét, chưa phải đã công nhận tốt nghiệp hoặc đã cấp bằng.
2. **Given** M1 đã được tiếp nhận, **When** M2 gửi lại cùng bản xác nhận và phạm vi, **Then** đối soát với hồ sơ hiện hữu, giữ một hồ sơ nghiệp vụ và lưu hai lần truyền; không coi hai thông điệp là hai kết quả hoàn thành.
3. **Given** người R không có quyền xác nhận, **When** R đề nghị xác nhận một bản mới từ cùng S4, **Then** không tạo dấu xác nhận có hiệu lực; giữ XN-D04-v1 theo lịch sử và chuyển yêu cầu cho người đủ quyền. Đủ dữ liệu không tự cấp quyền cho người thao tác.
4. **Given** nhánh độc lập chưa gửi M1 và S5 đã thay thực tập thành chưa đạt, **When** kiểm tra trước bàn giao, **Then** dừng dùng XN-D04-v1 như hồ sơ đạt, lập đánh giá mới trên S5: khối thực tập thiếu 6, tổng được dùng 114, chưa hoàn thành học thuật theo dữ kiện. Giữ S4/XN-D04-v1, căn cứ sửa điểm, S5, người xử lý và quan hệ phiên bản; không tự gọi đó là thu hồi bằng vì chưa có bằng.

Ngoài định danh hồ sơ và xác nhận, lưu phạm vi chương trình/chính sách, mốc nguồn, kết quả từng điều kiện, quyền của Q và phản hồi bên nhận. Chỉ chia sẻ liên kết bằng chứng phù hợp quyền của đơn vị nhận, không gửi toàn bộ hồ sơ cá nhân chỉ để xử lý tin lặp.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao phải phân biệt tổng tín chỉ trên bảng điểm với tổng được dùng cho chương trình?
2. Một kết quả công nhận có thể làm đủ tín chỉ nhưng không làm đổi điểm trung bình trong trường hợp nào?
3. Chờ xác minh chuẩn đầu ra khác với không đạt chuẩn ở hành động tiếp theo ra sao?
4. Nếu nghĩa vụ chỉ chặn trao bằng còn mở, có nên đổi một kết quả hoàn thành học thuật đúng thành chưa hoàn thành không?
5. Vì sao kiểm tra đúng chương trình tại lần chạy đầu chưa đủ để xác nhận sau khi nguồn bị sửa?
6. Phản hồi đã nhận hồ sơ bàn giao chứng minh điều gì, và chưa chứng minh điều gì?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Bảng điểm giữ lịch sử và kết quả ngoài yêu cầu; tổng được dùng còn phải qua quy tắc chọn kết quả, ánh xạ và chốt hiệu lực. Gộp hai số che học phần bắt buộc thiếu hoặc tín chỉ trùng.
2. Khi chính sách và quyết định cho phép tích lũy nhưng không đưa kết quả đó vào phép tính điểm trung bình. Cần giữ riêng tập tín chỉ và tập điểm, không tự quy đổi điểm hoặc đưa tín chỉ vào mẫu số.
3. Chờ xác minh cần bổ sung/xác thực bằng chứng bởi chủ thể có quyền trước khi kết luận. Không đạt đã có căn cứ về điều kiện chưa đáp ứng và cần hướng xử lý học vụ; hai trạng thái không có cùng lý do hoặc trách nhiệm xử lý.
4. Không nếu điều kiện đó đúng là chỉ áp dụng tại cổng trao bằng theo chính sách. Giữ kết quả học thuật đúng, theo dõi nghĩa vụ và chặn đúng bước; cũng không được tự trao bằng khi cổng đó chưa đạt.
5. Kết quả đúng là kết quả trên một bộ nguồn cụ thể. Một thay đổi điểm hoặc phúc khảo có thể làm yêu cầu không còn đạt, nên phải so phiên bản và đánh giá lại phần liên quan trước ký, không dùng dấu kiểm cũ cho nguồn mới.
6. Nó chứng minh nơi nhận đã tiếp nhận đúng hồ sơ hoặc chỉ rõ lỗi chuyển giao. Chưa chứng minh hồ sơ đã được công nhận tốt nghiệp, cấp bằng hay trao bằng; các kết quả này cần bằng chứng và thẩm quyền riêng.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Xác định đúng người học, cơ sở, khóa, chương trình và phiên bản chính sách của lần xét.
- [ ] Mỗi yêu cầu truy được kết quả có hiệu lực, ánh xạ và lý do loại trừ phần không dùng.
- [ ] Tổng tín chỉ hợp lệ tính từ từng khối; phần dư hoặc môn ngoài danh mục không tự bù yêu cầu bắt buộc.
- [ ] Lần học lại, lần thi và công nhận trùng không làm tích lũy nhiều lần cho cùng yêu cầu.
- [ ] Tập điểm, trọng số và mẫu số GPA tuân chính sách; không tự tạo điểm cho tín chỉ công nhận.
- [ ] Phúc khảo hoặc chuẩn đầu ra chưa xác minh có trạng thái chờ, chủ xử lý và bằng chứng đóng cụ thể.
- [ ] Điều kiện học thuật, trình xét, cấp và trao bằng được gắn đúng cổng, không tự mở rộng điều kiện.
- [ ] Hồ sơ đã xác nhận lưu ảnh nguồn, phiên bản, phạm vi và người có quyền tại thời điểm xác nhận.
- [ ] Thay đổi nguồn trước bàn giao được so phiên bản, dừng phần bị ảnh hưởng và giữ lịch sử đánh giá lại.
- [ ] Thay đổi sau quyết định đi qua quy trình có thẩm quyền, không tự sửa hoặc thu hồi văn bản.
- [ ] Gửi lặp cùng bản xác nhận không tạo thêm hồ sơ nghiệp vụ; đối soát được từng lần tiếp nhận.
- [ ] Đơn vị nhận chỉ thấy dữ liệu và liên kết bằng chứng cần thiết cho nhiệm vụ được phân quyền.

## 14. Điểm cần nhớ

- Xác nhận hoàn thành là đối chiếu **đúng người, đúng chương trình, đúng phiên bản chính sách và đúng bằng chứng**, không chỉ cộng tín chỉ.
- Phải tách học phần, lớp học phần, kỳ học, lần đăng ký và lần thi để tránh đếm trùng hoặc dùng kết quả chưa hợp lệ.
- Học lại, phúc khảo và công nhận tín chỉ chỉ có ý nghĩa khi gắn với quy tắc áp dụng và quyết định có hiệu lực.
- Kết quả chờ xác minh phải có lý do và nơi xử lý; không biến thành “đạt” hoặc “không đạt” cho tiện tổng hợp.
- Hoàn thành học thuật, đủ điều kiện trình xét, công nhận tốt nghiệp và cấp bằng là các kết quả khác nhau.
- Một xác nhận có giá trị phải tái hiện được căn cứ tại thời điểm ký và phát hiện được những thay đổi khiến nó cần được xem xét lại.

## Tài liệu tham khảo

Các tài liệu dưới đây dùng để tra cứu khung đào tạo, công nhận tín chỉ và ranh giới quản lý văn bằng. Khi áp dụng thực tế phải kiểm tra phạm vi, hiệu lực, sửa đổi và điều khoản chuyển tiếp cùng quy chế của đúng cơ sở/khóa. Các mã và con số An Minh là giả định, không quy đổi trực tiếp tín chỉ của ví dụ sang ECTS.

1. **Bộ Giáo dục và Đào tạo, Thông tư 56/2026/TT-BGDĐT, Quy chế đào tạo trình độ đại học.** Tra cứu khung đánh giá kết quả, hoàn thành yêu cầu đào tạo và công nhận tốt nghiệp; đối chiếu với quy chế cơ sở trước khi xác định điều kiện của từng hồ sơ. [Trang văn bản Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=219044&orggroupid=4&pageid=27160).
2. **Bộ Giáo dục và Đào tạo, Thông tư 10/2026/TT-BGDĐT, Quy chế văn bằng, chứng chỉ của hệ thống giáo dục quốc dân.** Tra cứu phạm vi quản lý, hồ sơ và thẩm quyền liên quan văn bằng để tách xác nhận hoàn thành khỏi cấp hoặc trao văn bằng, không suy hiệu lực văn bằng từ một báo cáo tính toán. [Trang văn bản Chính phủ](https://vanban.chinhphu.vn/?docid=217140&pageid=27160).
3. **European Commission, ECTS Users’ Guide 2015.** Tra cứu nguyên tắc tích lũy/công nhận và tính minh bạch của hồ sơ kết quả để phân biệt kết quả nguồn với khả năng đáp ứng chương trình đích; không thay thế chính sách GPA hoặc quy chế Việt Nam. [European Education Area](https://education.ec.europa.eu/document/ects-users-guide-2015).
