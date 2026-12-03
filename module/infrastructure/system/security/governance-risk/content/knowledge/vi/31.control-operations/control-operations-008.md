# Cải tiến control

## Mục tiêu bài học

Sau bài học, người học có thể:

- Giải thích cải tiến control (biện pháp kiểm soát) và vai trò của hoạt động này trong vận hành chương trình quản trị rủi ro an toàn thông tin.
- Nhận diện cơ hội cải tiến từ kiểm tra định kỳ, chỉ số, sự cố, kiểm toán, phản hồi và thay đổi bối cảnh.
- Phân biệt thiếu sót trong thiết kế, triển khai và vận hành của một kiểm soát.
- Phân tích nguyên nhân gốc để chọn hành động khắc phục phù hợp.
- Lập kế hoạch cải tiến có mức ưu tiên, người chịu trách nhiệm, thời hạn, nguồn lực và tiêu chí hoàn thành.
- Kiểm chứng hiệu lực sau cải tiến và cập nhật hồ sơ, chỉ số, rủi ro còn lại.

## 1. Cải tiến control là gì?

**Cải tiến control là quá trình đánh giá và điều chỉnh có chủ đích đối với thiết kế, phạm vi, cách triển khai hoặc cách vận hành một biện pháp kiểm soát để kiểm soát tiếp tục đáp ứng mục tiêu và giảm rủi ro phù hợp.** Hoạt động này có thể bao gồm sửa cấu hình, thay đổi quy trình, bổ sung giám sát, cải thiện trách nhiệm, nâng cấp công nghệ, đào tạo người thực hiện hoặc thay thế một kiểm soát không còn phù hợp.

Trong quản trị rủi ro an toàn thông tin, kiểm soát không phải thành phần được thiết kế một lần rồi giữ nguyên mãi. Hệ thống thay đổi, dữ liệu tăng, nhân sự luân chuyển, nhà cung cấp cập nhật dịch vụ và phương thức tấn công biến đổi. Một kiểm soát từng phù hợp có thể mất phạm vi bao phủ, vận hành không ổn định hoặc không còn xử lý được kịch bản rủi ro hiện tại.

Ví dụ, tổ chức có quy trình rà soát quyền truy cập mỗi quý. Kết quả kiểm tra cho thấy nhiều tài khoản đã chuyển bộ phận vẫn giữ quyền cũ và một số quản lý phê duyệt danh sách mà không đối chiếu với nhiệm vụ thực tế. Cải tiến có thể bao gồm đồng bộ dữ liệu nhân sự với hệ thống định danh, tự động thu hồi quyền khi thay đổi vai trò, yêu cầu chủ sở hữu dữ liệu xác nhận quyền và theo dõi các trường hợp quá hạn.

Cải tiến cần hướng đến một mục tiêu kiểm soát cụ thể. Việc mua thêm công cụ hoặc tăng số lượng thủ tục không tự động làm kiểm soát hiệu quả hơn. Tổ chức cần chứng minh thay đổi giải quyết được nguyên nhân, cải thiện kết quả và không tạo ra rủi ro mới lớn hơn.

## 2. Vì sao cần cải tiến kiểm soát liên tục?

Hoạt động cải tiến giúp kiểm soát duy trì hiệu lực khi điều kiện thay đổi và giúp tổ chức học từ bằng chứng vận hành. Những lý do phổ biến gồm:

- **Phạm vi thay đổi:** xuất hiện hệ thống, tài khoản, dữ liệu, địa điểm hoặc nhà cung cấp mới mà kiểm soát hiện tại chưa bao phủ.
- **Hiệu lực suy giảm:** kiểm soát không được thực hiện đúng tần suất, cảnh báo không được xử lý hoặc ngoại lệ tích lũy.
- **Sự cố và tình huống suýt xảy ra:** một sự kiện cho thấy biện pháp hiện tại không ngăn, phát hiện hoặc giới hạn hậu quả như dự kiến.
- **Kết quả kiểm toán và đánh giá:** phát hiện thiếu bằng chứng, sai lệch cấu hình, trách nhiệm chưa rõ hoặc quy trình không được tuân thủ.
- **Thay đổi yêu cầu:** mục tiêu kinh doanh, quy định, hợp đồng hoặc khẩu vị rủi ro thay đổi.
- **Cơ hội nâng cao hiệu quả:** có thể giảm thao tác thủ công, rút ngắn thời gian phản hồi, giảm lỗi hoặc tăng khả năng truy vết.
- **Phụ thuộc và rủi ro mới:** kiểm soát hiện tại phụ thuộc vào một người, hệ thống hoặc nhà cung cấp có thể trở thành điểm lỗi đơn.

Không phải mọi phát hiện đều cần một dự án lớn. Một lỗi cấu hình có thể được sửa ngay theo quy trình thay đổi chuẩn; một vấn đề lặp lại do thiết kế quy trình có thể cần điều chỉnh kiến trúc, phân quyền và cách quản trị.

## 3. Chu trình cải tiến control

Một chu trình thực tế có thể kết hợp nguyên tắc PDCA (Plan–Do–Check–Act): lập kế hoạch, thực hiện, kiểm tra kết quả và chuẩn hóa hoặc điều chỉnh tiếp. Trong vận hành kiểm soát, chu trình cần bắt đầu từ mục tiêu và bằng chứng, sau đó kết thúc bằng việc xác nhận hiệu lực và cập nhật hồ sơ.

```mermaid
flowchart TD
    A[Xác định mục tiêu và kiểm soát hiện tại] --> B[Thu thập bằng chứng và phát hiện khoảng trống]
    B --> C[Phân tích nguyên nhân và mức ưu tiên]
    C --> D[Lập kế hoạch cải tiến]
    D --> E[Phê duyệt và triển khai thay đổi]
    E --> F[Kiểm tra thiết kế, phạm vi và vận hành]
    F --> G{Đạt tiêu chí hiệu lực?}
    G -->|Chưa đạt| H[Điều chỉnh hành động]
    H --> E
    G -->|Đạt| I[Chuẩn hóa, cập nhật hồ sơ và theo dõi]
    I --> B
```

Chu trình gồm các hoạt động chính:

1. Xác định mục tiêu kiểm soát và kết quả cần đạt.
2. Thu thập bằng chứng, phát hiện sai lệch hoặc cơ hội cải tiến.
3. Phân tích nguyên nhân và đánh giá mức độ rủi ro.
4. Lựa chọn hành động, người phụ trách, thời hạn và tiêu chí thành công.
5. Phê duyệt, triển khai và quản lý thay đổi.
6. Kiểm tra độc lập hoặc kiểm chứng phù hợp để xác nhận hiệu lực.
7. Chuẩn hóa cách làm, cập nhật tài liệu và tiếp tục theo dõi.

Nếu chỉ hoàn thành bước triển khai mà không kiểm chứng, tổ chức mới biết hành động đã được thực hiện, chưa biết kiểm soát có cải thiện hay không.

## 4. Xác định cơ hội cải tiến từ nguồn bằng chứng

Chất lượng cải tiến phụ thuộc vào chất lượng thông tin đầu vào. Tổ chức nên kết hợp dữ liệu định lượng, quan sát vận hành và phản hồi của người thực hiện.

| Nguồn thông tin | Điều cần tìm | Ví dụ phát hiện |
|---|---|---|
| Giám sát và chỉ số kiểm soát | Xu hướng, tỷ lệ lỗi, độ trễ, ngoại lệ và mức bao phủ. | Tỷ lệ tài khoản đặc quyền chưa được rà soát tăng qua ba kỳ. |
| Sự cố và tình huống suýt xảy ra | Kiểm soát nào đã thất bại, bị bỏ qua hoặc phát hiện chậm. | Tài khoản nghỉ việc vẫn truy cập được hệ thống trong hai ngày. |
| Kiểm toán và đánh giá độc lập | Thiếu thiết kế, bằng chứng, trách nhiệm hoặc tuân thủ. | Hồ sơ phê duyệt thay đổi không thể hiện người kiểm tra độc lập. |
| Kiểm thử và diễn tập | Kiểm soát có hoạt động như thiết kế trong tình huống thực tế không. | Cảnh báo được tạo nhưng không chuyển đến người trực. |
| Phản hồi của người dùng và vận hành | Điểm khó thực hiện, thao tác vòng tránh và nguyên nhân lỗi. | Nhân viên chia sẻ tài khoản vì quy trình cấp quyền quá chậm. |
| Thay đổi hệ thống và bối cảnh | Thành phần mới, phụ thuộc mới hoặc yêu cầu mới. | Ứng dụng mới chưa được đưa vào quy trình quản lý bản vá. |
| Rà soát nhà cung cấp | Hiệu lực cam kết, sự cố bên thứ ba và thay đổi dịch vụ. | Nhà cung cấp thay đổi cách gửi nhật ký nhưng tổ chức chưa cập nhật tích hợp. |

Khi ghi nhận phát hiện, cần phân biệt sự kiện đã được xác minh với giả định. Một chỉ số tăng có thể là tín hiệu cần điều tra chứ chưa chứng minh nguyên nhân. Ví dụ, số cảnh báo tăng có thể do nhiều cuộc tấn công hơn, do quy tắc phát hiện nhạy hơn hoặc do cấu hình sai tạo cảnh báo giả.

## 5. Phân loại khoảng trống kiểm soát

Trước khi chọn giải pháp, cần xác định kiểm soát thiếu ở khía cạnh nào. Ba lớp phân tích thường hữu ích là thiết kế, triển khai và hiệu lực vận hành.

### Thiếu sót trong thiết kế (design deficiency)

Kiểm soát được thiết kế không phù hợp với mục tiêu, kịch bản hoặc bối cảnh. Ví dụ, quy trình rà soát quyền chỉ kiểm tra tài khoản nhân viên chính thức nhưng không bao gồm nhà thầu và tài khoản dịch vụ. Dù quy trình được thực hiện đúng, một phần rủi ro vẫn không được xử lý.

Hành động cải tiến có thể cần thay đổi mục tiêu, phạm vi, tiêu chí, cơ chế kiểm soát hoặc kiến trúc.

### Thiếu sót trong triển khai (implementation gap)

Thiết kế phù hợp nhưng chưa được áp dụng đầy đủ. Ví dụ, chính sách yêu cầu MFA cho tài khoản quản trị nhưng một số hệ thống cũ chưa được cấu hình. Hành động có thể gồm hoàn tất cấu hình, mở rộng phạm vi, xử lý ngoại lệ và xác minh toàn bộ tài sản.

### Thiếu sót trong vận hành (operating deficiency)

Kiểm soát đã được thiết kế và triển khai nhưng không hoạt động ổn định hoặc không được thực hiện đúng. Ví dụ, quy trình rà soát quyền có lịch hằng quý nhưng người quản lý thường phê duyệt muộn hoặc không kiểm tra danh sách. Hành động có thể gồm thay đổi trách nhiệm, thời hạn, cơ chế nhắc việc, kiểm tra chất lượng và chuyển cấp khi quá hạn.

Một phát hiện có thể liên quan đến nhiều lớp. Không nên kết luận “do con người” khi chưa xem xét giao diện, nguồn lực, quy trình, quyền hạn và cách đo lường hiệu quả.

## 6. Phân tích nguyên nhân gốc

Sửa biểu hiện trước mắt có thể cần thiết để giảm rủi ro tức thời, nhưng cải tiến lâu dài cần xử lý nguyên nhân tạo ra sai lệch. **Phân tích nguyên nhân gốc (root cause analysis)** tìm hiểu điều kiện và cơ chế khiến vấn đề xuất hiện hoặc lặp lại.

Một số phương pháp đơn giản:

- **5 Whys:** hỏi “vì sao?” nhiều lần để đi từ biểu hiện đến nguyên nhân hệ thống. Số lần hỏi không cố định; dừng khi đã xác định được nguyên nhân có thể kiểm chứng và có thể tác động.
- **Sơ đồ xương cá (Ishikawa):** nhóm nguyên nhân theo con người, quy trình, công nghệ, dữ liệu, môi trường và quản trị.
- **Phân tích chuỗi sự kiện:** dựng lại trình tự, quyết định, điều kiện và điểm kiểm soát trong một sự cố.
- **Phân tích sai hỏng:** xác định cách kiểm soát có thể thất bại, hậu quả, khả năng phát hiện và mức ưu tiên xử lý.

Ví dụ với tài khoản nghỉ việc vẫn hoạt động:

| Câu hỏi | Phát hiện minh họa |
|---|---|
| Vì sao tài khoản chưa bị thu hồi? | Bộ phận IT không nhận được yêu cầu nghỉ việc đúng lúc. |
| Vì sao IT không nhận được yêu cầu? | Thông tin được gửi qua email thủ công. |
| Vì sao quy trình dựa vào email? | Hệ thống nhân sự và hệ thống định danh chưa tích hợp. |
| Vì sao chưa tích hợp? | Chưa có chủ sở hữu liên chức năng và ngân sách được phê duyệt. |
| Vì sao vấn đề kéo dài? | Chỉ số thời gian thu hồi quyền không được theo dõi và không có cơ chế chuyển cấp. |

Nguyên nhân có thể không chỉ là thiếu tích hợp. Nhóm cần xác minh dữ liệu, phỏng vấn các bên, xem nhật ký và kiểm tra các trường hợp tương tự trước khi kết luận. Có thể có nhiều nguyên nhân cùng góp phần.

Không nên dùng phân tích nguyên nhân để tìm người đổ lỗi. Mục tiêu là hiểu hệ thống công việc và điều kiện tạo ra sai lệch để chọn hành động có khả năng ngăn tái diễn.

## 7. Chọn và ưu tiên hành động cải tiến

Hành động cần xử lý nguyên nhân, phù hợp với mức rủi ro và có thể kiểm chứng. Có thể cân nhắc các nhóm hành động sau:

- **Loại bỏ nguyên nhân:** bỏ quy trình thủ công dễ gây lỗi, loại bỏ quyền không cần thiết hoặc ngừng sử dụng thành phần không còn an toàn.
- **Thiết kế lại kiểm soát:** mở rộng phạm vi, thay đổi tiêu chí, bổ sung bước phê duyệt độc lập hoặc thay đổi kiến trúc.
- **Tự động hóa:** đồng bộ dữ liệu, thực thi chính sách, tạo cảnh báo và theo dõi thời hạn.
- **Tăng khả năng phát hiện:** bổ sung nhật ký, chỉ số, kiểm tra mẫu hoặc cơ chế giám sát ngoại lệ.
- **Cải thiện phản ứng và phục hồi:** rút ngắn thời gian xử lý, làm rõ đầu mối, diễn tập và nâng cao khả năng khôi phục.
- **Nâng cao năng lực:** đào tạo theo vai trò, hướng dẫn thao tác, cập nhật quy trình và cung cấp công cụ phù hợp.
- **Tăng trách nhiệm giải trình:** xác định chủ sở hữu, cấp phê duyệt, thời hạn và quy tắc chuyển cấp.

Ưu tiên hành động dựa trên các yếu tố:

1. Mức rủi ro và tác động nếu không hành động.
2. Phạm vi tài sản, dữ liệu, dịch vụ và số người bị ảnh hưởng.
3. Khả năng tái diễn và tốc độ rủi ro có thể tăng.
4. Nghĩa vụ pháp lý, hợp đồng hoặc yêu cầu bắt buộc.
5. Mức độ khả thi, thời gian, chi phí và nguồn lực.
6. Sự phụ thuộc giữa hành động và khả năng tạo ra rủi ro mới.

Các vấn đề có thể gây vi phạm nghĩa vụ hoặc ảnh hưởng nghiêm trọng đến dịch vụ trọng yếu cần được xử lý theo cơ chế ưu tiên và chuyển cấp của tổ chức, ngay cả khi giải pháp đầy đủ cần nhiều thời gian. Trong thời gian chờ, có thể áp dụng biện pháp tạm thời để giảm phơi lộ.

Không nên ưu tiên chỉ dựa trên chi phí thấp hoặc độ dễ triển khai. Một cải tiến nhỏ nhưng không xử lý nguyên nhân có thể làm vấn đề lặp lại và tiêu tốn nhiều nguồn lực hơn về sau.

## 8. Lập kế hoạch cải tiến có thể kiểm chứng

Mỗi hành động nên được mô tả đủ cụ thể để người thực hiện và người kiểm tra hiểu cùng một kết quả cần đạt.

| Trường thông tin | Nội dung cần xác định |
|---|---|
| Mã phát hiện/hành động | Định danh để liên kết với rủi ro, kiểm soát và hồ sơ kiểm toán. |
| Vấn đề và bằng chứng | Mô tả sai lệch, phạm vi, thời điểm và nguồn bằng chứng. |
| Nguyên nhân gốc | Nguyên nhân đã được xác minh và các yếu tố góp phần. |
| Mục tiêu cải tiến | Kết quả kiểm soát cần đạt sau thay đổi. |
| Hành động | Việc cụ thể cần thực hiện, có thể chia thành các mốc. |
| Người chịu trách nhiệm | Người trực tiếp thực hiện và người chịu trách nhiệm cuối cùng. |
| Nguồn lực/phụ thuộc | Ngân sách, nhân sự, nhà cung cấp, hệ thống và phê duyệt cần thiết. |
| Mức ưu tiên | Căn cứ theo rủi ro, tác động, nghĩa vụ và thời hạn. |
| Thời hạn | Ngày bắt đầu, mốc trung gian và ngày hoàn tất. |
| Tiêu chí nghiệm thu | Điều kiện đo lường được để xác nhận hành động đã hoàn thành. |
| Kiểm chứng hiệu lực | Phương pháp, mẫu, người kiểm tra và thời điểm đánh giá sau triển khai. |
| Rủi ro còn lại | Rủi ro sau cải tiến và quyết định cần thiết. |

Ví dụ tiêu chí nghiệm thu không nên chỉ ghi “đã triển khai quy trình mới”. Có thể ghi: “100% tài khoản nhân viên đã nghỉ việc trong mẫu kiểm tra được khóa trong thời hạn quy định; mọi trường hợp ngoại lệ có người phê duyệt và lý do; kết quả được xác nhận bằng dữ liệu nhân sự và nhật ký hệ thống định danh”.

Kế hoạch cần phân biệt **hoàn thành hành động** với **đạt hiệu quả**. Cấu hình đã thay đổi có thể được nghiệm thu về mặt kỹ thuật nhưng vẫn cần quan sát trong một khoảng thời gian để xác minh lỗi giảm và quy trình được duy trì.

## 9. Quản lý thay đổi khi cải tiến kiểm soát

Cải tiến có thể ảnh hưởng đến hoạt động, quyền truy cập, dữ liệu hoặc các hệ thống phụ thuộc. Vì vậy, thay đổi cần được quản lý theo quy trình phù hợp với mức độ tác động.

Trước khi triển khai, cần:

- Xác định phạm vi và các hệ thống, người dùng, nhà cung cấp bị ảnh hưởng.
- Đánh giá rủi ro của thay đổi, bao gồm nguy cơ gián đoạn hoặc khóa nhầm quyền hợp lệ.
- Có phê duyệt, kế hoạch triển khai, người thực hiện và người kiểm tra.
- Thử nghiệm trong môi trường phù hợp khi có thể.
- Chuẩn bị kế hoạch quay lui hoặc phương án khôi phục nếu thay đổi thất bại.
- Thông báo và hướng dẫn cho người dùng hoặc nhóm vận hành bị ảnh hưởng.
- Lưu cấu hình trước/sau, nhật ký thay đổi và kết quả kiểm thử.

Thay đổi khẩn cấp có thể được xử lý theo quy trình khẩn cấp đã phê duyệt, nhưng vẫn cần ghi nhận lý do, người phê duyệt, kiểm tra sau triển khai và rà soát hồi cứu. Không nên để nhãn “khẩn cấp” trở thành cách bỏ qua kiểm soát thay đổi thông thường.

## 10. Kiểm chứng hiệu lực sau cải tiến

Sau khi hành động được triển khai, cần kiểm tra xem kiểm soát có đạt mục tiêu và xử lý được nguyên nhân hay không. Có thể kết hợp các hình thức:

- Kiểm tra cấu hình và phạm vi bao phủ.
- Lấy mẫu hồ sơ hoặc giao dịch trong một khoảng thời gian đại diện.
- Thử nghiệm kiểm soát bằng tình huống mô phỏng an toàn.
- Quan sát quy trình và phỏng vấn người thực hiện.
- Đối chiếu nhật ký trước và sau thay đổi.
- Theo dõi chỉ số kiểm soát và chỉ số rủi ro.
- Rà soát độc lập bởi người không trực tiếp triển khai hành động.

Ví dụ, sau khi tự động hóa thu hồi quyền, nhóm kiểm tra một mẫu nhân sự đã nghỉ việc, chuyển bộ phận và nghỉ tạm thời. Cần xác minh hệ thống nhận đúng sự kiện, quyền bị thu hồi hoặc điều chỉnh đúng phạm vi, nhật ký được lưu và các ngoại lệ được phê duyệt. Nếu chỉ thử một trường hợp nghỉ việc thông thường, kiểm soát có thể vẫn thất bại với tài khoản dịch vụ hoặc nhân sự chuyển bộ phận.

Kết quả kiểm chứng có thể là:

- **Đạt:** tiêu chí hiệu lực được đáp ứng và có bằng chứng đủ tin cậy.
- **Đạt một phần:** một số tiêu chí đạt nhưng còn khoảng trống cần hành động tiếp.
- **Không đạt:** kiểm soát không đạt mục tiêu hoặc nguyên nhân gốc chưa được xử lý.
- **Chưa đủ bằng chứng:** chưa thể kết luận; cần mở rộng mẫu, kéo dài thời gian quan sát hoặc thu thập thêm dữ liệu.

Nếu không đạt, hành động phải được điều chỉnh hoặc bổ sung. Không nên đóng phát hiện chỉ vì đã hoàn thành một phiếu công việc.

## 11. Đo lường kết quả cải tiến

Chỉ số giúp tổ chức biết kiểm soát có đang vận hành như mong đợi và cải tiến có tạo ra thay đổi bền vững hay không. Cần kết hợp chỉ số hoạt động kiểm soát với chỉ số rủi ro và kết quả thực tế.

| Loại chỉ số | Ý nghĩa | Ví dụ |
|---|---|---|
| Chỉ số thực hiện (activity metric) | Đo khối lượng hoặc tần suất hoạt động. | Số lần rà soát quyền được thực hiện trong quý. |
| Chỉ số hiệu lực (effectiveness metric) | Đo mức độ kiểm soát đạt mục tiêu. | Tỷ lệ tài khoản sai quyền được thu hồi trong thời hạn. |
| Chỉ số rủi ro chính (KRI) | Cảnh báo mức phơi lộ hoặc nguy cơ tăng. | Số tài khoản đặc quyền không có chủ sở hữu hoặc chưa được xác thực mạnh. |
| Chỉ số kết quả (outcome metric) | Đo tác động cuối cùng đến hoạt động hoặc sự cố. | Số lần truy cập trái phép thành công, thời gian gián đoạn hoặc số sự cố lặp lại. |

Ví dụ về một số chỉ số:

- Tỷ lệ tài khoản được rà soát đúng hạn.
- Tỷ lệ ngoại lệ có phê duyệt và ngày hết hạn.
- Thời gian trung bình từ khi nhân sự rời tổ chức đến khi quyền truy cập bị thu hồi.
- Tỷ lệ cảnh báo được phân công và xử lý trong SLA.
- Tỷ lệ bản sao lưu có kết quả khôi phục đạt yêu cầu.
- Số phát hiện lặp lại theo cùng nguyên nhân.
- Tỷ lệ hành động cải tiến quá hạn theo mức độ rủi ro.

Mỗi chỉ số cần có định nghĩa, công thức, nguồn dữ liệu, tần suất, chủ sở hữu, ngưỡng cảnh báo và cách xử lý khi vượt ngưỡng. Không nên đặt chỉ tiêu dễ đạt nhưng không phản ánh hiệu lực. Ví dụ, tỷ lệ hoàn thành đào tạo cao không chứng minh người học nhận biết được email giả mạo trong tình huống thực tế.

## 12. Ví dụ tổng hợp: cải tiến quy trình rà soát quyền truy cập

Một doanh nghiệp rà soát quyền truy cập vào hệ thống nhân sự mỗi quý. Báo cáo kiểm tra cho thấy 12% tài khoản trong mẫu có quyền không còn phù hợp; một số tài khoản nhà thầu không có ngày hết hạn; nhiều xác nhận của quản lý được thực hiện hàng loạt mà không có giải thích.

### Xác định vấn đề và nguyên nhân

Nhóm đánh giá kiểm tra nhật ký cấp/thu hồi quyền, hồ sơ nhân sự, danh sách nhà thầu và phỏng vấn quản lý. Các nguyên nhân được xác minh gồm:

- Dữ liệu thay đổi vai trò từ hệ thống nhân sự không tự động chuyển đến hệ thống định danh.
- Quy trình chưa yêu cầu chủ sở hữu dữ liệu xác nhận quyền nhạy cảm.
- Tài khoản nhà thầu thiếu ngày hết hạn và người bảo trợ chịu trách nhiệm.
- Không có chỉ số theo dõi tỷ lệ xác nhận muộn và quyền không phù hợp.

### Kế hoạch cải tiến

| Hành động | Người phụ trách | Tiêu chí hoàn thành |
|---|---|---|
| Tích hợp sự kiện thay đổi nhân sự với quy trình cấp/thu hồi quyền | Nhóm IAM và nhân sự | Sự kiện nghỉ việc/chuyển bộ phận được xử lý tự động và có nhật ký. |
| Yêu cầu chủ sở hữu dữ liệu xác nhận quyền nhạy cảm | Chủ sở hữu ứng dụng | Mọi quyền thuộc nhóm nhạy cảm có người xác nhận và căn cứ. |
| Bổ sung ngày hết hạn và người bảo trợ cho tài khoản nhà thầu | Quản lý nhà cung cấp và IAM | Tài khoản thiếu ngày hết hạn bị chặn hoặc chuyển cấp theo quy trình. |
| Theo dõi xác nhận muộn và ngoại lệ | Quản trị rủi ro/kiểm soát | Báo cáo chỉ số hằng tháng và có người xử lý trường hợp vượt ngưỡng. |

### Kiểm chứng sau triển khai

Sau khi thay đổi, nhóm kiểm tra mẫu nhân sự nghỉ việc, chuyển bộ phận và nhà thầu kết thúc hợp đồng. Nhóm xác minh sự kiện được chuyển đúng, quyền được thu hồi hoặc điều chỉnh trong thời hạn, ngoại lệ được phê duyệt và nhật ký có thể truy vết. Sau hai chu kỳ rà soát, tổ chức so sánh tỷ lệ quyền không phù hợp và tỷ lệ xác nhận muộn với đường cơ sở trước cải tiến.

Nếu tỷ lệ quyền không phù hợp giảm nhưng vẫn còn tài khoản nhà thầu không có người bảo trợ, phát hiện chưa thể đóng hoàn toàn. Cần bổ sung hành động và đánh giá lại rủi ro còn lại. Khi tiêu chí được đáp ứng và bằng chứng đủ tin cậy, người có thẩm quyền mới xác nhận đóng phát hiện.

## 13. Vai trò và trách nhiệm trong cải tiến

Việc cải tiến thường cần nhiều bộ phận. Vai trò cần được phân định để hành động không bị bỏ trống hoặc tự kiểm tra chính công việc của mình mà không có giám sát phù hợp.

| Vai trò | Trách nhiệm trong cải tiến |
|---|---|
| Người sở hữu rủi ro | Xác định mức ưu tiên, xem xét tác động, đề xuất hành động và theo dõi rủi ro còn lại. |
| Chủ sở hữu kiểm soát | Mô tả cách kiểm soát vận hành, phân tích nguyên nhân, triển khai hành động và cung cấp bằng chứng. |
| Nhóm vận hành/kỹ thuật | Thực hiện thay đổi kỹ thuật, kiểm thử, lưu cấu hình và duy trì hoạt động. |
| Quản trị rủi ro/an toàn thông tin | Hướng dẫn tiêu chí, thách thức giả định, theo dõi phát hiện và đánh giá tính đầy đủ của bằng chứng. |
| Kiểm toán/đánh giá độc lập | Kiểm tra độc lập theo phạm vi được giao; không thay thế trách nhiệm triển khai của chủ sở hữu kiểm soát. |
| Lãnh đạo có thẩm quyền | Phê duyệt nguồn lực, mức ưu tiên, ngoại lệ và quyết định chấp nhận rủi ro còn lại theo quy định. |

Với cải tiến nhỏ, một người có thể đảm nhiệm nhiều nhiệm vụ nếu quy chế cho phép. Với thay đổi quan trọng hoặc rủi ro cao, nên có người kiểm chứng độc lập để tăng độ tin cậy.

## 14. Duy trì cải tiến và quản lý tri thức

Khi một cải tiến đạt hiệu quả, tổ chức cần chuẩn hóa để kết quả được duy trì:

- Cập nhật chính sách, quy trình, hướng dẫn, cấu hình chuẩn và tài liệu vận hành.
- Cập nhật danh mục kiểm soát, chủ sở hữu, phạm vi và tần suất thực hiện.
- Đào tạo người dùng và nhóm vận hành về thay đổi có liên quan.
- Cập nhật chỉ số, ngưỡng cảnh báo và lịch rà soát.
- Ghi lại bài học từ sự cố, kiểm toán, thử nghiệm và phản hồi.
- Xem xét liệu cải tiến có thể áp dụng cho hệ thống hoặc đơn vị khác có cùng nguyên nhân.
- Theo dõi tác dụng phụ và rủi ro mới sau khi thay đổi.

Không nên sao chép một giải pháp sang môi trường khác mà chưa kiểm tra bối cảnh. Một cơ chế tự động phù hợp với hệ thống tập trung có thể không phù hợp với thiết bị vận hành cũ hoặc môi trường có yêu cầu sẵn sàng đặc biệt.

## 15. Lỗi thường gặp khi cải tiến control

- **Sửa biểu hiện mà bỏ nguyên nhân:** xử lý một tài khoản sai quyền nhưng không thay đổi quy trình khiến sai lệch tiếp tục tái diễn.
- **Thêm thủ tục không cần thiết:** tăng số bước phê duyệt nhưng không làm rõ trách nhiệm hoặc cải thiện bằng chứng.
- **Tự động hóa quy trình chưa rõ:** biến một quy trình sai thành quy trình sai được thực hiện nhanh hơn.
- **Đo số lượng thay vì hiệu lực:** số lần kiểm tra tăng nhưng chất lượng phát hiện và xử lý không cải thiện.
- **Không xác định đường cơ sở:** không có dữ liệu trước thay đổi nên không thể biết kết quả đã tốt hơn hay chưa.
- **Không quản lý thay đổi:** cấu hình mới gây gián đoạn hoặc tạo quyền truy cập ngoài dự kiến.
- **Đóng phát hiện quá sớm:** hành động đã triển khai nhưng chưa có bằng chứng vận hành hoặc chưa kiểm tra qua chu kỳ đại diện.
- **Không giao chủ sở hữu:** hành động không có người chịu trách nhiệm cuối cùng và dễ quá hạn.
- **Bỏ qua tác dụng phụ:** cải tiến một kiểm soát làm tăng thao tác thủ công, tạo điểm lỗi đơn hoặc ảnh hưởng trải nghiệm người dùng.
- **Không cập nhật tài liệu:** hệ thống đã thay đổi nhưng quy trình và hướng dẫn vẫn mô tả cách làm cũ.

## 16. Bài tập áp dụng

Một công ty cung cấp dịch vụ trực tuyến có quy trình quản lý thay đổi hệ thống. Mọi thay đổi sản xuất phải được phê duyệt và có kế hoạch quay lui. Kết quả kiểm tra quý gần nhất cho thấy 18% thay đổi được lấy mẫu thiếu bằng chứng kiểm thử; một số thay đổi khẩn cấp được hoàn tất nhưng không có rà soát sau triển khai. Nhật ký thay đổi nằm ở nhiều công cụ khác nhau và không có báo cáo tổng hợp.

**Yêu cầu:**

1. Phân loại các phát hiện theo thiếu sót thiết kế, triển khai hoặc vận hành.
2. Xác định nguồn bằng chứng cần thu thập để xác minh phạm vi và mức độ của vấn đề.
3. Thực hiện phân tích nguyên nhân gốc cho ít nhất một phát hiện.
4. Đề xuất các hành động cải tiến và ưu tiên theo mức rủi ro.
5. Lập kế hoạch với người phụ trách, thời hạn, nguồn lực và tiêu chí nghiệm thu.
6. Đề xuất cách quản lý thay đổi và kiểm chứng hiệu lực sau triển khai.
7. Xây dựng ít nhất ba chỉ số để theo dõi chất lượng kiểm soát thay đổi.

**Gợi ý phân tích:**

- Thiếu bằng chứng kiểm thử có thể do thiết kế yêu cầu chưa rõ, công cụ không lưu bằng chứng tập trung hoặc người phê duyệt không kiểm tra đầy đủ.
- Thay đổi khẩn cấp thiếu rà soát sau triển khai là dấu hiệu của khoảng trống trong quy trình hoặc việc thực hiện quy trình.
- Hành động có thể gồm mẫu hồ sơ bắt buộc, kho lưu bằng chứng tập trung, tự động liên kết mã thay đổi với kết quả kiểm thử và cơ chế nhắc việc rà soát sau thay đổi.
- Chỉ số có thể gồm tỷ lệ thay đổi có đủ bằng chứng trước triển khai, tỷ lệ thay đổi khẩn cấp được rà soát đúng hạn và tỷ lệ thay đổi gây sự cố.
- Cần kiểm tra qua nhiều chu kỳ và mẫu đại diện trước khi kết luận kiểm soát đã cải thiện bền vững.

## Ghi nhớ

- Cải tiến control là quá trình điều chỉnh thiết kế, phạm vi, triển khai hoặc vận hành để kiểm soát tiếp tục đáp ứng mục tiêu.
- Cơ hội cải tiến đến từ chỉ số, sự cố, kiểm toán, kiểm thử, phản hồi và thay đổi bối cảnh.
- Phân biệt thiếu sót thiết kế, khoảng trống triển khai và thiếu hiệu lực vận hành trước khi chọn giải pháp.
- Phân tích nguyên nhân gốc giúp xử lý điều kiện tạo ra vấn đề và giảm khả năng tái diễn.
- Kế hoạch cải tiến cần có hành động, người chịu trách nhiệm, thời hạn, nguồn lực và tiêu chí thành công.
- Quản lý thay đổi và kiểm chứng hiệu lực là phần bắt buộc của cải tiến.
- Chỉ đóng phát hiện khi hành động và hiệu lực được xác minh bằng bằng chứng phù hợp.
- Theo dõi chỉ số và cập nhật tài liệu để duy trì kết quả, đồng thời phát hiện rủi ro mới.

Cải tiến control giúp chương trình quản trị rủi ro an toàn thông tin thích ứng với thay đổi và học từ hoạt động thực tế. Khi mỗi phát hiện được chuyển thành hành động có chủ sở hữu, được kiểm chứng và theo dõi, tổ chức có thể nâng cao hiệu lực kiểm soát, giảm rủi ro còn lại và tạo bằng chứng đáng tin cậy cho quyết định quản trị.
