# Kiểm tra tín chỉ bắt buộc và khối lượng tự chọn

> **Trọng tâm bài học:** Kiểm tra tín chỉ theo từng yêu cầu của đúng chương trình áp dụng, không dùng một tổng tích lũy để thay cho phần bắt buộc và các nhóm tự chọn. **Nguyên tắc cốt lõi:** Một kết luận đạt phải có phương án phân bổ bằng chứng hợp lệ, không đếm trùng và giải thích được tại mốc chốt dữ liệu.

## Mục tiêu học tập

- Phân biệt khối lượng tích lũy hợp lệ với khối lượng phân bổ vào từng yêu cầu chương trình.
- Tính phần bắt buộc, từng nhóm tự chọn và tổng tín chỉ sau loại trùng các lần học, lần thi.
- Kiểm chứng phương án phân bổ học phần đa nhóm và phát hiện kết luận sai do cộng chéo.
- Áp dụng đúng quyết định công nhận, phúc khảo hoặc thu hồi theo phiên bản và thời điểm hiệu lực.
- Thiết kế phiếu kết quả xét có danh sách thiếu, bằng chứng và điều kiện buộc xét lại.

## 1. Mục tiêu của phép kiểm tra

Trong xét tốt nghiệp, con số “đã tích lũy 120 tín chỉ” chưa trả lời được sinh viên đã hoàn thành chương trình hay chưa. Sinh viên có thể học thừa nhiều học phần tự chọn nhưng vẫn thiếu một học phần bắt buộc, hoặc đủ tổng tín chỉ tự chọn nhưng thiếu khối lượng trong một nhóm chuyên môn.

Bài học này tập trung vào ba câu hỏi nghiệp vụ:

1. Những kết quả nào được phép trở thành bằng chứng tích lũy tín chỉ?
2. Các tín chỉ đó đáp ứng yêu cầu nào của chương trình áp dụng cho sinh viên?
3. Có tồn tại một cách phân bổ hợp lệ đáp ứng đồng thời phần bắt buộc, các nhóm tự chọn và tổng khối lượng yêu cầu không?

Kết quả ở đây chỉ là **kết luận về cấu trúc tín chỉ**. Đạt cấu trúc tín chỉ chưa đồng nghĩa đủ mọi điều kiện tốt nghiệp. Điểm trung bình, chuẩn đầu ra, thời gian đào tạo, nghĩa vụ học phí và quyết định công nhận tốt nghiệp cần các phép kiểm tra riêng theo quy định của cơ sở đào tạo.

Tất cả tên cơ sở, mã học phần, ngưỡng và chính sách trong ví dụ dưới đây đều là giả định học tập. Không dùng chúng như quy định học vụ chung hoặc quy định hiện hành của một trường cụ thể.

## 2. Phân biệt đối tượng trước khi cộng tín chỉ

| Đối tượng | Ý nghĩa trong phép xét | Sai lầm cần tránh |
|---|---|---|
| Học phần | Đơn vị nội dung có mã, phiên bản và khối lượng tín chỉ | Đếm hai mã tương đương như hai học phần độc lập |
| Lớp học phần | Một đợt tổ chức giảng dạy của học phần, có lịch, giảng viên và sức chứa | Cộng tín chỉ mỗi khi sinh viên xuất hiện trong một lớp |
| Kỳ học | Khoảng thời gian tổ chức đăng ký, học, thi và công bố kết quả | Suy ra đã tích lũy vì kỳ học đã kết thúc |
| Lần đăng ký | Việc một sinh viên đăng ký một lớp học phần ở một kỳ cụ thể | Cộng cả lần học trước và lần học lại |
| Lần thi | Một lần đánh giá gắn với lần đăng ký hoặc cơ chế thi được phép | Cộng thêm tín chỉ khi sinh viên thi lại hoặc thi bổ sung |
| Kết quả chính thức | Kết quả đã được xác nhận theo quy trình học vụ | Dùng điểm dự kiến, điểm chưa khóa hoặc đơn phúc khảo chưa giải quyết |
| Quyết định công nhận tín chỉ | Bằng chứng cho phép sử dụng kết quả ngoài chương trình hoặc ngoài cơ sở | Dùng tín chỉ trên bảng điểm bên ngoài thay cho số được công nhận |
| Yêu cầu chương trình | Điều kiện bắt buộc hoặc nhóm lựa chọn của phiên bản chương trình | Gộp tất cả học phần đã đạt vào một tổng duy nhất |

Một sinh viên có hai lần đăng ký học phần 3 tín chỉ và ba lần thi liên quan không có nghĩa đã tích lũy 15 tín chỉ. Phải quy các kết quả về đúng học phần hoặc đơn vị tương đương, áp dụng chính sách chọn kết quả và chỉ ghi nhận khối lượng được phép.

## 3. Khóa đúng chương trình và chính sách xét

### 3.1. Những thông tin phải được xác định

Trước khi tính, hồ sơ xét phải xác định được:

- Cơ sở đào tạo, đơn vị quản lý và chương trình/ngành của sinh viên.
- Khóa tuyển sinh và phiên bản chương trình đang áp dụng.
- Quyết định chuyển chương trình, chuyển ngành hoặc điều chỉnh áp dụng cá nhân, nếu có.
- Phiên bản chính sách về tích lũy tín chỉ, học lại, thay thế và công nhận tín chỉ.
- Đợt xét và thời điểm chốt dữ liệu.
- Những quyết định học vụ đã có hiệu lực tại thời điểm chốt.

Không mặc định dùng chương trình mới nhất chỉ vì đó là bản đang hiển thị trên cổng đào tạo. Cũng không chỉ dựa vào năm tuyển sinh nếu sinh viên đã chuyển sang chương trình khác theo quyết định riêng.

Nếu không xác định được phiên bản áp dụng, phép xét phải trả về trạng thái thiếu dữ liệu với lý do cụ thể. Không tự chọn một phiên bản để có kết quả.

### 3.2. Hợp đồng chính sách cho ví dụ xuyên suốt

Ví dụ sử dụng cơ sở giả định **Học viện Hướng Dương**, chương trình **HD-CNTT-K25-v1**, áp dụng cho khóa K25. Chính sách tích lũy giả định là **HD-TC-2025.2**. Hồ sơ minh họa được chốt tại **D0**, tức mốc chốt của đợt xét đang phân tích.

| Hạng mục | Quy tắc của ví dụ |
|---|---|
| Tổng khối lượng chương trình | Tối thiểu 120 tín chỉ |
| Phần bắt buộc | Hoàn thành toàn bộ danh mục, tổng 72 tín chỉ |
| Tự chọn chuyên ngành, ký hiệu CN | Tối thiểu 24 tín chỉ |
| Tự chọn liên ngành, ký hiệu LN | Tối thiểu 18 tín chỉ |
| Tự chọn tự do, ký hiệu TD | Tối thiểu 6 tín chỉ từ danh mục được chấp nhận |
| Tổng tự chọn | Tối thiểu 48 tín chỉ và đồng thời đạt từng nhóm |
| Học phần thuộc nhiều nhóm | Được chọn một nhóm phân bổ; không cộng lặp tín chỉ giữa các nhóm trên |
| Học lại, cải thiện | Một học phần chỉ mang tín chỉ một lần nếu có kết quả đạt chính thức còn hiệu lực |
| Thi lại | Là bằng chứng kết quả cho học phần; không sinh tín chỉ độc lập |
| Công nhận ngoài cơ sở | Chỉ tính theo quyết định công nhận đã có hiệu lực, với số tín chỉ đích được duyệt |
| Giáo dục thể chất trong ví dụ | Theo dõi hoàn thành riêng; không cộng vào 120 tín chỉ |
| Học phần ngoài danh mục | Không tự động tính vào chương trình dù đã có kết quả đạt |
| Điểm đang phúc khảo | Dùng kết quả chính thức còn hiệu lực tại D0 cho đến khi có quyết định thay đổi |

Trong ví dụ, không đặt trần cho số tín chỉ tự chọn đã học vượt mức tối thiểu. Tuy nhiên, khối lượng thừa không thay được yêu cầu còn thiếu ở phần bắt buộc hoặc nhóm khác. Một trường khác có thể đặt giới hạn khối lượng, điều kiện chọn học phần hoặc cách xử lý học lại khác; khi đó phải thay toàn bộ quy tắc liên quan bằng phiên bản chính sách của trường đó.

## 4. Biểu diễn cấu trúc yêu cầu thay vì chỉ lưu tổng

### 4.1. Phần bắt buộc là danh mục phải hoàn thành

Với mỗi học phần bắt buộc, cần biết:

- Mã và phiên bản học phần trong chương trình áp dụng.
- Tín chỉ yêu cầu.
- Có chấp nhận học phần thay thế hoặc tương đương hay không.
- Bằng chứng nào đã đáp ứng yêu cầu.
- Quyết định nào cho phép thay thế, nếu dùng mã khác.
- Phần còn thiếu hoặc lý do chưa được ghi nhận.

Điều kiện “đủ 72 tín chỉ bắt buộc” phải đi kèm “đã hoàn thành mọi yêu cầu bắt buộc”. Hai điều kiện này không luôn tương đương nếu chương trình có học phần thay thế khác khối lượng hoặc có dữ liệu phân loại sai.

Ví dụ, một học phần ngoài danh mục có 6 tín chỉ không tự lấp được khóa luận bắt buộc 6 tín chỉ. Muốn thay thế phải có phương án được phê duyệt và cách quy đổi rõ ràng.

Một yêu cầu kiểu “chọn một trong hai học phần A hoặc B” cần được mô hình hóa thành một lựa chọn được phép, không biến cả A và B thành hai nghĩa vụ bắt buộc. Ngược lại, yêu cầu “hoàn thành cả A và B” không thể được coi là đạt khi mới có tổng tín chỉ tương đương từ một học phần khác.

### 4.2. Phần tự chọn có nhiều lớp ràng buộc

Một nhóm tự chọn có thể quy định đồng thời:

- Danh mục được chọn.
- Số tín chỉ tối thiểu.
- Số học phần tối thiểu, nếu có.
- Số tín chỉ tối đa được sử dụng, nếu có.
- Học phần lõi của nhóm bắt buộc phải có.
- Quan hệ loại trừ giữa các học phần có nội dung trùng lặp.
- Phạm vi khóa, chuyên ngành hoặc cơ sở được phép áp dụng.

“Chọn ít nhất hai học phần” và “đạt ít nhất 6 tín chỉ” là hai yêu cầu khác nhau. Hai học phần 2 tín chỉ không đáp ứng ngưỡng 6. Một học phần 6 tín chỉ cũng không đáp ứng yêu cầu ít nhất hai học phần.

Đối với chương trình có nhóm con, cần kiểm tra nhóm con trước khi kết luận nhóm cha. Ví dụ, 48 tín chỉ tự chọn trong ví dụ phải đáp ứng CN 24, LN 18 và TD 6; không chỉ kiểm tra tổng 48.

### 4.3. Phân biệt khối lượng hợp lệ và khối lượng dùng để đáp ứng

Báo cáo nên tách hai con số:

- **Khối lượng hợp lệ đã tích lũy:** tín chỉ từ các học phần được chương trình chấp nhận, sau loại trùng và áp dụng quyết định công nhận.
- **Khối lượng phân bổ vào yêu cầu:** phần bằng chứng được dùng cho một phương án đáp ứng các yêu cầu cụ thể.

Một sinh viên có thể có 30 tín chỉ CN hợp lệ trong khi nhóm chỉ yêu cầu 24. Sáu tín chỉ thừa vẫn có thể là kết quả học tập hợp lệ, nhưng không được chuyển sang LN nếu danh mục và chính sách không cho phép.

Không xóa học phần thừa khỏi lịch sử học tập để làm đẹp báo cáo. Hãy ghi rõ học phần hợp lệ nhưng chưa cần dùng, học phần không thuộc chương trình và học phần bị loại vì trùng là ba tình huống khác nhau.

## 5. Chọn bằng chứng tích lũy

### 5.1. Học lại và nhiều lần thi

Quy trình lựa chọn bằng chứng cần trả lời theo đúng chính sách áp dụng:

1. Các lần đăng ký có cùng thuộc một đơn vị học phần để xét tích lũy không?
2. Kết quả nào đã chính thức và còn hiệu lực?
3. Trạng thái đạt được xác định theo thang điểm và chuẩn đạt nào?
4. Khi có nhiều kết quả, cách chọn kết quả để tích lũy là gì?
5. Cách chọn điểm tính trung bình có khác cách xác định tín chỉ đã đạt không?

Theo HD-TC-2025.2 giả định, nếu có một kết quả đạt chính thức còn hiệu lực, học phần có thể được ghi nhận tín chỉ một lần. Chính sách về điểm trung bình không được suy ra từ quy tắc này.

Do đó, học phần M12 có hai lần đăng ký đều đạt, mỗi lần 3 tín chỉ, vẫn chỉ đóng góp 3 tín chỉ. Lần thi bổ sung làm thay đổi kết quả được dùng không được tạo thêm một “học phần đã tích lũy” mới.

Nếu quyết định học vụ hủy một kết quả, phải xét lại tập bằng chứng còn hiệu lực. Không giữ tín chỉ chỉ vì lần xét trước đã tính.

### 5.2. Phúc khảo và kết quả chưa chính thức

Phúc khảo là một quá trình có thể dẫn tới thay đổi kết quả, không phải bằng chứng tự động đạt.

- Điểm hiện hành không đạt, đơn phúc khảo đang xử lý: chưa có tín chỉ từ học phần đó.
- Điểm hiện hành đạt, đơn phúc khảo đang xử lý: ví dụ vẫn dùng kết quả chính thức còn hiệu lực theo HD-TC-2025.2.
- Quyết định phúc khảo đã có hiệu lực trước D0: dùng kết quả được điều chỉnh.
- Quyết định có sau D0: không âm thầm sửa bản chốt cũ; tạo kết quả xét lại theo quy trình của đợt xét.

Nếu cơ sở quy định phải tạm dừng xét khi đang phúc khảo thì áp dụng quy định đó, không dùng cách xử lý của ví dụ để thay thế.

### 5.3. Công nhận tín chỉ, thay thế và miễn học

Công nhận cần có ít nhất: kết quả nguồn, yêu cầu đích, số tín chỉ được công nhận, quyết định phê duyệt, ngày hiệu lực và phạm vi áp dụng.

Ví dụ, một học phần ngoài cơ sở có 4 tín chỉ được công nhận thay I5 của chương trình đích với 3 tín chỉ. Phép xét dùng **3 tín chỉ được duyệt**, không dùng 4 tín chỉ nguồn và cũng không cộng cả nguồn lẫn đích.

Các tình huống cần phân biệt:

| Tình huống | Cách xử lý nghiệp vụ |
|---|---|
| Hồ sơ xin công nhận đang nộp | Chưa tính tín chỉ được công nhận |
| Đã được miễn tham gia học nhưng quyết định không cấp tín chỉ | Không tự cộng tín chỉ; kiểm tra cách đáp ứng yêu cầu theo quyết định |
| Đã có quyết định công nhận tín chỉ đích | Dùng đúng khối lượng và phạm vi đã duyệt |
| Một học phần nguồn được đề nghị thay nhiều yêu cầu | Chỉ thực hiện theo phương án được duyệt và giới hạn phân bổ nguồn |
| Đã học cả học phần gốc và học phần thay thế | Áp dụng quy tắc trùng nội dung/tương đương, không mặc định cộng cả hai |
| Quyết định bị thu hồi | Loại hoặc điều chỉnh bằng chứng theo thời điểm hiệu lực và xét lại |

Không nên đặt quy tắc cứng rằng mọi công nhận đều là một nguồn đổi một đích. Một quyết định có thể cho phép tổ hợp nhiều học phần nguồn thay một yêu cầu đích hoặc ngược lại. Điều quan trọng là không sử dụng vượt phạm vi được phê duyệt và không tạo tín chỉ từ việc ánh xạ lặp.

## 6. Phân bổ tín chỉ tự chọn không đếm trùng

### 6.1. Vì sao cộng theo nhãn sẽ sai?

Giả sử học phần X có 3 tín chỉ và được phép thuộc CN hoặc LN. Nếu báo cáo cộng X vào cả hai nhóm, tổng cộng nhóm sẽ cao hơn khối lượng tích lũy thực.

Đối với ba nhóm loại trừ trong ví dụ:

> Mỗi tín chỉ của một học phần chỉ được đóng góp vào một nhóm trong cùng một phương án xét.

Mặc định của ví dụ là phân bổ cả học phần vào một nhóm, không tự tách học phần 3 tín chỉ thành 1 tín chỉ CN và 2 tín chỉ LN. Nếu trường có cơ chế chia phần được phê duyệt, phải biểu diễn rõ đơn vị phân bổ và căn cứ thay vì ngầm cho phép mọi phép chia.

Một học phần có thể đồng thời thỏa một thuộc tính như “học bằng ngoại ngữ” và một nhóm chuyên môn nếu chính sách cho phép. Đây là đáp ứng hai loại tiêu chí, không phải nhân đôi số tín chỉ trong tổng chương trình.

### 6.2. Phải tìm phương án đáp ứng toàn bộ cấu trúc

Phân bổ lần lượt theo thứ tự học phần có thể cho kết quả sai. Nếu gặp X trước rồi đưa vào CN, LN có thể bị báo thiếu dù tồn tại phương án hợp lệ.

Về nghiệp vụ, cần tìm một phương án thỏa đồng thời:

- Mọi yêu cầu bắt buộc được đáp ứng bằng bằng chứng được phép.
- Từng nhóm tự chọn đạt ngưỡng và điều kiện riêng.
- Mỗi bằng chứng không bị sử dụng quá quyền được phép.
- Các điều kiện loại trừ hoặc giới hạn khối lượng được tôn trọng.
- Tổng khối lượng yêu cầu được đáp ứng.

Với ít học phần có thể kiểm tra các phương án thủ công. Với nhiều nhóm giao nhau, công cụ kiểm tra phải hỗ trợ tìm phương án phân bổ thay vì chỉ cộng nhóm một lượt. Bài toán là tìm một phương án hợp lệ; không được kết luận “không đạt” chỉ vì một lựa chọn phân bổ ban đầu thất bại.

Nếu có nhiều phương án hợp lệ, cơ sở cần quy tắc chọn ổn định, ví dụ ưu tiên yêu cầu ít lựa chọn hơn rồi mới phân bổ phần linh hoạt. Quy tắc ưu tiên hỗ trợ chọn phương án, nhưng không thay cho việc kiểm tra tính khả thi của toàn bộ cấu trúc.

## 7. Quy trình đối soát cho một hồ sơ xét

| Bước | Việc cần thực hiện | Đầu ra phải giải thích được |
|---|---|---|
| 1 | Xác định chương trình và chính sách áp dụng | Phiên bản, khóa, quyết định áp dụng cá nhân |
| 2 | Chốt tập dữ liệu tại D0 | Kết quả và quyết định có hiệu lực trong bản xét |
| 3 | Chuẩn hóa học phần, mã tương đương và học phần thay thế | Đơn vị tích lũy không bị nhân đôi |
| 4 | Chọn kết quả được phép từ các lần đăng ký, lần thi | Bằng chứng dùng và bằng chứng bị loại |
| 5 | Áp dụng quyết định công nhận | Yêu cầu đích và tín chỉ đích |
| 6 | Đối chiếu từng yêu cầu bắt buộc | Yêu cầu đã đạt và còn thiếu |
| 7 | Tìm phân bổ các nhóm tự chọn | Học phần nào đóng góp cho nhóm nào |
| 8 | Kiểm tra tổng và ràng buộc bổ sung | Tổng hợp lệ, tổng phân bổ, khối lượng thừa |
| 9 | Kết luận và lưu vết | Trạng thái, lý do, căn cứ, thời điểm xét |

Sơ đồ sau thể hiện cả đường xét thông thường lẫn nhánh không đủ căn cứ. Cổng kiểm tra dữ liệu đứng trước phép phân bổ để tránh biến mâu thuẫn thành một kết luận thiếu tín chỉ giả:

```mermaid
flowchart TD
    A["Chốt chương trình, chính sách và D0"] --> B{"Đủ căn cứ và dữ liệu nhất quán?"}
    B -->|Không| C["Không đủ dữ liệu: yêu cầu đối soát"]
    B -->|Có| D["Chọn kết quả chính thức còn hiệu lực"]
    D --> E["Hợp nhất lần học, lần thi và mã tương đương"]
    E --> F["Áp dụng công nhận, thay thế và loại trừ"]
    F --> G["Đối chiếu từng yêu cầu bắt buộc"]
    G --> H["Tìm phương án phân bổ tự chọn không trùng"]
    H --> I{"Đủ bắt buộc, nhóm và tổng?"}
    I -->|Không| J["Chưa đạt: ghi rõ yêu cầu còn thiếu"]
    I -->|Có| K["Đạt cấu trúc tín chỉ; chưa quyết định tốt nghiệp"]
    C --> L["Lưu phiên bản, bằng chứng và lý do"]
    J --> L
    K --> L
```

Đây không phải trình tự cho phép bỏ qua lỗi dữ liệu. Ví dụ, nếu hai quyết định công nhận mâu thuẫn mà chưa biết quyết định nào có hiệu lực, phải đưa ra yêu cầu đối soát thay vì chọn phương án có lợi nhất cho sinh viên.

## 8. Sản phẩm mẫu: phiếu đối soát tín chỉ từ đầu vào đến kết luận

### 8.1. Dữ kiện tại D0

Sinh viên An thuộc HD-CNTT-K25-v1, áp dụng HD-TC-2025.2. Dữ liệu dưới đây là các khối độc lập, trừ dòng ghi rõ là bản ghi lặp.

| Khối bằng chứng | Tín chỉ | Tình trạng tại D0 |
|---|---:|---|
| Các học phần bắt buộc đã hoàn thành | 66 | Chính thức, đã loại trùng; gồm M12 một lần |
| Khóa luận bắt buộc KLTN | 6 | Đã đăng ký nhưng chưa có kết quả chính thức |
| CN1 đến CN8 | 24 | Tám học phần, mỗi học phần 3 tín chỉ, chỉ thuộc CN |
| X | 3 | Đạt chính thức, được chọn CN hoặc LN |
| I1 đến I5 | 15 | Năm học phần, mỗi học phần 3 tín chỉ, chỉ thuộc LN |
| F1 và F2 | 6 | Hai học phần, mỗi học phần 3 tín chỉ, thuộc TD |
| Bản ghi đạt thứ hai của M12 | 3 | Do học cải thiện; không phải tín chỉ mới |
| O1 | 3 | Đạt chính thức nhưng ngoài danh mục và chưa được duyệt bổ sung |
| Thể chất | 3 | Đã hoàn thành, theo dõi ngoài tổng 120 |

Trong khối LN, I5 được công nhận từ một học phần nguồn 4 tín chỉ. Quyết định đã có hiệu lực trước D0 và chỉ công nhận 3 tín chỉ đích. Con số 15 trong bảng đã dùng 3 tín chỉ đích này, không cộng thêm 4 tín chỉ nguồn.

Không đưa KLTN vào tín chỉ tích lũy chỉ vì sinh viên đã đăng ký, đang làm hoặc đã nộp bản thảo.

### 8.2. Phát hiện ba loại cộng sai

Một báo cáo cộng mọi bản ghi đạt có thể đưa ra:

```text
66 + 24 + 3 + 15 + 6 + 3 + 3 + 3 = 123 tín chỉ
```

Ba số 3 cuối lần lượt là M12 lặp, O1 ngoài danh mục và Thể chất. Chúng không được cộng vào tổng chương trình của ví dụ.

Khối lượng hợp lệ sau đối soát là:

```text
Bắt buộc đã đạt:   66
Tự chọn hợp lệ:    24 + 3 + 15 + 6 = 48
Tổng hợp lệ:       114
```

Kết luận không phải “đã đủ vì 123 lớn hơn 120”. An còn thiếu KLTN bắt buộc 6 tín chỉ.

### 8.3. Phân bổ X quyết định nhóm LN có đạt hay không

| Phương án | CN | LN | TD | Kết quả nhóm |
|---|---:|---:|---:|---|
| Đưa X vào CN | 27 | 15 | 6 | LN thiếu 3 tín chỉ |
| Đưa X vào LN | 24 | 18 | 6 | Tất cả nhóm tự chọn đạt |

Phương án thứ hai hợp lệ. Nếu báo cáo ghi CN 27 và LN 18 cùng lúc thì X đã bị cộng hai lần, tạo tổng tự chọn giả là 51 thay vì 48.

Phép xét tại D0 phải lưu được phương án CN1–CN8 vào CN, I1–I5 và X vào LN, F1–F2 vào TD.

### 8.4. Kết luận tại D0 và khi có thay đổi

Tại D0:

- Bắt buộc: 66/72, thiếu KLTN 6 tín chỉ.
- CN: 24/24; LN: 18/18; TD: 6/6.
- Tổng hợp lệ: 114/120.
- Kết luận cấu trúc tín chỉ: **CHƯA ĐẠT**.
- Lý do: KLTN chưa có kết quả chính thức, chưa được ghi nhận 6 tín chỉ.

Nếu kết quả KLTN đạt được xác nhận ở mốc D1 sau D0, bản xét mới tại D1 có bắt buộc 72 và tổng 120, các nhóm tự chọn không đổi. Kết luận cấu trúc tín chỉ chuyển sang ĐẠT, nhưng không tự động phát hành quyết định tốt nghiệp.

Nếu sau đó quyết định công nhận I5 bị thu hồi trước một lần xét mới, LN chỉ còn I1–I4 là 12 tín chỉ cộng X là 3, tổng LN 15/18. Sau khi đã tính KLTN, tổng hợp lệ còn 117. Hồ sơ lại chưa đạt và phải chỉ ra thiếu LN 3 tín chỉ. Bản xét cũ vẫn cần được lưu để giải thích nó đã dùng quyết định nào tại thời điểm nào.

Các mốc thay đổi trên là các trạng thái kế tiếp của cùng hồ sơ, không phải những khối tín chỉ được cộng thêm vào nhau.

### 8.5. Phiếu kết quả và điều kiện nghiệm thu

Sản phẩm bàn giao của người phân tích là phiếu **HD-XET-AN-D0**, dùng được để đối soát và giải thích cho sinh viên. Phiếu gắn với Học viện Hướng Dương, khóa K25, chương trình HD-CNTT-K25-v1, chính sách HD-TC-2025.2 và bản chốt D0; đây vẫn là dữ liệu giả định.

| Yêu cầu hoặc nhóm bằng chứng | Cách ghi trong phiếu HD-XET-AN-D0 | Kết quả |
|---|---|---|
| Danh mục bắt buộc 72 | Các yêu cầu khác đã đạt 66; KLTN chưa có kết quả chính thức | Thiếu đúng KLTN 6, không thay bằng tự chọn |
| CN tối thiểu 24 | CN1–CN8, mỗi học phần 3 tín chỉ | Đạt 24/24 |
| LN tối thiểu 18 | I1–I5 và X, mỗi học phần đích 3 tín chỉ; I5 dẫn quyết định công nhận đã có hiệu lực | Đạt 18/18 |
| TD tối thiểu 6 | F1–F2, mỗi học phần 3 tín chỉ | Đạt 6/6 |
| Tổng sau loại trùng | 66 + 24 + 18 + 6 | 114/120, thiếu 6 |
| Bằng chứng bị loại khỏi tổng | M12 lần đạt thứ hai: trùng; O1: ngoài danh mục; Thể chất: theo dõi riêng | Loại 9 tín chỉ đã bị cộng sai trên báo cáo thô |
| Quyết định xét trong phạm vi bài | CHƯA ĐẠT cấu trúc tín chỉ tại D0 | Không phát hành kết luận tốt nghiệp chung |
| Thay đổi cần xử lý | KLTN được công bố đạt hoặc I5 bị thu hồi công nhận | Tạo bản xét mới, giữ phiếu D0 và căn cứ cũ |

Ở dữ liệu vận hành, mỗi dòng cần dẫn tới mã kết quả, mã lần đăng ký hoặc mã quyết định thật trong hồ sơ; không chỉ lưu các số tổng trong bảng. Bảng minh họa đã gom 66 tín chỉ bắt buộc để dễ đọc, không có nghĩa được bỏ kiểm tra từng yêu cầu thuộc khối đó.

**Ba lý do thiết kế:**

1. **Tách yêu cầu khỏi tổng:** Dòng KLTN ngăn việc dùng 6 tín chỉ CN thừa để tuyên bố hoàn thành một học phần bắt buộc khác bản chất.
2. **Lưu phương án phân bổ thực tế:** Ghi X vào LN giúp người rà soát tái hiện kết quả và phát hiện nếu một báo cáo khác vô tình cộng X vào CN lần nữa.
3. **Khóa thời điểm và căn cứ:** D0 cùng quyết định công nhận I5 cho phép giải thích vì sao hồ sơ đạt nhóm LN ở bản cũ nhưng thiếu ở bản xét sau khi thu hồi; không sửa đè lịch sử.

**Tiêu chí nghiệm thu đầu-cuối:**

| Given — dữ kiện | When — thao tác | Then — kết quả phải quan sát được |
|---|---|---|
| Đúng toàn bộ dữ kiện An tại D0 ở mục 8.1 | Lọc bằng chứng, kiểm tra bắt buộc và tìm phương án phân bổ | Trả phiếu trên: 114/120, thiếu KLTN, CN 24, LN 18, TD 6, X chỉ xuất hiện một nhóm |
| Cùng hồ sơ, kết quả KLTN đạt chính thức có hiệu lực tại D1 | Tạo bản xét D1 | Bắt buộc 72, tổng 120, đạt cấu trúc; D0 không bị sửa thành đạt |
| Sau D1, quyết định công nhận I5 bị thu hồi có hiệu lực | Xét lại trên bản dữ liệu mới | Tổng 117, LN 15/18, thiếu LN 3; không giữ cờ đạt từ D1 |
| Không xác minh được chương trình áp dụng hoặc hai quyết định công nhận mâu thuẫn | Kiểm tra cổng dữ liệu trước khi tính | Trả KHÔNG ĐỦ DỮ LIỆU và lý do cụ thể; không tự chọn quyết định có lợi để tạo kết quả đạt |

## 9. Liên hệ với đăng ký học và điều kiện tiên quyết

Danh sách thiếu có ích cho lập kế hoạch học, nhưng không đồng nghĩa sinh viên chắc chắn sẽ bù được phần thiếu trong kỳ tiếp theo.

Ví dụ, để bù LN 3 tín chỉ, An có thể cần một học phần nằm trong đúng danh mục HD-CNTT-K25-v1. Trước khi đề xuất lịch học, cần kiểm chứng:

- Đã đạt điều kiện tiên quyết theo chương trình áp dụng hay chưa.
- Lớp học phần có được mở đúng kỳ và đúng cơ sở không.
- Lịch học, lịch thi có trùng với các lần đăng ký khác không.
- Còn suất đăng ký hay sinh viên chỉ đang trong danh sách chờ.
- Trường hợp học lại có được đăng ký ở lớp đang mở không.
- Có phương án công nhận hoặc thay thế đã được phê duyệt không.

Một người đứng đầu danh sách chờ không có tín chỉ chỉ vì có khả năng được gọi vào lớp. Hai sinh viên tranh suất cuối cần được xử lý ở nghiệp vụ đăng ký; kết quả tranh suất chỉ quyết định lần đăng ký có thành công hay không. Tín chỉ chỉ được cập nhật sau khi có bằng chứng hoàn thành được phép.

Tương tự, việc một học phần là điều kiện tiên quyết của KLTN không làm học phần đó tự động thay thế cho tín chỉ KLTN. Hai quan hệ “được phép học tiếp” và “đáp ứng yêu cầu tốt nghiệp” phải được lưu và giải thích riêng.

## 10. Thiết kế kết quả xét có thể giải trình

### 10.1. Ba trạng thái nên phân biệt

| Trạng thái | Ý nghĩa |
|---|---|
| ĐẠT | Có đủ bằng chứng và tồn tại phương án đáp ứng toàn bộ cấu trúc tín chỉ |
| CHƯA ĐẠT | Đã xác định được yêu cầu, bằng chứng hiện có chưa đáp ứng; chỉ ra thiếu gì |
| KHÔNG ĐỦ DỮ LIỆU ĐỂ KẾT LUẬN | Không xác định được chương trình, căn cứ hoặc dữ liệu bắt buộc có mâu thuẫn |

Kết quả đang chờ công bố không nhất thiết là lỗi dữ liệu. Nếu biết rõ học phần chưa có kết quả chính thức thì phép xét tại D0 xác định được rằng tín chỉ đó chưa tích lũy. Có thể trả CHƯA ĐẠT kèm lý do chờ kết quả.

Ngược lại, nếu không biết sinh viên phải theo chương trình nào, không nên báo thiếu một danh mục được chọn tùy ý. Khi đó cần trạng thái không đủ dữ liệu.

Trạng thái xét hồ sơ hành chính như “đang rà soát” cũng cần tách khỏi kết luận cấu trúc tín chỉ. Không dùng một nhãn duy nhất cho cả tiến độ xử lý lẫn kết quả học vụ.

### 10.2. Thông tin tối thiểu trong một bản xét

- Mã hồ sơ xét, sinh viên, cơ sở, khóa và chương trình áp dụng.
- Phiên bản chính sách, mốc chốt, phiên bản dữ liệu bằng chứng.
- Tổng tín chỉ hợp lệ, tổng được phân bổ và phần dư chưa cần dùng.
- Từng yêu cầu bắt buộc và bằng chứng đáp ứng.
- Từng nhóm tự chọn: ngưỡng, khối lượng đã phân bổ, phần thiếu.
- Danh sách học phần bị loại, từng lý do và căn cứ.
- Quyết định công nhận/thay thế được sử dụng.
- Học phần linh hoạt được phân bổ vào đâu.
- Kết luận trong phạm vi tín chỉ và điều kiện cần kiểm tra ở luồng xét khác.

Một thông báo hữu ích là:

> Chưa đạt cấu trúc tín chỉ theo HD-CNTT-K25-v1 tại D0. Đã ghi nhận 114/120 tín chỉ. Thiếu KLTN bắt buộc 6 tín chỉ do chưa có kết quả chính thức. Các nhóm tự chọn đã đạt khi phân bổ X vào LN.

Thông báo “thiếu 6 tín chỉ, vui lòng học thêm” là không đủ chính xác: học thêm một học phần tự chọn 6 tín chỉ bất kỳ không giải quyết được nghĩa vụ KLTN.

### 10.3. Thay đổi dữ liệu phải làm kết quả cũ trở nên nhận biết được

Cần xác định những sự kiện buộc xét lại, chẳng hạn:

- Công bố hoặc điều chỉnh kết quả chính thức.
- Phê duyệt phúc khảo, hủy kết quả.
- Công nhận, sửa hoặc thu hồi tín chỉ chuyển đổi.
- Thay đổi chương trình áp dụng bằng quyết định có hiệu lực.
- Sửa quan hệ tương đương hoặc danh mục được chấp nhận.

Khi một bản xét đang chờ duyệt gặp thay đổi liên quan, cần đánh dấu phải tính lại hoặc đối soát theo quy trình. Không tiếp tục dùng một dấu “đã đạt” không còn gắn với phiên bản dữ liệu hiện hành.

Người rà soát có thể đề xuất hiệu chỉnh, nhưng không được tự sửa tổng tín chỉ để cho đạt. Mọi ngoại lệ phải là một quyết định có thẩm quyền, có phạm vi, hiệu lực và bằng chứng, rồi mới được đưa vào phép xét.

## 11. Những tình huống kiểm chứng quan trọng

| Tình huống | Kết quả cần kiểm chứng |
|---|---|
| Đủ tổng nhưng thiếu một học phần bắt buộc | Chưa đạt, nêu đúng học phần, không chỉ nêu tổng |
| CN thừa 6 nhưng LN thiếu 3 | Không tự bù chéo nếu không có quyền phân bổ |
| X thuộc CN hoặc LN | Tìm được phương án hợp lệ và không tính X hai lần |
| Hai mã học phần được công nhận tương đương | Không làm tăng tín chỉ khi hoàn thành cả hai |
| Học lại cùng học phần, hai lần đều đạt | Chọn bằng chứng theo chính sách, tích lũy một lần |
| Thi lại thành công | Cập nhật kết quả học phần, không thêm tín chỉ cho “lần thi” |
| Điểm không đạt đang phúc khảo | Chưa có tín chỉ nếu chưa có quyết định đổi kết quả |
| Nguồn chuyển đổi 4 tín chỉ, đích được công nhận 3 | Chỉ ghi nhận 3 tín chỉ đích |
| Được miễn học nhưng chưa rõ có cấp tín chỉ | Yêu cầu làm rõ quyết định, không tự suy diễn |
| Đạt học phần ngoài danh mục | Không tự động được dùng làm tự chọn tự do |
| Đủ yêu cầu nhóm nhưng tổng chưa đủ | Chưa đạt tổng nếu chương trình có ngưỡng độc lập cao hơn |
| Cùng sinh viên, đổi thứ tự danh sách học phần | Kết luận khả thi không đổi vì thứ tự nhập |
| Kết quả thay đổi sau mốc chốt | Tạo bản xét mới, giữ căn cứ của bản chốt cũ |
| Không xác định phiên bản chương trình | Không đủ dữ liệu để kết luận, không dùng bản mới nhất theo mặc định |

Một phép kiểm tra có khả năng giải trình phải chỉ ra được bằng chứng nào khiến từng điều kiện đạt hoặc chưa đạt. Chỉ kiểm thử tổng cuối cùng sẽ bỏ sót phần lớn lỗi phân bổ.

## 12. Hồ sơ đối chiếu bổ sung: tổng đủ nhưng hai yêu cầu còn thiếu

### 12.1. Đề bài

Đây là hồ sơ độc lập của sinh viên Bình, không cộng với hồ sơ An. Bình cũng theo HD-CNTT-K25-v1 và HD-TC-2025.2.

Tại mốc B0:

- Bắt buộc đã được ghi nhận: 69/72 tín chỉ.
- Học phần bắt buộc M9, 3 tín chỉ, hiện không đạt; đang phúc khảo.
- CN: 30 tín chỉ đã đạt, tất cả chỉ được dùng cho CN.
- LN: 15 tín chỉ đã đạt, tất cả chỉ được dùng cho LN.
- TD: 6 tín chỉ đã đạt.
- Không có học phần linh hoạt giữa các nhóm, không có dữ liệu lặp.
- Bình nộp hồ sơ công nhận một học phần ngoài cơ sở 4 tín chỉ để thay I6 thuộc LN, 3 tín chỉ. Hồ sơ chưa được phê duyệt.
- Bình còn một lần đăng ký học phần LN 3 tín chỉ ở kỳ tiếp theo, đang trong danh sách chờ.

Yêu cầu:

1. Tính tổng tín chỉ hợp lệ tại B0 và chỉ ra mọi phần còn thiếu.
2. Có được chuyển 3 trong 6 tín chỉ CN thừa sang LN không?
3. Nếu phúc khảo M9 được duyệt thành đạt tại B1, cấu trúc tín chỉ đã đạt chưa?
4. Nếu sau B1 hồ sơ công nhận được duyệt tại B2 với đúng 3 tín chỉ đích và có hiệu lực, kết luận thay đổi thế nào?
5. Lần đăng ký đang chờ có đóng góp vào bất kỳ tổng tích lũy nào ở B0 không?

### 12.2. Tự đối chiếu

<details>
<summary>Đáp án cho năm yêu cầu của hồ sơ Bình</summary>

**Câu 1.** Tổng hợp lệ tại B0 là 69 + 30 + 15 + 6 = **120 tín chỉ**. Tuy nhiên, Bình thiếu M9 bắt buộc 3 tín chỉ và LN 3 tín chỉ. Kết luận cấu trúc tín chỉ là CHƯA ĐẠT dù tổng đã bằng 120. Nếu chỉ chọn phần phục vụ các ngưỡng yêu cầu, khối lượng phân bổ là 69 + 24 + 15 + 6 = 114; còn 6 tín chỉ CN là phần hợp lệ vượt mức tối thiểu, không lấp được hai thiếu hụt.

**Câu 2.** Không. Dữ kiện xác định các học phần CN chỉ được dùng cho CN. Chuyển chéo đòi hỏi một căn cứ được phép chứ không phải thao tác thay nhãn trong báo cáo.

**Câu 3.** Chưa đạt. Khi quyết định phúc khảo tại B1 có hiệu lực, bắt buộc tăng lên 72, tổng hợp lệ là 123. LN vẫn chỉ có 15/18. Phương án phân bổ phục vụ ngưỡng hiện có là 72 + 24 + 15 + 6 = 117 tín chỉ.

**Câu 4.** Tại B2, LN tăng thêm 3 thành 18, không tăng thêm 4 tín chỉ nguồn. Tổng hợp lệ là 126. Có thể chọn 72 bắt buộc, 24 CN, 18 LN và 6 TD để đáp ứng đúng 120 tín chỉ yêu cầu; 6 CN còn lại là phần vượt tối thiểu. Cấu trúc tín chỉ ĐẠT, còn kết luận tốt nghiệp chung phải chờ các điều kiện khác.

**Câu 5.** Không. Danh sách chờ chưa phải lần đăng ký học thành công và càng chưa phải kết quả hoàn thành. Ngay cả khi đăng ký thành công sau này, tín chỉ vẫn chưa tích lũy cho đến khi có bằng chứng đạt được phép.

</details>

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ xét tổng 120 là đạt | Bỏ mất ràng buộc danh mục; Bình có tổng 120 nhưng thiếu M9 và LN | Tạo kết quả cho từng yêu cầu bắt buộc, từng nhóm và tổng; tổng đạt chỉ là một điều kiện |
| Cộng X vào CN và LN cùng lúc | Nhầm được chọn nhiều nhóm với được đóng góp nhiều lần; tổng nhóm lớn hơn tín chỉ thật | Lưu một nhóm phân bổ cho từng học phần theo HD-TC-2025.2; đối chiếu danh sách bằng chứng đã sử dụng |
| Cộng hai lần đạt của M12 hoặc cộng lần thi lại | Đếm sự kiện thay vì đơn vị tích lũy; sinh thêm tín chỉ không có trong chương trình | Hợp nhất về học phần/tương đương, chọn kết quả còn hiệu lực rồi tính một lần |
| Dùng 4 tín chỉ nguồn khi chỉ công nhận 3 tín chỉ đích | Bỏ qua quyết định công nhận; kết quả đích bị thổi phồng | Dẫn quyết định hiệu lực, ghi yêu cầu đích và 3 tín chỉ được duyệt; không cộng thêm nguồn |
| Chốt không đạt ngay khi cách phân bổ đầu tiên thất bại | Dùng thứ tự nhập thay cho kiểm tra tính khả thi; X bị đưa sai nhóm | Thử phương án hợp lệ khác hoặc công cụ tìm phân bổ; nếu không tìm được phải xác minh lý do, không quy lỗi cho sinh viên chỉ vì chiến lược tham lam thất bại |
| Dùng chương trình mới nhất và sửa đè bản xét cũ | Mất phạm vi khóa và thời điểm áp dụng; người rà soát không giải thích được thay đổi | Khóa chương trình áp dụng cùng chính sách trong từng bản xét; thay đổi có hiệu lực tạo bản mới và liên kết bản trước |
| Cho rằng có tên trong danh sách chờ là sẽ đủ tín chỉ | Lẫn dự kiến đăng ký với kết quả học tập; tư vấn tốt nghiệp dựa trên bằng chứng chưa tồn tại | Theo dõi kế hoạch bù thiếu riêng; chỉ tính khi có kết quả hoặc quyết định công nhận được phép |

## Bài thực hành

Bốn hồ sơ sau độc lập với nhau và với An/Bình; không cộng dữ kiện giữa các bài. Mỗi hồ sơ đều dùng chương trình giả định HD-CNTT-K25-v1 và HD-TC-2025.2: bắt buộc 72, CN 24, LN 18, TD 6, tổng tối thiểu 120. Trừ chỗ nêu khác, kết quả đã chính thức, không có trùng mã hoặc quyết định đang chờ; tín chỉ chỉ đóng góp cho nhóm đã nêu.

### Bài 1. Tách tổng và yêu cầu bắt buộc

Dũng có bắt buộc 69/72, thiếu duy nhất học phần Q3 bắt buộc 3 tín chỉ; CN 27, LN 18, TD 6. Q3 chưa có kết quả đạt; không có học phần được phép thay thế. **Đầu ra:** Tính tổng hợp lệ, lập bốn dòng kết quả yêu cầu và viết kết luận phạm vi tín chỉ kèm lý do. Nêu học thêm CN 3 tín chỉ có giải quyết phần thiếu không.

### Bài 2. Tìm phương án không phụ thuộc thứ tự nhập

Hà đã đủ toàn bộ bắt buộc 72 và TD 6; có CN cố định 21, LN cố định 15. Học phần Y và Z mỗi học phần 3 tín chỉ đều được chọn CN hoặc LN nhưng mỗi học phần chỉ được dùng cho một nhóm. **Đầu ra:** Lập một phương án phân bổ đạt, một phương án sai gây thiếu nhóm; tính tổng tín chỉ thật và đề xuất kiểm chứng khi đảo thứ tự Y/Z. Không được chia nhỏ một học phần thành nhiều nhóm.

### Bài 3. Công nhận và thu hồi theo thời điểm

Lan có bắt buộc 72, CN 24, LN nội bộ 15, TD 6. Tại L0, quyết định R cấp 3 tín chỉ đích LN cho một học phần nguồn 4 tín chỉ, đang có hiệu lực; nguồn chưa xuất hiện trong bất kỳ khối nội bộ nào. Tại L1, R bị thu hồi có hiệu lực, không còn quyết định khác. **Đầu ra:** Lập hai phiếu tóm tắt L0/L1 có tổng, nhóm thiếu, kết luận; nêu xử lý lịch sử L0 và lý do không cộng 4 tín chỉ nguồn.

### Bài 4. Thiết kế cổng dữ liệu và xét lại

Minh có bảng kết quả ghi 123 tín chỉ đã đạt, nhưng chưa xác minh được Minh thuộc HD-CNTT-K25-v1 hay bản chuyển chương trình HD-CNTT-K25-v2. Bản v2 có một học phần bắt buộc khác bản v1; bộ phận xử lý chưa nhận được quyết định chuyển. Sau đó quyết định hợp lệ xác nhận Minh theo v1 tại M0; đối soát v1 cho ra bắt buộc 72, CN 27, LN 18, TD 6, tất cả bằng chứng không trùng và đúng danh mục. Tại M1, một kết quả LN 3 tín chỉ bị hủy có hiệu lực. **Đầu ra:** Viết ba tiêu chí Given–When–Then cho lúc chưa rõ chương trình, M0 và M1; mỗi tiêu chí phải nêu trạng thái, lý do/bằng chứng và cách giữ lịch sử. Giải thích vì sao tổng ở M1 không đủ để kết luận đạt.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1:** Tổng hợp lệ 69 + 27 + 18 + 6 = 120. Bắt buộc thiếu Q3 3; CN đạt 27/24, LN đạt 18/18, TD đạt 6/6. Kết luận CHƯA ĐẠT cấu trúc vì thiếu một nghĩa vụ bắt buộc dù tổng đủ; học thêm CN không thay được Q3 do không có quyết định thay thế. Nếu chọn phần tối thiểu cho nhóm, phương án hiện có chỉ 69 + 24 + 18 + 6 = 117.
2. **Bài 2:** Phân Y vào CN, Z vào LN cho CN 24, LN 18; bắt buộc 72 và TD 6 đã đủ, tổng thật 72 + 21 + 15 + 6 + 3 + 3 = 120. Đưa cả Y/Z vào CN cho CN 27 nhưng LN 15, nên phương án đó không đạt; không có nghĩa hồ sơ không có phương án đạt. Đảo Y/Z phải vẫn tìm được một phương án đạt, mỗi mã chỉ dùng một nhóm; không cần ép mọi thuật toán chọn cùng một mã nếu chính sách chưa quy định cách ưu tiên.
3. **Bài 3:** L0: LN 18, tổng 120, đạt cấu trúc. L1: LN 15, tổng 117, thiếu LN 3 nên chưa đạt. Lưu phiếu L0 cùng R và dữ liệu lúc xét; đánh dấu kết luận cũ không dùng cho lần xét mới, tạo phiếu L1 dẫn thu hồi. Số 4 của nguồn không thay được 3 của đích vì quyết định chỉ cho phép 3, cũng không được cộng cả nguồn lẫn đích.
4. **Bài 4:** Given chưa xác minh được quyết định chuyển, When kiểm tra cổng dữ liệu, Then KHÔNG ĐỦ DỮ LIỆU, nêu thiếu căn cứ chương trình và chưa phát hành kết luận tín chỉ. Given quyết định xác nhận v1 cùng dữ kiện tại M0, When đối soát v1, Then đạt cấu trúc với tổng 123, CN dư 3 nhưng các yêu cầu đều đạt; lưu v1 và mã quyết định. Given kết quả LN bị hủy ở M1, When tạo bản xét mới, Then LN 15/18, tổng 120 nhưng CHƯA ĐẠT; dẫn sự kiện hủy, giữ bản M0 như lịch sử và không dùng nó cho hồ sơ hiện tại. Tổng 120 ở M1 che mất nhóm LN thiếu 3, còn CN dư không được bù chéo.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao danh mục bắt buộc và ngưỡng tín chỉ bắt buộc cần được kiểm tra cùng nhau?
2. “Đã tích lũy hợp lệ” khác “được dùng trong phương án đáp ứng” ở điểm nào?
3. Khi học phần có hai lần đăng ký và ba lần thi, đơn vị nào quyết định tín chỉ được tính?
4. Tại sao ưu tiên nhóm ít lựa chọn trước chưa đủ để chứng minh một hồ sơ không có phương án đạt?
5. Khi nào nên trả KHÔNG ĐỦ DỮ LIỆU thay vì CHƯA ĐẠT?
6. Đạt cấu trúc tín chỉ cho phép tự động kết luận tốt nghiệp hay không, và vì sao?

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Danh mục xác định từng nghĩa vụ, ngưỡng chỉ đo khối lượng. Đủ số tín chỉ từ học phần khác không chứng minh một nghĩa vụ bắt buộc đã hoàn thành hay đã có thay thế được phép.
2. Tích lũy hợp lệ là toàn bộ tín chỉ được chương trình chấp nhận sau xử lý bằng chứng. Phân bổ là phần được chọn để đáp ứng từng yêu cầu; phần CN dư vẫn có thể hợp lệ mà không được dùng bù LN.
3. Quy về học phần hoặc đơn vị tương đương, chọn bằng chứng chính thức còn hiệu lực theo chính sách. Lần đăng ký/lần thi là sự kiện tạo bằng chứng chứ không tự sinh tín chỉ mới.
4. Đó là chiến lược chọn phương án, không phải chứng minh vô nghiệm. Nếu lựa chọn ban đầu thất bại có thể cần quay lại phân bổ học phần đa nhóm; kết luận không được phụ thuộc thứ tự nhập.
5. Khi thiếu căn cứ chương trình hoặc dữ liệu quyết định mâu thuẫn khiến không biết phải xét theo quy tắc nào. Nếu quy tắc rõ và biết kết quả chưa đạt hoặc chưa công bố thì có thể kết luận CHƯA ĐẠT với lý do phù hợp.
6. Không. Phép kiểm tra này chỉ xác nhận cấu trúc tín chỉ; chuẩn đầu ra, điểm trung bình và các điều kiện khác cùng quyết định công nhận tốt nghiệp vẫn phải xử lý trong phạm vi quy định áp dụng.

</details>

## Checklist nghiệm thu

- [ ] Xác minh chương trình áp dụng cho sinh viên, khóa và mọi quyết định chuyển có liên quan.
- [ ] Gắn phiên bản chính sách, thời điểm chốt và bản dữ liệu bằng chứng vào phiếu xét.
- [ ] Đối chiếu từng học phần bắt buộc, kể cả khi tổng tín chỉ đã vượt ngưỡng.
- [ ] Kiểm tra từng nhóm tự chọn với danh mục và giới hạn riêng, không chỉ tổng tự chọn.
- [ ] Hợp nhất các lần đăng ký, lần thi và mã tương đương trước khi cộng tín chỉ.
- [ ] Chỉ dùng khối lượng đích và phạm vi của quyết định công nhận còn hiệu lực.
- [ ] Lưu được phương án phân bổ học phần đa nhóm, không đếm trùng hoặc tự chia nhỏ trái chính sách.
- [ ] Thử đảo thứ tự bằng chứng và phương án biên trước khi kết luận không tồn tại cách phân bổ đạt.
- [ ] Loại kế hoạch học, danh sách chờ và kết quả chưa chính thức khỏi bằng chứng tích lũy.
- [ ] Ghi rõ từng thiếu hụt, lý do loại và phần hợp lệ dư chưa dùng.
- [ ] Tạo bản xét lại khi công bố, hủy điểm hoặc thu hồi công nhận; không sửa đè căn cứ lịch sử.
- [ ] Tách kết luận tín chỉ khỏi tiến độ hồ sơ hành chính và quyết định tốt nghiệp chung.

## 13. Điểm cần nhớ

- Xét đúng chương trình của khóa và đúng phiên bản chính sách trước khi tính.
- Kiểm tra danh mục bắt buộc, các nhóm tự chọn và tổng khối lượng đồng thời.
- Quy kết quả về học phần; không cộng theo số lớp, lần đăng ký hoặc lần thi.
- Công nhận tín chỉ dùng quyết định và khối lượng đích, không dùng con số nguồn tùy ý.
- Học phần đa nhóm cần một phương án phân bổ khả thi, có dấu vết và không đếm trùng.
- Khối lượng thừa, điểm đang phúc khảo và lớp đang chờ không tự lấp được nghĩa vụ còn thiếu.
- Kết luận phải nói rõ thiếu yêu cầu nào, dựa trên bằng chứng nào và tại mốc chốt nào.

## Tài liệu tham khảo

Các nguồn dưới đây phục vụ tra cứu căn cứ và khái niệm; không biến ngưỡng 120 hay cách phân bổ giả định của Hướng Dương thành quy định chung. Khi áp dụng thực tế, cần kiểm tra toàn văn, điều khoản chuyển tiếp, phạm vi khóa và quy chế của đúng cơ sở; không suy ra văn bản áp dụng chỉ từ năm sinh viên tốt nghiệp.

1. [Bộ Giáo dục và Đào tạo — Thông tư 56/2026/TT-BGDĐT, Ban hành Quy chế đào tạo trình độ đại học](https://vanban.chinhphu.vn/?classid=1&docid=219044&orggroupid=4&pageid=27160).
   Tra cứu hồ sơ văn bản quy chế đào tạo và xác minh căn cứ áp dụng khi thiết lập chính sách xét tín chỉ; trang hồ sơ không thay cho việc đọc toàn văn và quy định của cơ sở.
2. [Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, Ban hành Quy chế đào tạo trình độ đại học](https://vanban.chinhphu.vn/default.aspx?docid=203159&pageid=27160).
   Tra cứu văn bản giai đoạn trước về đào tạo, công nhận kết quả và xét tốt nghiệp khi đối soát hồ sơ lịch sử; phải xác minh phạm vi và điều khoản chuyển tiếp trước khi dùng cho một khóa cụ thể.
3. [European Commission — ECTS Users’ Guide 2015](https://education.ec.europa.eu/document/ects-users-guide-2015).
   Tra cứu phân bổ, tích lũy, chuyển đổi và công nhận tín chỉ theo kết quả học tập; đây là khung tham khảo ECTS, không phải tỷ lệ đổi tự động sang tín chỉ Việt Nam.
