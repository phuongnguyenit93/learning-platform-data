# Kế hoạch treatment

## 1. Kế hoạch treatment là gì?

**Kế hoạch treatment (risk treatment plan – kế hoạch xử lý rủi ro)** là tài liệu ghi lại những quyết định và hành động mà tổ chức sẽ thực hiện để thay đổi mức rủi ro, cùng với người chịu trách nhiệm, nguồn lực, thời hạn, kết quả mong đợi và cách xác nhận hiệu quả. Kế hoạch biến kết quả đánh giá rủi ro thành công việc có thể giao, theo dõi và kiểm tra.

Trong quản trị rủi ro an toàn thông tin, việc nhận diện một kịch bản có mức rủi ro Cao mới chỉ cho biết tổ chức cần quan tâm. Để xử lý được, cần xác định sẽ làm gì, vì sao biện pháp đó phù hợp, ai có quyền quyết định, cần ngân sách và năng lực nào, khi nào hoàn thành và mức rủi ro còn lại có được chấp nhận hay không.

Ví dụ, tổ chức đánh giá nguy cơ tài khoản quản trị của nhà cung cấp bị chiếm quyền ở mức Cao. Kế hoạch treatment có thể yêu cầu chuyển sang cấp quyền đúng thời gian, bắt buộc MFA, giới hạn nguồn kết nối, ghi log phiên đặc quyền và rà soát định kỳ. Mỗi hành động cần có chủ sở hữu, ngày hoàn thành, tiêu chí nghiệm thu và bằng chứng. Sau khi triển khai, tổ chức đánh giá lại kịch bản để xác định mức rủi ro còn lại.

Trong module **SECURITY_GOVERNANCE_RISK**, kế hoạch treatment liên kết đánh giá rủi ro với khẩu vị rủi ro, lựa chọn kiểm soát, phân định trách nhiệm và theo dõi rủi ro còn lại. Hồ sơ cần đủ rõ để lãnh đạo hiểu quyết định, nhóm triển khai biết việc cần làm và kiểm toán có thể truy vết căn cứ cũng như kết quả.

## 2. Mục tiêu và phạm vi của kế hoạch

Một kế hoạch treatment tốt cần đạt các mục tiêu sau:

- Đưa mức rủi ro về trong khẩu vị hoặc ngưỡng chấp nhận đã được phê duyệt.
- Chỉ rõ các biện pháp cần thực hiện và cách chúng tác động đến khả năng xảy ra hoặc hậu quả.
- Phân công người chịu trách nhiệm và xác định quyền quyết định.
- Bảo đảm hành động có nguồn lực, mốc thời gian và phụ thuộc được quản lý.
- Xác định kết quả cần đạt và bằng chứng dùng để xác minh.
- Làm rõ phần rủi ro còn lại, cách giám sát và thẩm quyền chấp nhận.

Kế hoạch có thể áp dụng cho một rủi ro, một nhóm rủi ro có cùng phương án xử lý hoặc một chương trình cải thiện kiểm soát. Phạm vi cần ghi rõ tài sản, quy trình, đơn vị, môi trường, nhà cung cấp và khoảng thời gian liên quan. Nếu một chương trình gồm nhiều rủi ro, mỗi rủi ro vẫn cần có liên kết riêng để tránh mất dấu vết về mức rủi ro và người chịu trách nhiệm.

Kế hoạch treatment không thay thế hồ sơ đánh giá rủi ro, chính sách, thiết kế kỹ thuật, kế hoạch dự án, kế hoạch ứng phó sự cố hoặc hợp đồng. Nó liên kết các tài liệu này và ghi nhận quyết định xử lý ở cấp rủi ro.

## 3. Các lựa chọn xử lý rủi ro

Tổ chức thường xem xét bốn hướng xử lý chính. Việc lựa chọn phải dựa trên mục tiêu, khẩu vị rủi ro, nghĩa vụ, chi phí, thời gian và khả năng triển khai.

| Lựa chọn | Ý nghĩa | Ví dụ trong an toàn thông tin |
|---|---|---|
| Tránh né (avoid) | Dừng, không bắt đầu hoặc thay đổi hoạt động tạo ra rủi ro | Không đưa dữ liệu nhạy cảm vào dịch vụ chưa đáp ứng yêu cầu bảo vệ; ngừng dùng phần mềm hết hỗ trợ |
| Giảm thiểu hoặc thay đổi rủi ro (modify/reduce) | Thực hiện kiểm soát để giảm khả năng xảy ra, giảm hậu quả hoặc tăng khả năng phát hiện và phục hồi | Bật MFA, giới hạn quyền, phân đoạn mạng, mã hóa, giám sát và kiểm thử khôi phục |
| Chia sẻ hoặc chuyển giao (share/transfer) | Phân bổ một phần tác động hoặc trách nhiệm tài chính qua hợp đồng, bảo hiểm hay thỏa thuận | Mua bảo hiểm an ninh mạng, thỏa thuận mức dịch vụ và trách nhiệm xử lý sự cố với nhà cung cấp |
| Duy trì hoặc chấp nhận (retain/accept) | Giữ lại rủi ro sau khi xem xét lợi ích, chi phí và thẩm quyền | Chấp nhận một mức gián đoạn nhỏ trong giới hạn đã phê duyệt, có giám sát và thời hạn rà soát |

Các lựa chọn có thể kết hợp. Tổ chức có thể giảm thiểu phần lớn rủi ro, chia sẻ một phần tổn thất tài chính và chấp nhận phần rủi ro còn lại. Chuyển giao bằng hợp đồng hoặc bảo hiểm không loại bỏ hoàn toàn trách nhiệm của tổ chức đối với dữ liệu, khách hàng, nghĩa vụ pháp lý và tính liên tục của dịch vụ.

### 3.1. Chọn biện pháp theo cơ chế rủi ro

Biện pháp cần tác động đến nguyên nhân, đường dẫn, sự kiện hoặc hậu quả đã mô tả trong kịch bản. Nếu rủi ro phát sinh từ quyền truy cập quá rộng, đào tạo chung có thể không đủ; cần điều chỉnh mô hình quyền, rà soát tài khoản và giám sát sử dụng. Nếu hậu quả chính là gián đoạn dịch vụ, chỉ tăng cường xác thực có thể không giải quyết đầy đủ nhu cầu khôi phục.

Khi chọn biện pháp, hãy hỏi:

1. Biện pháp làm giảm khả năng xảy ra ở bước nào?
2. Biện pháp làm giảm phạm vi hoặc mức độ hậu quả ra sao?
3. Biện pháp giúp phát hiện, ứng phó hoặc khôi phục nhanh hơn như thế nào?
4. Có rủi ro mới nào phát sinh từ chính biện pháp đó không?
5. Có bằng chứng nào chứng minh biện pháp đã triển khai và hoạt động hiệu quả?

## 4. Đầu vào cần có trước khi lập kế hoạch

Trước khi viết kế hoạch, cần tập hợp và xác nhận các thông tin liên quan:

- **Hồ sơ rủi ro:** mã rủi ro, chủ đề, kịch bản, nguyên nhân, sự kiện, hậu quả và phạm vi.
- **Kết quả đánh giá:** mức rủi ro vốn có hoặc hiện tại, khả năng xảy ra, tác động, độ tin cậy và giả định.
- **Khẩu vị và ngưỡng chấp nhận:** tiêu chí xác định mức nào cần xử lý, mức nào có thể duy trì và cấp nào được quyền chấp nhận.
- **Kiểm soát hiện có:** mô tả, chủ sở hữu, phạm vi, trạng thái vận hành và bằng chứng hiệu lực.
- **Yêu cầu bắt buộc:** nghĩa vụ pháp lý, hợp đồng, tiêu chuẩn, chính sách và cam kết với khách hàng.
- **Bối cảnh triển khai:** kiến trúc, phụ thuộc, nhà cung cấp, năng lực nhân sự, ngân sách và các thay đổi đang diễn ra.
- **Quyết định trước đây:** ngoại lệ, chấp nhận rủi ro, hành động đang mở và lịch sử thay đổi.

Nếu dữ liệu chưa đầy đủ, cần ghi khoảng trống và người xác minh. Đối với rủi ro có hậu quả nghiêm trọng hoặc dấu hiệu đang diễn ra, có thể cần hành động bảo vệ tạm thời trong khi tiếp tục xác minh. Không nên trì hoãn biện pháp khẩn cấp chỉ vì hồ sơ chưa hoàn chỉnh.

## 5. Quy trình lập kế hoạch treatment

### Bước 1. Xác nhận rủi ro và mục tiêu xử lý

Xác nhận kịch bản, tài sản, mục tiêu bị ảnh hưởng, mức rủi ro hiện tại và tiêu chí chấp nhận. Nêu rõ trạng thái cần đạt: giảm khả năng xảy ra, giảm tác động, cải thiện phát hiện, tăng khả năng khôi phục hay loại bỏ hoạt động tạo rủi ro.

Mục tiêu nên cụ thể và kiểm chứng được. Ví dụ: “giảm rủi ro truy cập trái phép vào tài khoản quản trị của nhà cung cấp bằng cách chỉ cho phép phiên đã phê duyệt, có MFA và tự động thu hồi quyền khi kết thúc” rõ hơn “tăng cường bảo mật tài khoản”.

### Bước 2. Xác định mức rủi ro mục tiêu

Mức mục tiêu là trạng thái rủi ro mà tổ chức muốn đạt sau khi thực hiện biện pháp. Mục tiêu phải phù hợp với khẩu vị và ngưỡng chấp nhận đã phê duyệt. Có thể xác định bằng nhãn định tính, chỉ số định lượng hoặc tiêu chí vận hành.

Không phải mọi rủi ro đều cần giảm xuống mức Thấp. Một số rủi ro có thể được chấp nhận ở mức Trung bình nếu nằm trong khẩu vị và có giám sát; một số nghĩa vụ bắt buộc hoặc tác động đến an toàn con người có thể không được chấp nhận dù điểm ma trận thấp. Cần nêu rõ lý do và cấp phê duyệt.

### Bước 3. Xác định nguyên nhân và điểm kiểm soát

Phân tích đường dẫn trong kịch bản để tìm nơi có thể can thiệp. Một kịch bản có thể có nhiều điểm kiểm soát: giảm khả năng tác nhân tiếp cận, ngăn hành động thành công, phát hiện bất thường, giới hạn phạm vi ảnh hưởng hoặc khôi phục dịch vụ.

Ưu tiên biện pháp xử lý nguyên nhân gốc hoặc điều kiện tạo rủi ro. Các biện pháp bù trừ như giám sát bổ sung có thể cần thiết khi chưa thể thay đổi hệ thống ngay, nhưng phải ghi rõ giới hạn và thời gian duy trì.

### Bước 4. Xây dựng các phương án

Đưa ra một hoặc nhiều phương án khả thi. Với mỗi phương án, mô tả lợi ích, chi phí, thời gian, nguồn lực, phụ thuộc, tác động đến hoạt động và rủi ro mới. Có thể so sánh phương án giữ nguyên, giảm thiểu, tránh né hoặc chia sẻ nếu phù hợp.

Không chọn biện pháp chỉ vì công nghệ mới hoặc phổ biến. Phương án cần phù hợp với tài sản, mức độ trọng yếu, năng lực vận hành và nguyên nhân của rủi ro.

### Bước 5. Đánh giá tính khả thi và ưu tiên

Đánh giá mức giảm rủi ro dự kiến, chi phí, thời gian, độ phức tạp, khả năng triển khai và sự phụ thuộc. Xem xét cả lợi ích kiểm soát và chi phí duy trì trong suốt vòng đời.

Khi nguồn lực hạn chế, ưu tiên theo mức rủi ro, mức vượt khẩu vị, nghĩa vụ bắt buộc, tính cấp thiết, khả năng giảm rủi ro và quan hệ phụ thuộc. Một hành động có thể là điều kiện tiên quyết cho nhiều hành động khác; cần lập thứ tự phù hợp.

### Bước 6. Phân công chủ sở hữu và nguồn lực

Mỗi hành động phải có một người hoặc vai trò chịu trách nhiệm chính, người phối hợp, nguồn lực và quyền quyết định. Có thể phân biệt:

- **Risk owner:** chịu trách nhiệm về việc quản lý rủi ro và theo dõi kế hoạch tổng thể.
- **Action owner:** chịu trách nhiệm hoàn thành một hành động cụ thể.
- **Control owner:** chịu trách nhiệm thiết kế, vận hành và cung cấp bằng chứng về kiểm soát.
- **Approver:** người có thẩm quyền phê duyệt nguồn lực, thay đổi hoặc chấp nhận rủi ro.

Một người có thể đảm nhiệm nhiều vai trò ở tổ chức nhỏ, nhưng trách nhiệm cần được ghi rõ. Không nên chỉ ghi tên phòng ban chung chung nếu không xác định được người chịu trách nhiệm theo dõi.

### Bước 7. Xác định mốc thời gian và tiêu chí hoàn thành

Chia kế hoạch thành các hành động có đầu ra cụ thể, ngày bắt đầu, ngày đến hạn, phụ thuộc và tiêu chí nghiệm thu. Đối với hành động dài hạn, chia thành các mốc trung gian để theo dõi tiến độ và giảm rủi ro trong thời gian chờ.

Tiêu chí hoàn thành phải mô tả được bằng chứng. Ví dụ: “MFA được bật” cần kèm báo cáo phạm vi tài khoản, danh sách ngoại lệ và kết quả kiểm tra; “đã thử nghiệm khôi phục” cần có kịch bản, thời gian thực tế, dữ liệu kiểm tra và kết luận đạt hay không đạt.

### Bước 8. Phê duyệt kế hoạch

Kế hoạch cần được phê duyệt theo cơ chế phân quyền. Người phê duyệt phải hiểu mức rủi ro hiện tại, mục tiêu, chi phí, rủi ro còn lại dự kiến, thời hạn và các ngoại lệ. Nếu kế hoạch yêu cầu thay đổi lớn hoặc chấp nhận rủi ro vượt thẩm quyền, cần chuyển cấp trước khi cam kết thực hiện.

### Bước 9. Triển khai, theo dõi và cập nhật

Theo dõi tiến độ, xử lý phụ thuộc và cập nhật bằng chứng. Khi phạm vi, chi phí, thời hạn hoặc hiệu quả dự kiến thay đổi đáng kể, risk owner cần xem xét lại kế hoạch và trình phê duyệt điều chỉnh. Nếu hành động không đạt tiêu chí, không đánh dấu hoàn thành chỉ vì đã đến ngày đến hạn.

### Bước 10. Đánh giá lại và xử lý rủi ro còn lại

Sau khi kiểm soát được triển khai và có bằng chứng, đánh giá lại khả năng xảy ra và tác động theo cùng phương pháp đã dùng trước đó. Xác định mức rủi ro còn lại, so sánh với khẩu vị và xin chấp nhận nếu cần. Nếu mức còn lại vẫn vượt ngưỡng, phải bổ sung biện pháp, thay đổi hoạt động hoặc chuyển cấp quyết định.

```mermaid
flowchart TD
    A[Xác nhận hồ sơ và mức rủi ro] --> B[Đặt mục tiêu và mức rủi ro mục tiêu]
    B --> C[Phân tích nguyên nhân và điểm kiểm soát]
    C --> D[Xây dựng, so sánh phương án]
    D --> E[Chọn biện pháp và phân công]
    E --> F[Phê duyệt kế hoạch và nguồn lực]
    F --> G[Triển khai và thu thập bằng chứng]
    G --> H[Đánh giá lại rủi ro còn lại]
    H --> I{Trong khẩu vị?}
    I -- Có --> J[Trình chấp nhận và theo dõi]
    I -- Không --> C
```

## 6. Cấu trúc của một kế hoạch treatment

Một kế hoạch thực tế thường có các nhóm thông tin sau:

| Nhóm thông tin | Nội dung cần ghi |
|---|---|
| Nhận diện | Mã rủi ro, tên, kịch bản, phạm vi và chủ sở hữu |
| Cơ sở đánh giá | Mức rủi ro hiện tại, khả năng, tác động, giả định và ngày đánh giá |
| Mục tiêu | Mức rủi ro mục tiêu, yêu cầu cần đạt và lý do lựa chọn |
| Quyết định treatment | Tránh né, giảm thiểu, chia sẻ/chuyển giao, duy trì/chấp nhận hoặc kết hợp |
| Hành động | Mô tả, đầu ra, ưu tiên, trạng thái và tiêu chí nghiệm thu |
| Trách nhiệm | Risk owner, action owner, control owner, người phối hợp và approver |
| Nguồn lực | Ngân sách, nhân sự, công cụ, nhà cung cấp và thời gian |
| Tiến độ | Ngày bắt đầu, ngày đến hạn, mốc trung gian và phụ thuộc |
| Xác minh | Bằng chứng, phương pháp kiểm thử, người xác nhận và kết quả |
| Rủi ro còn lại | Mức dự kiến, mức thực tế, giả định và quyết định chấp nhận |
| Giám sát | KRI, ngưỡng cảnh báo, tần suất báo cáo và điều kiện rà soát |
| Phê duyệt | Người phê duyệt, ngày, điều kiện, thời hạn và lịch sử thay đổi |

Không phải kế hoạch nào cũng cần nhiều trường như nhau. Với rủi ro nhỏ, một bản ghi gọn có thể đủ. Với hệ thống trọng yếu hoặc rủi ro vượt khẩu vị, cần chi tiết hơn về nguồn lực, kiểm chứng, phụ thuộc và thẩm quyền.

## 7. Ưu tiên hành động và quản lý phụ thuộc

Một rủi ro có thể cần nhiều hành động, nhưng không nhất thiết tất cả phải bắt đầu cùng lúc. Có thể ưu tiên dựa trên:

- Mức rủi ro hiện tại và mức vượt khẩu vị.
- Tác động đến dữ liệu nhạy cảm, dịch vụ trọng yếu, khách hàng và nghĩa vụ.
- Khả năng xảy ra sự kiện trong thời gian chờ xử lý.
- Mức giảm rủi ro dự kiến và độ tin cậy của biện pháp.
- Thời gian triển khai và khả năng có biện pháp tạm thời.
- Sự phụ thuộc giữa các nhóm, hệ thống, hợp đồng và nhà cung cấp.
- Chi phí triển khai và chi phí vận hành dài hạn.

Ví dụ, để cấp quyền đúng thời gian cho nhà cung cấp, tổ chức có thể cần hoàn thành trước việc chuẩn hóa danh tính, tích hợp hệ thống quản lý truy cập đặc quyền và phê duyệt quy trình. Trong thời gian chờ tích hợp, có thể yêu cầu phê duyệt thủ công từng phiên, giới hạn nguồn kết nối và rà soát log hằng ngày. Biện pháp tạm thời cần có chủ sở hữu, ngày hết hạn và điều kiện thay thế.

Nên phân biệt **hành động khẩn cấp**, **biện pháp tạm thời** và **giải pháp lâu dài**. Biện pháp tạm thời không được duy trì vô thời hạn mà không có đánh giá và phê duyệt lại.

## 8. Ước lượng hiệu quả, chi phí và tính khả thi

Khi so sánh phương án, cần xem xét cả mức giảm rủi ro và chi phí thực hiện. Chi phí có thể gồm:

- Chi phí đầu tư ban đầu: phần mềm, thiết bị, tư vấn, tích hợp và chuyển đổi.
- Chi phí vận hành: giấy phép, nhân sự, giám sát, bảo trì và đào tạo.
- Chi phí thay đổi: gián đoạn triển khai, thay đổi quy trình và hỗ trợ người dùng.
- Chi phí phụ thuộc: nhà cung cấp, nền tảng, kỹ năng hiếm hoặc hợp đồng dài hạn.
- Chi phí cơ hội: nguồn lực không thể dành cho hoạt động khác trong thời gian triển khai.

Hiệu quả có thể được mô tả bằng mức giảm khả năng xảy ra, giảm hậu quả, giảm thời gian phát hiện, rút ngắn thời gian khôi phục hoặc cải thiện khả năng đáp ứng nghĩa vụ. Nếu không có dữ liệu đủ để định lượng, hãy dùng tiêu chí định tính và ghi rõ giả định. Không nên đưa ra phần trăm giảm rủi ro chính xác nếu chưa có phương pháp và bằng chứng hỗ trợ.

Một phương án chi phí thấp nhưng không tác động đến nguyên nhân chính có thể tạo cảm giác đã xử lý trong khi rủi ro vẫn cao. Một phương án hiệu quả kỹ thuật nhưng vượt quá năng lực vận hành có thể thất bại sau triển khai. Cần đánh giá cả hiệu lực thiết kế và khả năng duy trì.

## 9. Xác minh triển khai và hiệu lực kiểm soát

Hoàn thành công việc không đồng nghĩa kiểm soát đã có hiệu lực. Cần phân biệt:

1. **Thiết kế:** kiểm soát được thiết kế để xử lý nguyên nhân hoặc hậu quả phù hợp.
2. **Triển khai:** kiểm soát đã được cấu hình, ban hành hoặc đưa vào vận hành trong phạm vi dự kiến.
3. **Vận hành:** kiểm soát được thực hiện thường xuyên, đúng quy trình và có người chịu trách nhiệm.
4. **Hiệu lực:** bằng chứng cho thấy kiểm soát đạt mục tiêu trong điều kiện thực tế.

Ví dụ, tổ chức triển khai MFA cho tài khoản quản trị. Bằng chứng triển khai có thể là cấu hình chính sách và báo cáo tài khoản được bao phủ. Bằng chứng vận hành có thể là log xác thực và báo cáo ngoại lệ. Bằng chứng hiệu lực có thể gồm kết quả kiểm tra đăng nhập, thử nghiệm quy trình khôi phục tài khoản và xác nhận không còn tài khoản đặc quyền nằm ngoài phạm vi kiểm soát.

Các loại bằng chứng phù hợp có thể gồm:

- Cấu hình hệ thống, ảnh chụp cấu hình được kiểm soát, báo cáo triển khai và danh sách tài sản.
- Log, cảnh báo, hồ sơ xử lý ngoại lệ và kết quả rà soát định kỳ.
- Kết quả kiểm thử kỹ thuật, diễn tập, khôi phục và đánh giá độc lập.
- Quy trình đã phê duyệt, tài liệu đào tạo, hồ sơ tham gia và biên bản xác nhận.
- Hợp đồng, thỏa thuận dịch vụ, báo cáo nhà cung cấp và kết quả đánh giá bên thứ ba.
- Biên bản nghiệm thu, phê duyệt thay đổi và xác nhận của control owner.

Mỗi bằng chứng nên có nguồn, ngày tạo, phạm vi, người xác nhận và nơi lưu trữ. Cần bảo vệ log và tài liệu theo mức độ nhạy cảm, đồng thời giữ dấu vết phiên bản để phục vụ kiểm toán.

## 10. Đánh giá rủi ro còn lại và quyết định chấp nhận

Sau khi hoàn thành các hành động, risk owner cần đánh giá lại kịch bản. Mức rủi ro còn lại phải dựa trên kiểm soát đã triển khai và bằng chứng về hiệu lực. Nếu một hành động còn dang dở, cần ghi rõ trạng thái và không tính toàn bộ tác dụng dự kiến của nó.

Quy trình đánh giá lại gồm:

1. Xác nhận phạm vi kiểm soát đã triển khai.
2. Kiểm tra bằng chứng thiết kế, triển khai và vận hành.
3. Đánh giá lại khả năng xảy ra và tác động theo cùng tiêu chí.
4. Ghi nhận giả định, giới hạn và độ tin cậy.
5. So sánh mức rủi ro còn lại với khẩu vị và ngưỡng chấp nhận.
6. Trình người có thẩm quyền chấp nhận, yêu cầu xử lý thêm hoặc thay đổi hoạt động.

Quyết định chấp nhận rủi ro cần có tối thiểu:

- Mã và mô tả rủi ro còn lại.
- Mức rủi ro và căn cứ đánh giá.
- Lý do chấp nhận và lợi ích hoặc ràng buộc liên quan.
- Người phê duyệt đúng thẩm quyền.
- Thời hạn chấp nhận hoặc ngày xem xét lại.
- Điều kiện giám sát, KRI và ngưỡng phải báo cáo.
- Hành động bổ sung nếu điều kiện thay đổi hoặc rủi ro tăng.

Chấp nhận rủi ro không có nghĩa rủi ro đã biến mất. Nếu rủi ro vượt khẩu vị hoặc vi phạm nghĩa vụ bắt buộc, không thể dùng một quyết định nội bộ để bỏ qua nghĩa vụ đó. Cần chuyển cấp, thay đổi hoạt động hoặc áp dụng biện pháp phù hợp.

## 11. Ví dụ thực tế: xử lý rủi ro tài khoản quản trị của nhà cung cấp

### 11.1. Bối cảnh và đánh giá ban đầu

Một tổ chức thuê nhà cung cấp phần mềm hỗ trợ hệ thống xử lý đơn hàng. Nhà cung cấp sử dụng tài khoản hỗ trợ từ xa có quyền truy cập máy chủ production. Tài khoản có MFA nhưng được bật thường trực; quyền truy cập chưa tự động hết hạn sau phiên; log được lưu nhưng chưa có quy trình rà soát ngoài giờ.

Kịch bản rủi ro: nếu thông tin xác thực của nhà cung cấp bị lộ hoặc bị sử dụng sai mục đích, người không có thẩm quyền có thể đăng nhập, thay đổi cấu hình hoặc làm gián đoạn hệ thống xử lý đơn hàng.

Đánh giá hiện tại được nhóm xếp ở mức **Cao** theo ma trận nội bộ. Mức này là dữ liệu minh họa cho bài học; tổ chức thực tế cần dùng thang đo, bằng chứng và khẩu vị đã phê duyệt.

### 11.2. Mục tiêu và phương án treatment

Mục tiêu là giảm khả năng truy cập trái phép và giới hạn thời gian cũng như phạm vi ảnh hưởng nếu tài khoản bị lạm dụng. Nhóm xem xét ba phương án:

| Phương án | Nội dung | Nhận xét |
|---|---|---|
| A | Giữ tài khoản thường trực, tăng giám sát log | Triển khai nhanh nhưng vẫn để quyền truy cập tồn tại ngoài nhu cầu |
| B | Cấp quyền đúng thời gian, phê duyệt từng phiên, MFA và giới hạn nguồn kết nối | Xử lý trực tiếp thời gian và phạm vi truy cập; cần tích hợp và thay đổi quy trình |
| C | Chấm dứt truy cập từ xa của nhà cung cấp và chuyển sang hỗ trợ tại chỗ | Giảm một đường truy cập nhưng tăng thời gian, chi phí và có thể làm chậm khắc phục |

Nhóm chọn phương án B làm giải pháp chính, đồng thời dùng giám sát tăng cường làm biện pháp chuyển tiếp. Phương án C được giữ làm lựa chọn nếu nhà cung cấp không đáp ứng điều kiện kiểm soát hoặc rủi ro vẫn vượt khẩu vị.

### 11.3. Kế hoạch hành động minh họa

| ID | Hành động | Chủ sở hữu | Thời hạn | Tiêu chí hoàn thành và bằng chứng |
|---|---|---|---|---|
| A1 | Rà soát danh sách tài khoản, quyền và phạm vi máy chủ mà nhà cung cấp được truy cập | Chủ sở hữu hệ thống | Tuần 1 | Danh sách tài khoản và ma trận quyền được xác nhận; ngoại lệ có phê duyệt |
| A2 | Yêu cầu phê duyệt từng phiên và cấp quyền đúng thời gian | Nhóm quản trị truy cập đặc quyền | Tuần 3 | Phiên không được phê duyệt bị từ chối; quyền tự hết hạn; log cấp và thu hồi quyền được lưu |
| A3 | Giới hạn nguồn kết nối và bắt buộc MFA cho toàn bộ tài khoản hỗ trợ | Nhóm hạ tầng và IAM | Tuần 3 | Báo cáo bao phủ MFA, quy tắc truy cập và kết quả kiểm tra từ nguồn không được phép |
| A4 | Thiết lập cảnh báo đăng nhập ngoài lịch và rà soát log | Trung tâm giám sát an toàn thông tin | Tuần 4 | Cảnh báo được thử nghiệm; có người trực, quy trình xử lý và hồ sơ kiểm thử |
| A5 | Diễn tập thu hồi quyền và xử lý tài khoản nhà cung cấp bị nghi ngờ xâm nhập | Chủ sở hữu hệ thống và nhà cung cấp | Tuần 5 | Biên bản diễn tập, thời gian thu hồi, kết quả kiểm tra và điểm cần cải thiện |

Các mốc tuần chỉ mang tính minh họa. Kế hoạch thực tế phải xác định ngày cụ thể, người được giao, nguồn lực và phụ thuộc. Trong thời gian chờ A2 hoàn thành, tổ chức có thể yêu cầu phê duyệt thủ công từng phiên, giới hạn thời gian truy cập và rà soát log sau mỗi phiên.

### 11.4. Xác minh và chấp nhận rủi ro còn lại

Sau triển khai, nhóm kiểm tra rằng tất cả tài khoản hỗ trợ nằm trong phạm vi MFA; quyền được cấp theo từng yêu cầu và tự thu hồi; kết nối từ nguồn không được phép bị chặn; cảnh báo ngoài lịch được chuyển đến người trực; diễn tập thu hồi quyền đạt thời gian mục tiêu.

Giả sử kết quả đánh giá lại cho thấy khả năng giảm từ Cao xuống Thấp, tác động vẫn Cao vì một phiên truy cập thành công vẫn có thể ảnh hưởng hệ thống production. Mức rủi ro còn lại được ma trận xếp Trung bình. Risk owner cần trình người có thẩm quyền xem xét mức này so với khẩu vị, ghi quyết định chấp nhận có điều kiện và tiếp tục theo dõi KRI. Nếu diễn tập thất bại hoặc phát hiện tài khoản ngoài phạm vi, cần mở lại kế hoạch và đánh giá lại.

## 12. Theo dõi tiến độ và hiệu quả kế hoạch

Kế hoạch cần được theo dõi cả tiến độ lẫn kết quả kiểm soát. Một hành động đúng hạn nhưng không đạt hiệu quả vẫn là vấn đề cần xử lý.

Các chỉ số theo dõi có thể gồm:

- Tỷ lệ hành động hoàn thành đúng hạn.
- Số hành động quá hạn và số ngày quá hạn.
- Tỷ lệ hành động có bằng chứng nghiệm thu đầy đủ.
- Tỷ lệ kiểm soát trọng yếu đã được kiểm thử.
- Số ngoại lệ đang mở và thời gian tồn tại.
- Số rủi ro còn lại vượt khẩu vị.
- Mức thay đổi của KRI liên quan đến kịch bản.
- Số hành động phải làm lại do không đạt tiêu chí.

Không nên chỉ báo cáo tỷ lệ hoàn thành. Báo cáo cần nêu hành động nào chưa đạt, nguyên nhân, ảnh hưởng đến mức rủi ro, quyết định cần hỗ trợ và ngày cập nhật tiếp theo.

### 12.1. Trạng thái hành động

Có thể chuẩn hóa trạng thái để các nhóm báo cáo nhất quán:

| Trạng thái | Ý nghĩa |
|---|---|
| Planned | Đã xác định nhưng chưa bắt đầu |
| In progress | Đang triển khai |
| Blocked | Bị chặn bởi phụ thuộc hoặc quyết định chưa có |
| Implemented | Đã triển khai, đang chờ kiểm tra hoặc nghiệm thu |
| Verified | Đã kiểm tra và có bằng chứng đạt tiêu chí |
| Deferred | Được hoãn theo quyết định có thẩm quyền, có lý do và ngày xem xét lại |
| Cancelled | Đã hủy theo quyết định được ghi nhận; cần đánh giá ảnh hưởng đến rủi ro |

Chỉ dùng trạng thái **Verified** khi tiêu chí hoàn thành đã được kiểm tra. Nếu hành động bị hoãn hoặc hủy, phải xem xét tác động đến mức rủi ro và cập nhật kế hoạch.

## 13. Quản lý thay đổi, ngoại lệ và hành động quá hạn

Kế hoạch treatment có thể thay đổi khi ngân sách bị cắt, nhà cung cấp chậm tiến độ, kiến trúc thay đổi hoặc biện pháp không đạt kết quả. Mọi thay đổi trọng yếu cần được ghi lại cùng lý do, tác động, người đề xuất và người phê duyệt.

Khi hành động quá hạn:

1. Xác định nguyên nhân và thời gian chậm.
2. Đánh giá liệu rủi ro hiện tại có tăng trong thời gian chờ hay không.
3. Xác định biện pháp tạm thời và thời hạn áp dụng.
4. Cập nhật người phụ trách, nguồn lực và mốc hoàn thành mới.
5. Chuyển cấp nếu mức rủi ro vượt ngưỡng hoặc thay đổi vượt thẩm quyền.

Ngoại lệ cần có phạm vi, lý do, biện pháp bù trừ, người phê duyệt, ngày hết hạn và điều kiện đóng. Không nên để ngoại lệ không thời hạn hoặc tự động gia hạn mà không đánh giá lại.

## 14. Mẫu kế hoạch treatment

Ví dụ YAML dưới đây mô tả một kế hoạch ở mức đủ chi tiết để theo dõi. Các giá trị minh họa cần được thay bằng thông tin và quyết định thực tế.

```yaml
treatment_plan_id: RTP-EXAMPLE-01
risk_id: RSK-THIRD-PARTY-ACCESS-01
title: Giảm rủi ro truy cập trái phép qua tài khoản nhà cung cấp
scope:
  - Tài khoản hỗ trợ từ xa
  - Máy chủ production xử lý đơn hàng
current_risk:
  likelihood: Cao
  impact: Cao
  overall: Cao
treatment_objective: >-
  Giới hạn truy cập hỗ trợ theo từng phiên được phê duyệt, xác thực mạnh,
  thu hồi quyền tự động và phát hiện đăng nhập ngoài lịch.
target_residual_risk:
  overall: Trung bình
  rationale: Mục tiêu nằm trong ngưỡng cần risk owner và cấp có thẩm quyền xem xét
treatment_decision: Reduce
actions:
  - action_id: A1
    description: Rà soát tài khoản, quyền và phạm vi máy chủ
    owner: Chủ sở hữu hệ thống
    status: Planned
    due_date: 2026-12-10
    deliverables:
      - Danh sách tài khoản được xác nhận
      - Ma trận quyền và hồ sơ ngoại lệ
    acceptance_criteria:
      - Tất cả tài khoản hỗ trợ có chủ sở hữu
      - Quyền truy cập được giới hạn theo nhu cầu
    evidence:
      - Báo cáo rà soát quyền
      - Biên bản xác nhận của chủ sở hữu
  - action_id: A2
    description: Cấp quyền đúng thời gian và phê duyệt từng phiên
    owner: Nhóm quản trị truy cập đặc quyền
    status: Planned
    due_date: 2026-12-24
    dependencies:
      - A1
    acceptance_criteria:
      - Phiên không có phê duyệt bị từ chối
      - Quyền tự hết hạn sau phiên
    evidence:
      - Cấu hình hệ thống
      - Log cấp và thu hồi quyền
  - action_id: A3
    description: Cảnh báo đăng nhập ngoài lịch và kiểm thử quy trình trực
    owner: Nhóm giám sát an toàn thông tin
    status: Planned
    due_date: 2026-12-31
    acceptance_criteria:
      - Cảnh báo thử nghiệm được chuyển đến người trực
      - Có hồ sơ xử lý và thời gian phản hồi
    evidence:
      - Kết quả kiểm thử cảnh báo
      - Biên bản diễn tập
risk_owner: Chủ sở hữu dịch vụ xử lý đơn hàng
approver: Cấp quản lý có thẩm quyền theo khẩu vị rủi ro
resources:
  budget: Chờ xác nhận
  teams:
    - Chủ sở hữu hệ thống
    - Quản trị truy cập đặc quyền
    - Giám sát an toàn thông tin
milestones:
  - Rà soát quyền hoàn tất
  - Quyền đúng thời gian được triển khai
  - Cảnh báo và diễn tập được xác minh
residual_risk_assessment:
  status: Pending
  likelihood: Chưa đánh giá lại
  impact: Chưa đánh giá lại
  approval: Chưa phê duyệt
monitoring:
  indicators:
    - Số phiên truy cập ngoài lịch
    - Tỷ lệ tài khoản hỗ trợ có quyền đúng thời gian
    - Thời gian thu hồi quyền khi có sự cố
  review_trigger:
    - Phát hiện đăng nhập trái phép
    - Hành động trọng yếu quá hạn
    - Thay đổi phạm vi truy cập của nhà cung cấp
last_updated: 2026-12-03
```

Ngày và trạng thái trong ví dụ chỉ nhằm minh họa cấu trúc. Không sao chép chúng vào hồ sơ thực tế nếu chưa được xác nhận. Các ngày đến hạn cần phù hợp với lịch dự án và năng lực nguồn lực; mức rủi ro mục tiêu cần được người có thẩm quyền xác nhận.

## 15. Vai trò và trách nhiệm trong governance

Kế hoạch treatment cần phù hợp với cơ chế quản trị của tổ chức:

- **Hội đồng quản trị hoặc cơ quan giám sát tương đương:** giám sát rủi ro trọng yếu, khẩu vị rủi ro và các trường hợp cần quyết định ở cấp cao.
- **Ban điều hành:** phê duyệt định hướng, nguồn lực và xử lý xung đột ưu tiên giữa các đơn vị.
- **Risk owner:** chịu trách nhiệm tổng thể về rủi ro, kế hoạch, báo cáo và đánh giá rủi ro còn lại.
- **Action owner:** thực hiện hành động được giao, cập nhật tiến độ và cung cấp đầu ra.
- **Control owner:** vận hành kiểm soát sau triển khai, theo dõi hiệu lực và lưu bằng chứng.
- **Nhóm an toàn thông tin:** tư vấn biện pháp, yêu cầu kỹ thuật, kiểm thử và giám sát.
- **Quản trị rủi ro:** hướng dẫn phương pháp, kiểm tra tính nhất quán và tổng hợp danh mục kế hoạch.
- **Pháp chế, tuân thủ và mua sắm:** hỗ trợ nghĩa vụ, điều khoản hợp đồng và quản lý nhà cung cấp khi cần.
- **Kiểm toán nội bộ:** đánh giá độc lập quy trình và bằng chứng theo phạm vi được giao.

Risk owner có trách nhiệm theo dõi việc xử lý nhưng không nhất thiết tự triển khai mọi biện pháp. Cần bảo đảm người phê duyệt có thẩm quyền tương ứng với mức rủi ro, ngân sách và tác động của quyết định.

## 16. Sai lầm thường gặp khi lập kế hoạch treatment

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ ghi “tăng cường bảo mật” | Không thể giao việc hoặc xác minh kết quả | Viết hành động, đầu ra và tiêu chí nghiệm thu cụ thể |
| Chọn công cụ trước khi hiểu kịch bản | Biện pháp không xử lý nguyên nhân chính | Liên kết từng hành động với bước trong kịch bản |
| Không đặt mức rủi ro mục tiêu | Không biết khi nào xử lý là đủ | Đối chiếu khẩu vị và quy định rõ tiêu chí chấp nhận |
| Không chỉ định action owner | Công việc bị bỏ trống hoặc đùn đẩy | Giao một đầu mối chịu trách nhiệm cho mỗi hành động |
| Thiếu ngân sách và nguồn lực | Kế hoạch không khả thi hoặc liên tục trễ | Ước lượng nguồn lực và phê duyệt trước khi cam kết |
| Không quản lý phụ thuộc | Hành động sau bị chậm do điều kiện tiên quyết chưa hoàn tất | Ghi phụ thuộc, mốc trung gian và biện pháp tạm thời |
| Coi triển khai là hiệu lực | Rủi ro bị đánh giá thấp dù kiểm soát không hoạt động | Xác minh thiết kế, triển khai, vận hành và hiệu lực |
| Hạ mức rủi ro khi hành động chưa hoàn tất | Mức rủi ro còn lại không phản ánh thực tế | Chỉ đánh giá lại dựa trên kiểm soát đã có bằng chứng |
| Chấp nhận rủi ro không đúng thẩm quyền | Quyết định không hợp lệ trong cơ chế quản trị | Xác định cấp phê duyệt và lưu dấu vết quyết định |
| Không đặt thời hạn cho ngoại lệ | Biện pháp tạm thời trở thành trạng thái kéo dài | Ghi ngày hết hạn, điều kiện đóng và lịch rà soát |
| Chỉ báo cáo tỷ lệ hoàn thành | Che khuất hành động không hiệu quả | Theo dõi đầu ra, bằng chứng, mức rủi ro và KRI |

## 17. Bài tập thực hành

Một công ty cung cấp dịch vụ đặt lịch trực tuyến lưu thông tin liên hệ và lịch hẹn của khách hàng. Đánh giá rủi ro cho thấy nguy cơ truy cập trái phép API ở mức Cao vì một số điểm cuối chưa giới hạn tốc độ, log bất thường chưa được xử lý ngoài giờ và tài khoản dịch vụ có quyền đọc dữ liệu rộng. Ban điều hành yêu cầu lập kế hoạch treatment trong quý tiếp theo.

Hãy xây dựng kế hoạch với các yêu cầu:

1. Viết mục tiêu treatment và mức rủi ro mục tiêu, giải thích căn cứ.
2. Đề xuất ít nhất ba hành động xử lý có liên hệ với nguyên nhân và hậu quả.
3. Xác định risk owner, action owner và control owner.
4. Sắp xếp thứ tự, phụ thuộc và biện pháp tạm thời trong thời gian chờ.
5. Đưa ra tiêu chí nghiệm thu và bằng chứng cho từng hành động.
6. Đề xuất chỉ số theo dõi và điều kiện chuyển cấp.
7. Mô tả cách đánh giá rủi ro còn lại và xin phê duyệt chấp nhận.

**Gợi ý phân tích:** Mục tiêu có thể là giảm khả năng truy cập trái phép và giới hạn phạm vi dữ liệu mà tài khoản dịch vụ có thể đọc. Hành động gồm giới hạn tốc độ và xác thực tại API gateway; rà soát, thu hẹp quyền tài khoản dịch vụ theo nguyên tắc quyền tối thiểu; thiết lập cảnh báo và người trực xử lý ngoài giờ; kiểm thử các điểm cuối và diễn tập thu hồi thông tin xác thực. Cần có biện pháp tạm thời như chặn các điểm cuối không cần thiết, rà soát log hằng ngày và giới hạn quyền đọc trong khi chờ triển khai đầy đủ. Bằng chứng gồm cấu hình gateway, ma trận quyền, log, kết quả kiểm thử, hồ sơ cảnh báo và biên bản nghiệm thu. Risk owner là chủ sở hữu dịch vụ; các action owner có thể thuộc nhóm API, IAM và SOC. Sau triển khai, đánh giá lại likelihood và impact, xem xét phạm vi dữ liệu vẫn có thể bị truy cập, đối chiếu khẩu vị và trình cấp có thẩm quyền quyết định.

## 18. Checklist trước khi đóng kế hoạch

- [ ] Kịch bản, phạm vi và mức rủi ro hiện tại đã được xác nhận.
- [ ] Mục tiêu treatment và mức rủi ro mục tiêu phù hợp với khẩu vị.
- [ ] Lựa chọn xử lý có căn cứ và giải thích được.
- [ ] Mỗi hành động có đầu ra, owner, thời hạn và nguồn lực.
- [ ] Phụ thuộc, mốc trung gian và biện pháp tạm thời được ghi rõ.
- [ ] Tiêu chí nghiệm thu và bằng chứng có thể kiểm tra.
- [ ] Kế hoạch được phê duyệt đúng thẩm quyền.
- [ ] Trạng thái hành động phản ánh đúng tiến độ và kết quả xác minh.
- [ ] Rủi ro được đánh giá lại sau khi kiểm soát vận hành.
- [ ] Rủi ro còn lại được so sánh với khẩu vị và được chấp nhận đúng thẩm quyền nếu cần.
- [ ] KRI, lịch rà soát, ngoại lệ và điều kiện mở lại kế hoạch đã được xác định.
- [ ] Hồ sơ quyết định và bằng chứng được lưu giữ, bảo vệ và truy xuất được.

## 19. Kết luận

Kế hoạch treatment chuyển kết quả đánh giá rủi ro thành các quyết định và hành động có người chịu trách nhiệm, nguồn lực, thời hạn và tiêu chí xác minh. Kế hoạch cần bắt đầu từ kịch bản và khẩu vị rủi ro, lựa chọn biện pháp phù hợp với nguyên nhân và hậu quả, quản lý phụ thuộc, kiểm tra hiệu lực kiểm soát và đánh giá rủi ro còn lại. Khi quyết định được phê duyệt đúng thẩm quyền, hành động có bằng chứng và chỉ số được theo dõi, tổ chức có thể chứng minh rủi ro được quản lý có hệ thống và giải trình được trước lãnh đạo, khách hàng hoặc kiểm toán.
