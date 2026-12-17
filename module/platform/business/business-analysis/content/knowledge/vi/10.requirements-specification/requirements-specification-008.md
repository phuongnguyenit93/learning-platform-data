# Viết BRD từ vấn đề, mục tiêu, phạm vi và thước đo thành công

Một nhóm có thể thống nhất sẽ “xây công cụ duyệt phiếu” nhưng vẫn chưa rõ vấn đề nào cần giải quyết, điều gì thuộc phạm vi hoặc thế nào là thành công. Khi thiếu căn cứ chung, danh sách chức năng dễ mở rộng theo từng ý kiến, trong khi kết quả ban đầu không được theo dõi.

BRD, viết tắt của Business Requirements Document, là tài liệu mô tả nhu cầu và yêu cầu nghiệp vụ của một thay đổi theo cách tổ chức sử dụng. Một BRD hữu ích giúp người đọc hiểu **vì sao thay đổi, cần đạt điều gì, thay đổi đến đâu và bằng chứng nào dùng để đánh giá**. Nó tạo căn cứ cho quyết định cùng các đặc tả tiếp theo; không cần trở thành nơi chứa mọi thiết kế kỹ thuật.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Xây mạch BRD từ vấn đề có bằng chứng đến mục tiêu và phạm vi.
- Viết yêu cầu nghiệp vụ cùng quy tắc, ràng buộc và giả định đúng cấp.
- Định nghĩa thước đo có mức nền, mẫu số, nguồn và trách nhiệm.
- Tách mục tiêu đề xuất, quyết định đã xác nhận và câu hỏi còn mở.
- Rà BRD bằng kịch bản nghiệp vụ để tìm thiếu sót và mâu thuẫn trước khi dùng làm căn cứ thực hiện.

## 1. BRD phục vụ những quyết định nào?

| Quyết định hoặc câu hỏi | BRD cần giúp người đọc hiểu |
|---|---|
| Có đáng tiếp tục đầu tư vào thay đổi không? | Vấn đề/cơ hội, bên bị ảnh hưởng, bằng chứng và giá trị kỳ vọng. |
| Những gì được đưa vào phạm vi? | Quy trình, đơn vị, loại giao dịch, giới hạn cùng phụ thuộc. |
| Kết quả và điều kiện nào phải giữ? | Mục tiêu, yêu cầu nghiệp vụ, quy tắc và ràng buộc. |
| Các đặc tả tiếp theo phải xuất phát từ đâu? | Nguồn, mã yêu cầu, liên kết mục tiêu, giả định cùng quyết định. |
| Khi nào đánh giá thay đổi có ích? | Định nghĩa chỉ số, kỳ đo, trách nhiệm và cách xử lý giới hạn dữ liệu. |
| Điều gì chưa đủ để cam kết? | Câu hỏi mở, rủi ro, bằng chứng cần bổ sung và quyền quyết định. |

Tên gọi và cấu trúc BRD khác nhau giữa các tổ chức. Một nhóm có thể dùng tài liệu ngắn có liên kết; nhóm khác cần mẫu theo cơ chế quản trị hiện có. Không có một số trang hoặc bộ mục cố định làm mọi tài liệu trở thành BRD tốt.

Cần kiểm tra mẫu, thẩm quyền và quy trình thực sự áp dụng, thay vì tự thêm một vòng phê duyệt chỉ vì tài liệu có tên BRD. Người viết hỗ trợ quyết định; quyền xác nhận mục tiêu, chính sách, ngân sách hoặc phát hành vẫn theo phân công.

### BRD không thay mọi loại tài liệu

BRD thường giải thích nhu cầu, phạm vi và điều kiện nghiệp vụ. Đặc tả chức năng, dữ liệu, quy trình, giao tiếp hoặc chất lượng giải pháp có thể nằm trong tài liệu liên kết. Một số tổ chức gộp các nội dung; khi đó vẫn cần nhận diện rõ cấp và nguồn.

Viết “cần kiểm soát đầu vào trước khi phân cấp” là yêu cầu nghiệp vụ. Quyết định bảng dữ liệu hoặc thành phần kỹ thuật nào thực thi thuộc phân tích/thiết kế tiếp theo, trừ khi có ràng buộc thật được xác nhận. Không biến sở thích công nghệ thành điều kiện bắt buộc trong BRD mà thiếu lý do.

## 2. Mạch lập luận cần đi xuyên tài liệu

```mermaid
flowchart LR
    A[Vấn đề hoặc cơ hội có bằng chứng] --> B[Mục tiêu nghiệp vụ]
    B --> C[Phạm vi thay đổi]
    C --> D[Yêu cầu và quy tắc]
    D --> E[Phương án và điều kiện thực hiện]
    E --> F[Đo kết quả sau sử dụng]
    F --> G[Đánh giá giá trị, điều chỉnh]
    G --> B
```

Mỗi phần cần giúp giải thích phần tiếp theo. Nếu mục tiêu là giảm chờ nhưng bằng chứng chỉ nói nhãn trạng thái khó hiểu, cần làm rõ cơ chế liên hệ và khoảng trống. Nếu yêu cầu không có nguồn hoặc mục tiêu, cần tìm lý do trước khi đưa vào phạm vi.

Một sáng kiến có thể hỗ trợ nhiều mục tiêu, một yêu cầu có thể phục vụ nhiều phần. Không cần ép thành cây một cha. Cần tránh sao chép quy tắc thành nhiều bản mâu thuẫn và tránh cộng trùng lợi ích của các yêu cầu cùng tác động một kết quả.

## 3. Viết vấn đề bằng hiện tượng và bằng chứng

Một phát biểu vấn đề cần nêu:

```text
Trong [phạm vi và kỳ],
[đối tượng/hoạt động] đang có [sai lệch hoặc khó khăn quan sát được],
so với [quy tắc/kỳ vọng có căn cứ],
được hỗ trợ bởi [nguồn, cách chọn và mức độ].
Điều này đã gây [tác động có bằng chứng]
hoặc tạo [rủi ro cần kiểm chứng].
Nguyên nhân [đã biết trong phạm vi/chưa được xác minh].
```

“Không có hệ thống hiện đại” là cách nhìn gắn sẵn phương án, chưa chứng minh vấn đề. “Phiếu phân sai cấp tại ngưỡng” cụ thể hơn và cho phép so nhiều hướng xử lý: làm rõ quy tắc, sửa cấu hình, hướng dẫn hoặc thay đổi công cụ.

Tách biểu hiện khỏi nguyên nhân. Nhật ký cho thấy phiếu sai cấp không tự chứng minh người dùng thiếu cẩn thận. Có thể hướng dẫn, cấu hình hoặc dữ liệu cần kiểm tra. BRD phải giữ mức chắc chắn theo bằng chứng, không dùng sự tự tin của người viết thay cho khảo sát.

Nếu dữ liệu chưa đủ, nêu tín hiệu cùng kế hoạch xác minh. Không bịa số liệu cho phần mức nền chỉ để tài liệu trông hoàn chỉnh.

## 4. Viết mục tiêu và thước đo cùng nhau

Một mục tiêu đánh giá được cần đối tượng, phạm vi, mức nền hoặc cách lấy mức nền, mức mong muốn, kỳ, phương pháp cùng trách nhiệm phù hợp. Mức chưa được chấp thuận phải ghi là đề xuất.

| Thành phần | Câu hỏi |
|---|---|
| Kết quả | Hoạt động nào cần cải thiện, đối với ai? |
| Mức nền | Hiện ở đâu, đo từ nguồn nào và phạm vi có đại diện không? |
| Mức mong muốn | Cải thiện đến đâu, có căn cứ khả thi nào? |
| Thời gian | Đo trong kỳ nào sau khi thay đổi đã được áp dụng? |
| Điều kiện bảo vệ | Điều gì không được xấu đi hoặc bị bỏ qua để đạt chỉ số? |
| Trách nhiệm | Ai xác nhận mục tiêu, ai cung cấp dữ liệu, ai theo dõi và quyết định điều chỉnh? |

“Triển khai biểu mẫu mới” là đầu ra. “Giảm phiếu bị chuyển sai” là kết quả cần đo. Một BRD có thể cần cả mốc bàn giao cùng mục tiêu kết quả, nhưng không được dùng hoàn thành đầu ra làm bằng chứng giá trị đã đạt.

Cũng cần phân biệt thời gian phản hồi phần mềm với thời gian chờ người duyệt. Một thao tác trả kết quả nhanh chưa tự tăng năng lực xử lý hàng chờ.

## 5. Xác định phạm vi bằng nhiều chiều

Không chỉ liệt kê tên tính năng. Phạm vi có thể bao gồm:

- Đơn vị, vai trò và nhóm chịu tác động.
- Điểm bắt đầu/kết thúc quy trình và loại giao dịch.
- Hành vi, quy tắc, dữ liệu và kênh liên quan.
- Hướng dẫn, trách nhiệm vận hành và khả năng đo.
- Phụ thuộc vào đơn vị, hệ thống hoặc nguồn bên ngoài.

Bảng trong/ngoài phạm vi hữu ích khi đi kèm lý do và tác động. Một công đoạn ngoài phạm vi vẫn có thể cần đầu vào hoặc chịu ảnh hưởng; cần làm rõ điểm bàn giao. “Ngoài phạm vi” không có nghĩa được bỏ qua một phụ thuộc khiến luồng mới không hoạt động đúng.

Không chọn một phần rời như phân cấp theo tiền rồi bỏ kiểm tra chứng từ nếu phạm vi sử dụng vẫn chịu quy tắc đó. Có thể thu hẹp đơn vị hoặc loại phiếu; mọi giao dịch trong phần phát hành vẫn phải đáp ứng điều kiện áp dụng.

### Giả định và ràng buộc

Ràng buộc đã có căn cứ là giới hạn phải giữ. Giả định là điều tạm tin nhưng chưa đủ bằng chứng. Không viết “giả định mọi người nhập đúng” để tránh yêu cầu kiểm tra đầu vào.

Với mỗi giả định quan trọng, ghi quyết định phụ thuộc, bằng chứng có thể bác bỏ, người kiểm tra và mốc cần biết. Nếu sai, cập nhật phạm vi, phương án hoặc mục tiêu qua đúng cơ chế.

## 6. Viết yêu cầu nghiệp vụ đúng cấp

Một yêu cầu nghiệp vụ nên diễn đạt khả năng hoặc điều kiện tổ chức cần đạt, có nguồn, phạm vi và cách biết nó được đáp ứng. Sau đó liên kết yêu cầu giải pháp, quy trình, dữ liệu cùng tiêu chí cụ thể.

| Mã minh họa | Yêu cầu nghiệp vụ | Căn cứ/cách đối chiếu |
|---|---|---|
| BR-01 | Kiểm soát điều kiện đầu vào trước khi đưa phiếu vào hàng duyệt. | Quy tắc tiền, chứng từ; ca không đủ điều kiện không có phân công. |
| BR-02 | Phiếu đủ điều kiện được phân đến đúng thẩm quyền. | Ngưỡng đã xác nhận, lần phân đầu và ví dụ biên. |
| BR-03 | Có dữ liệu và trách nhiệm theo dõi chờ, sai cấp cùng các sai lệch đầu vào. | Định nghĩa chỉ số, nguồn, chất lượng, người theo dõi và kỳ xem lại. |
| BR-04 | Người dùng và đơn vị vận hành được chuẩn bị để thực hiện phần thay đổi trong phạm vi. | Hướng dẫn, vai trò, đầu mối hỗ trợ và điều kiện sẵn sàng được chốt. |

BR-04 là yêu cầu dẫn xuất cho khả năng áp dụng, không tự cho biết cần đào tạo bao nhiêu buổi hoặc cấp quyền gì. Những chi tiết cần được phân tích theo bối cảnh.

Tránh viết yêu cầu bằng “tốt”, “đầy đủ”, “thuận tiện” mà không có ý nghĩa đối chiếu. Cũng không cần chép tất cả ca kiểm thử vào phần chính; có thể giữ liên kết đến bảng ví dụ, quy tắc hoặc tiêu chí để người đọc đi sâu khi cần.

## 7. Bản BRD rút gọn: cải tiến duyệt phiếu tại đơn vị A

Toàn bộ bối cảnh và dữ liệu phần này là **giả lập để học**. Các giả định về đơn vị, kỳ thử và số liệu được nêu để người học có thể tự phân tích. Mức mục tiêu là đề xuất, chưa phải cam kết của một tổ chức thật.

### 7.1. Thông tin, trạng thái và mục đích

```text
Mã tài liệu: BRD-PHIEU-01
Trạng thái: bản đề xuất để rà soát.
Phạm vi đề xuất: luồng tiếp nhận và phân cấp phiếu ở đơn vị A.
Mục đích: làm rõ vấn đề, yêu cầu và cách đo để xem xét một đợt thử nghiệm.
Nguồn quy tắc: dữ kiện giả lập của mô-đun.
Mục tiêu số, cách triển khai, ngân sách và lịch phát hành: cần xác nhận riêng.
```

Tài liệu cần phiên bản, người phụ trách và nguồn quyết định theo cách quản trị khi dùng thật. Không điền một người “đã duyệt” khi chưa có xác nhận thực tế.

### 7.2. Vấn đề và mức nền của mẫu

Trong mẫu D1 có bốn phiếu đủ điều kiện, mỗi phiếu đã được phân lần đầu và bắt đầu xem xét. Số tiền, chứng từ, cấp phân đầu và hai mốc thời gian đã được đối chiếu trong dữ liệu bài:

| Phiếu | Số tiền (đồng) | Chứng từ | Cấp phân đầu | Thời gian chờ (phút) |
|---|---:|---|---|---:|
| B01 | 19.999.999 | Đủ | Trưởng bộ phận | 60 |
| B02 | 20.000.000 | Đủ | Trưởng bộ phận | 120 |
| B03 | 25.000.000 | Đủ | Giám đốc | 180 |
| B04 | 1 | Đủ | Trưởng bộ phận | 240 |

Ngoài ra có hai phiếu độc lập chưa đủ điều kiện vẫn được tạo phân công: B05 số tiền 25 triệu, thiếu chứng từ; B06 số tiền 0, đủ chứng từ. Chưa có dữ liệu về phần chờ của hai phiếu này, các phiếu ngoài mẫu hoặc nguyên nhân của các khoảng chờ.

Mức nền của nhóm bốn phiếu đủ điều kiện là 150 phút chờ trung bình, một phiếu sai cấp tương ứng 25%. B05, B06 là hai lỗi kiểm soát đầu vào báo riêng. Mẫu nhỏ được dùng minh họa, chưa đại diện toàn bộ đơn vị hoặc tổ chức.

Phát biểu vấn đề: trong mẫu có phiếu đủ điều kiện phân sai tại đúng ngưỡng và có phiếu chưa đủ điều kiện vẫn vào hàng duyệt. Có các khoảng chờ cần điều tra; chưa có bằng chứng phân tách nguyên nhân hoặc toàn bộ thời gian do phân sai.

### 7.3. Căn cứ nghiệp vụ bắt buộc

Số tiền tính bằng đồng Việt Nam:

1. Trước tiên số tiền phải là **số nguyên dương**.
2. Nếu hợp lệ nhưng phiếu thiếu chứng từ, trả lại bổ sung **trước khi chọn cấp duyệt**.
3. Hợp lệ, đủ chứng từ, **dưới 20.000.000 đồng**: trưởng bộ phận duyệt.
4. Hợp lệ, đủ chứng từ, **từ 20.000.000 đồng**: giám đốc duyệt.
5. Đo thời gian chờ và tỷ lệ sai cấp.

0, số âm và số có phần lẻ không hợp lệ; không tự làm tròn hoặc đổi giá trị để cho qua. Phiếu 25 triệu thiếu chứng từ chưa được phân giám đốc. Phiếu đúng 20 triệu đủ chứng từ phải đến giám đốc. Phân công không tự chấp thuận khoản chi.

### 7.4. Mục tiêu đề xuất và điều kiện bảo vệ

- Trong bốn tuần vận hành thử ở phạm vi A đã được xác nhận, hướng đến thời gian chờ trung bình không quá 60 phút, đo theo định nghĩa dưới đây.
- Hướng đến tỷ lệ sai cấp 0% trong nhóm đo, luôn báo số phiếu; không coi không có lỗi trong mẫu nhỏ là bảo đảm không có lỗi về sau.
- Giữ việc kiểm tra tiền và chứng từ trước phân cấp; mọi phiếu chưa đủ điều kiện lọt vào hàng duyệt phải được báo riêng.
- Theo dõi công sức chuẩn bị/bổ sung và vận hành phù hợp để không chuyển khó khăn sang nhóm khác mà không nhìn thấy.

Các mục tiêu số cần được chủ mục tiêu xem xét cùng mức nền đại diện hơn, nguyên nhân chờ và năng lực xử lý trước cam kết. Mốc bốn tuần tính từ lúc bắt đầu vận hành thử đã sẵn sàng, chưa xác định một ngày phát hành cụ thể.

### 7.5. Phạm vi đề xuất

| Trong phạm vi cần làm rõ/thực hiện | Ngoài đối tượng thay đổi đã đề xuất |
|---|---|
| Kiểm tra tiền, chứng từ và trả bổ sung trước phân cấp. | Tự động quyết định chấp thuận nội dung chi. |
| Phân công trưởng bộ phận/giám đốc theo ngưỡng. | Giải ngân, hạch toán hoặc thay toàn bộ hệ thống tài chính. |
| Dữ liệu lần phân đầu, mốc giao/bắt đầu xem xét và phép đo. | Mở rộng sang đơn vị khác chưa được khảo sát/xác nhận. |
| Hướng dẫn, đầu mối ngoại lệ, theo dõi và hỗ trợ phần thay đổi. | Ủy quyền mới hoặc thay ngưỡng khi chưa có quyết định. |

Kênh nhận phiếu, loại chi, danh mục chứng từ và điểm kết thúc nghiệp vụ cần được chốt trước khi đưa phạm vi vào thực hiện. Không có căn cứ để mặc định mọi kênh hoặc mọi loại chi của đơn vị A đã được bao phủ.

### 7.6. Yêu cầu và truy vết

BR-01–04 ở mục 6 áp dụng như nhóm yêu cầu đề xuất cho tình huống. Liên kết:

```text
Mục tiêu đúng thẩm quyền → BR-01, BR-02 → quy tắc tiền/chứng từ/ngưỡng
  → yêu cầu kiểm tra và phân cấp → ca không hợp lệ, thiếu chứng từ, đúng ngưỡng.

Mục tiêu kịp thời → BR-03 → dữ liệu và trách nhiệm theo dõi
  → phép đo, hàng chờ và điều tra nguyên nhân → cải tiến theo bằng chứng.

Khả năng áp dụng → BR-04 → hướng dẫn, đầu mối và trách nhiệm vận hành
  → kiểm tra sẵn sàng → phản hồi sau dùng.
```

Chuỗi thứ hai còn giả định thay đổi sẽ góp phần giảm chờ. Không ghi “có báo cáo thì chắc chắn đạt 60 phút”; cần người phản ứng cùng năng lực xử lý và dữ liệu sau sử dụng.

### 7.7. Thước đo và nguồn

```text
Thời gian chờ = Bắt đầu xem xét − Được giao vào hàng đợi duyệt

Tỷ lệ sai cấp (%) =
  Số phiếu đủ điều kiện được phân lần đầu sai cấp
  / Tổng số phiếu đủ điều kiện đã được phân cấp lần đầu
  × 100
```

Đủ điều kiện là tiền nguyên dương và đủ chứng từ. Mỗi phiếu tính theo lần phân đầu; sửa lại không xóa lỗi ban đầu. Mẫu số bằng 0 thì tỷ lệ chưa xác định. Phiếu chưa đủ điều kiện lọt vào hàng duyệt báo riêng.

Phiếu chưa bắt đầu xem xét cần báo số lượng và tuổi hàng chờ tại thời điểm chốt, không gán chờ bằng 0. Phiếu đã bắt đầu nhưng thiếu mốc là khoảng trống dữ liệu khác. Mốc có quyết định gồm xử lý, không thay bắt đầu xem xét. Chuẩn bị/bổ sung nằm ngoài chỉ số hàng đợi này; nếu đánh giá toàn bộ hành trình cần nguồn riêng.

Cần giao chủ dữ liệu, người tổng hợp, người xác nhận ý nghĩa mốc, kỳ báo cáo và chủ kết quả theo cách tổ chức. Các vai trò chưa được giao cụ thể là câu hỏi mở, không tự coi đã có người nhận vì BRD có bảng chỉ số.

### 7.8. Giả định, rủi ro và câu hỏi mở

| Nội dung | Phần cần kiểm chứng hoặc quyết định |
|---|---|
| Chậm có phần do phân sai hoặc lọt đầu vào. | Cần lịch sử chuyển, tải và hoạt động xem xét; chưa chứng minh mức đóng góp. |
| Công cụ hiện tại có thể đáp ứng. | Kiểm tra khả năng giữ đúng thứ tự, ngưỡng, dữ liệu và kênh trước chọn phương án. |
| Nguồn đủ mốc để đo sau thử. | Kiểm tra ý nghĩa, liên kết, độ đầy đủ, quyền trích xuất và cách xử lý thiếu. |
| Phạm vi còn chưa chốt. | Xác nhận loại phiếu, kênh và danh mục chứng từ, không tự mở rộng. |
| Nguồn lực, chi phí và lịch. | Chưa có ước lượng được xác nhận, nên chưa cam kết ngày hoặc lợi ích tiền tệ. |
| Vận hành sau bàn giao. | Giao người hỗ trợ, theo dõi và quyết định điều chỉnh cùng thời điểm xem lại. |

Mỗi câu hỏi phải có người theo dõi, nguồn phối hợp và mốc trước quyết định liên quan. Một BRD bản đề xuất có thể còn câu hỏi; phải làm rõ điều gì chưa đủ để phê duyệt phạm vi, cam kết hoặc phát hành.

## 8. Rà BRD bằng một kịch bản xuyên suốt

Chọn một phiếu đủ chứng từ 19.999.999 đồng, sau đó đổi thành đúng 20 triệu, thiếu chứng từ hoặc số tiền không hợp lệ. Hỏi ở từng biến thể:

1. Vấn đề và mục tiêu nào khiến trường hợp này cần được xử lý?
2. Có thuộc đơn vị, kênh và loại giao dịch trong phạm vi không?
3. Quy tắc nào áp dụng, ai xác nhận và theo thứ tự nào?
4. Yêu cầu nghiệp vụ/giải pháp có cho kết quả rõ không?
5. Kiểm tra cần bằng chứng gì, có dữ liệu cùng người phụ trách chưa?
6. Phép đo sau vận hành có phản ánh đúng trường hợp không?

Nếu tài liệu muốn đúng thẩm quyền nhưng ví dụ đúng 20 triệu đến trưởng bộ phận, đó là mâu thuẫn phải sửa. Nếu muốn đo chờ nhưng chỉ có thời điểm quyết định, đó là khoảng trống dữ liệu. Nếu có báo cáo nhưng chưa có người sử dụng để phản ứng, năng lực vận hành chưa đầy đủ.

Rà tài liệu không thay chạy giải pháp trên bản xác định. Chạy đúng không tự chứng minh đã phát hành; phát hành không tự chứng minh đạt mục tiêu. BRD cần giữ liên kết qua các bước và kế hoạch đánh giá giá trị.

## 9. Bài thực hành: sửa một BRD chỉ liệt kê tính năng

### Đề bài

Dùng nguyên dữ liệu cùng quy tắc ở mục 7. Bản nháp giả lập:

```text
Vấn đề: đơn vị A chưa có ứng dụng hiện đại.
Mục tiêu: triển khai xong màn hình mới trong một tuần và chắc chắn giảm mọi chờ đợi.
Phạm vi: tự động duyệt tất cả phiếu, không cần khảo sát loại chi hoặc kênh.
Yêu cầu: phân người theo tiền; thiếu chứng từ thì nhắc sau khi phân.
Quy tắc: đúng 20 triệu cũng do trưởng bộ phận; tiền lẻ làm tròn cho thuận tiện.
Thành công: màn hình chạy, mọi người không phàn nàn; tỷ lệ sai cấp lấy số phiếu sai chia cả sáu.
Dữ liệu: chỉ giữ cấp cuối và thời điểm có quyết định, thiếu mốc thì tính bằng 0.
Vận hành: BA tự theo dõi mãi; ngân sách và người nhận hỗ trợ để sau.
```

Thực hiện:

1. Chỉ ra mâu thuẫn, suy luận chưa có căn cứ và câu hỏi chưa được quản lý.
2. Viết lại phát biểu vấn đề bằng mức nền của mẫu, giữ giới hạn.
3. Tính thời gian chờ trung bình và tỷ lệ sai cấp từ B01–B04; báo riêng B05–B06.
4. Đề xuất mục tiêu, phạm vi và ba yêu cầu nghiệp vụ, phân biệt phần đề xuất với căn cứ bắt buộc.
5. Lập bảng chỉ số tối thiểu: định nghĩa, nguồn cần có, giới hạn và trách nhiệm cần giao.
6. Viết ít nhất bốn câu hỏi mở trước cam kết lịch, chi phí hoặc hiệu quả; chỉ ra quyết định bị ảnh hưởng.
7. Nêu bằng chứng để nghiệm thu hành vi và bằng chứng cần sau vận hành; không dùng cùng một loại thay thế nhau.

Hãy tự viết bản rút gọn trước khi đọc phần đối chiếu.

### Tự đối chiếu

**1. Những điều phải sửa**

Vấn đề gắn sẵn phương án, chưa mô tả sai lệch. Mục tiêu trộn mốc bàn giao chưa ước lượng với kết quả nhân quả tuyệt đối. Phạm vi mở mọi phiếu chưa có căn cứ và tên “tự duyệt” có thể thêm tự chấp thuận. Nhắc chứng từ sau phân, ngưỡng đúng 20 triệu và làm tròn đều trái quy tắc.

Màn hình chạy hoặc không có phàn nàn chưa chứng minh thành công; im lặng có thể do thiếu kênh hoặc người dùng không sử dụng. Mẫu số cả sáu trộn phiếu chưa đủ điều kiện. Cấp cuối cùng có thể che sai ban đầu, mốc quyết định không đúng chờ, dữ liệu thiếu không được gán 0. Trách nhiệm BA theo dõi mãi chưa có phân công và không thay trách nhiệm vận hành.

**2. Vấn đề cùng mức nền**

Có thể viết: “Mẫu D1 ở tình huống A có một trong bốn phiếu đủ điều kiện phân lần đầu sai cấp tại đúng 20 triệu và hai phiếu chưa đủ điều kiện vẫn vào hàng duyệt. Thời gian chờ trung bình của bốn phiếu đủ điều kiện là 150 phút. Chưa có mẫu đại diện toàn bộ A hoặc bằng chứng phân tách nguyên nhân chờ; cần kiểm tra nguồn quy tắc, thực thi và khả năng vận hành trước chọn phương án”.

```text
Chờ trung bình = (60 + 120 + 180 + 240) / 4 = 150 phút
Sai cấp = 1 / 4 × 100 = 25%
Lỗi đầu vào riêng = 1 phiếu thiếu chứng từ + 1 phiếu tiền bằng 0
```

Không có dữ liệu để cộng chờ của B05/B06 hoặc tính trung bình cho mọi phiếu của đơn vị. Hai phiếu chưa đủ điều kiện đáng lẽ chưa được phân cấp, không được tính là phân đúng theo số tiền.

**3. Mục tiêu, phạm vi và yêu cầu**

Có thể dùng mục tiêu đề xuất cùng phạm vi ở mục 7, sau đó chỉ rõ cần xác nhận mức nền đại diện hơn, mức 60 phút, tỷ lệ mục tiêu cùng thời hạn và trách nhiệm. Quy tắc tiền/chứng từ/ngưỡng là căn cứ bắt buộc đã cho, không chờ biểu quyết để tùy ý bỏ.

Ba yêu cầu tối thiểu có thể là kiểm soát đầu vào trước hàng duyệt; phân đúng thẩm quyền khi đủ điều kiện; có dữ liệu và trách nhiệm đo/đối chiếu. Khả năng áp dụng, hướng dẫn và hỗ trợ phải được phân tích tương ứng trước sử dụng, không bị xem là tự xảy ra khi phần mềm có chức năng.

Có thể thu hẹp phạm vi để khả thi, nhưng phải nói đơn vị/loại/kênh nào và giữ luồng trọn. Không phát hành một phần phân cấp bỏ chứng từ mà gọi đó là phiên bản tối thiểu hợp lệ.

**4. Chỉ số cùng trách nhiệm**

Thời gian chờ cần mã phiếu và mốc giao/bắt đầu xem xét đúng nghĩa, cùng kỳ, múi giờ, cách xử lý thiếu và phiếu đang chờ. Tỷ lệ sai cấp cần điều kiện tại phân đầu, cấp phân đầu và quy tắc áp dụng; báo mẫu số cùng số sai. Lỗi lọt đầu vào cần danh sách chưa đủ điều kiện vẫn được phân và loại lỗi tương ứng.

Cần giao người cấp dữ liệu, tổng hợp, xác nhận ý nghĩa và quyết định hành động sau báo cáo. Nếu mục tiêu trải nghiệm toàn luồng, bổ sung công sức/thời gian chuẩn bị và bổ sung. Không lấy thời gian hàng đợi thay phần chưa đo.

**5. Câu hỏi trước cam kết**

Cần xác nhận kênh/loại phiếu/danh mục để chốt phạm vi; kiểm tra công cụ hiện tại để chọn phương án; tìm nguyên nhân cùng tải để đánh giá khả năng đạt thời gian; xác định nguồn lực/phụ thuộc để lập lịch; tính chi phí đầu tư/vận hành cùng căn cứ lợi ích trước đánh giá tiền tệ; giao trách nhiệm hỗ trợ/đo sau thử.

Mỗi câu gắn quyết định, nguồn và người theo dõi. Chưa có các dữ kiện này không thể cam kết một tuần, ngân sách tùy ý hoặc mức hoàn vốn. Có thể tiếp tục khảo sát và chuẩn bị phần đủ căn cứ, đồng thời giữ rõ điều kiện trước quyết định.

**6. Bằng chứng theo cấp**

Nghiệm thu hành vi dùng ca tiền 0/âm/phần lẻ, thiếu chứng từ, sát dưới/đúng ngưỡng cùng dấu vết; kiểm tra trên đúng bản giải pháp, môi trường và kênh trong phạm vi. Đánh giá sau vận hành dùng kỳ đo, mức nền, chỉ số, số phiếu, phản hồi, công sức và thay đổi tải/nhân sự có liên quan.

Một tập kiểm tra đúng chưa chứng minh chờ đã giảm; chờ giảm chưa chứng minh tất cả do chức năng mới. BRD có ích khi giúp người đọc hiểu điều gì cần quyết định, dựa trên căn cứ nào và khi nào kiểm tra lại giá trị, thay vì chỉ hợp thức hóa một danh sách chức năng đã được chọn.