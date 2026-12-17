# Phân công người hướng dẫn và giới hạn số sinh viên

> **Trọng tâm bài học:** Phân công đúng người hướng dẫn cho đúng lần đăng ký và đợt thực tập/khóa luận, đồng thời kiểm soát số sinh viên và tải quy đổi. **Nguyên tắc cốt lõi:** Chỉ cấp chỗ khi điều kiện học vụ, tư cách người hướng dẫn và mọi hạn mức cùng đạt theo phiên bản chính sách của cơ sở; giữ chỗ, hàng chờ và thay đổi phân công phải giải thích được bằng lịch sử quyết định.

## Mục tiêu học tập

- Phân biệt học phần, lớp học phần, kỳ học, lần đăng ký và lần đánh giá khi nhận diện một phân công hướng dẫn.
- Đặc tả phạm vi, đơn vị tính, trạng thái chiếm tải và thời hạn của một chính sách giới hạn người hướng dẫn.
- Tính đồng thời số sinh viên chính và tải quy đổi, bao gồm giữ chỗ và đồng hướng dẫn.
- Kiểm chứng kết quả tranh chỗ cuối, danh sách chờ và ranh giới hết hạn mà không cấp trùng chỗ.
- Thiết kế quyết định đổi người hướng dẫn hoặc đăng ký học lại có truy vết chương trình áp dụng cho khóa, chính sách và trách nhiệm bàn giao.

## 1. Bài toán nghiệp vụ

Phân công người hướng dẫn là quyết định xác lập trách nhiệm giữa sinh viên, người hướng dẫn và đơn vị đào tạo đối với một đợt thực tập hoặc khóa luận cụ thể. Không thể giải bài toán này chỉ bằng một cột “giảng viên hướng dẫn” trên hồ sơ sinh viên.

Một cơ sở đào tạo có thể đồng thời cần bảo đảm:

- Sinh viên được hướng dẫn đúng chuyên môn và đúng thời gian.
- Người hướng dẫn đủ điều kiện theo loại hoạt động, ngành và vai trò được giao.
- Số sinh viên và khối lượng hướng dẫn không vượt mức được phép.
- Quyền lợi của sinh viên đã được phân công không bị mất khi có yêu cầu mới.
- Những thay đổi như đổi đề tài, đổi người hướng dẫn, kéo dài hoặc dừng thực tập có căn cứ và được lưu vết.
- Báo cáo thể hiện được cả số người thực tế và khối lượng quy đổi, thay vì đánh đồng hai đại lượng.

Trong phạm vi phân tích nghiệp vụ giáo dục, trọng tâm là xác định **ai có quyền hướng dẫn ai, cho hoạt động nào, trong khoảng thời gian nào, theo phiên bản chính sách nào và chiếm bao nhiêu hạn mức**. Bài này không trình bày lại các kỹ thuật BA cơ bản.

> Mọi cơ sở, mã và định mức trong bài đều là dữ liệu giả định để học tập. Không coi đây là quy định chung áp dụng cho các trường. Khi triển khai, phải đối chiếu quy chế và quyết định của chính cơ sở đào tạo, đúng thời hạn hiệu lực.

## 2. Phân biệt các đối tượng trước khi tính giới hạn

### 2.1. Những đối tượng học vụ liên quan

| Đối tượng | Ý nghĩa trong bài toán phân công |
|---|---|
| Học phần | Đơn vị học thuật trong chương trình, ví dụ Thực tập nghề nghiệp hoặc Khóa luận tốt nghiệp. |
| Lớp học phần | Một lần tổ chức học phần, gắn với đợt mở, người học và hoạt động quản lý cụ thể. Không mặc nhiên tương đương một nhóm hướng dẫn. |
| Kỳ học | Khoảng tổ chức đào tạo. Một đợt hướng dẫn có thể bắt đầu ở một kỳ và kéo dài sang kỳ sau. |
| Lần đăng ký | Một lần sinh viên đăng ký học phần. Học lại có thể sinh lần đăng ký mới; không được lấy duy nhất mã học phần để nhận diện phân công. |
| Lần thi hoặc lần đánh giá | Một lần đánh giá kết quả của lần đăng ký. Phúc khảo hay bảo vệ lại không tự động tạo phân công hướng dẫn mới. |
| Đợt thực tập/khóa luận | Đơn vị tổ chức nghiệp vụ với ngày bắt đầu, kết thúc, đối tượng tham gia và chính sách áp dụng. |
| Đề tài/nhóm thực hiện | Nội dung hoặc nhóm sinh viên thực hiện chung. Một đề tài không đồng nghĩa một sinh viên. |
| Phân công hướng dẫn | Quan hệ có vai trò, phạm vi, thời hạn, trạng thái và căn cứ phê duyệt; liên kết tới sinh viên và hoạt động cụ thể. |

Ví dụ, ba sinh viên cùng làm đề tài KLTN-27-018 vẫn có thể chiếm ba chỗ nếu quy định giới hạn tính theo đầu sinh viên. Đếm một đề tài thành một chỗ sẽ báo thiếu tải.

Ngược lại, một sinh viên được đánh giá lại trong cùng lần đăng ký không nhất thiết chiếm thêm một chỗ. Phải xét phân công cũ còn hiệu lực hay đã kết thúc, có quyết định kéo dài hay không, rồi mới tính.

### 2.2. Người hướng dẫn không phải chỉ có một vai trò

Tùy cơ sở đào tạo, một hoạt động có thể có:

- Người hướng dẫn chính chịu trách nhiệm học thuật.
- Người đồng hướng dẫn hỗ trợ theo một phạm vi được quy định.
- Người hướng dẫn tại doanh nghiệp tiếp nhận thực tập.
- Người quản lý đợt hoặc người theo dõi hành chính.

Không tự mặc định mọi vai trò đều có cùng hạn mức. Một người tại doanh nghiệp không đương nhiên được tính như giảng viên hướng dẫn chính của cơ sở đào tạo. Người chấm, phản biện và thành viên hội đồng cũng không phải vai trò hướng dẫn; nếu có yêu cầu tách biệt, đó là ràng buộc độc lập cần kiểm tra.

Cần lưu mã định danh người hướng dẫn ổn định. Việc một giảng viên có hai hồ sơ công tác ở hai đơn vị không được làm hạn mức toàn trường của người đó bị nhân đôi.

## 3. Chuyển quy định thành một bộ chính sách có thể kiểm chứng

Một câu như “mỗi giảng viên hướng dẫn tối đa sáu sinh viên” còn thiếu nhiều thông tin để vận hành.

### 3.1. Các chiều phải làm rõ

| Chiều quy định | Câu hỏi cần chốt với đơn vị đào tạo |
|---|---|
| Cơ sở và đơn vị quản lý | Áp dụng toàn trường, khoa, ngành hay chương trình? Người kiêm nhiệm chịu những giới hạn nào đồng thời? |
| Loại hoạt động | Thực tập, khóa luận và đồ án dùng chung hạn mức hay có các hạn mức riêng? |
| Vai trò | Hướng dẫn chính, đồng hướng dẫn và hướng dẫn doanh nghiệp có cách tính khác nhau không? |
| Đơn vị tính | Số sinh viên duy nhất, số quan hệ hướng dẫn, số đề tài hay đơn vị tải quy đổi? |
| Khoảng tính | Theo đợt, kỳ, năm học hay số phân công đồng thời trong một khoảng ngày? |
| Trạng thái tính tải | Đề xuất, đang giữ chỗ, đã duyệt, đang thực hiện, tạm dừng, kéo dài, hoàn thành có được tính không? |
| Điều kiện người hướng dẫn | Chuyên môn, tư cách công tác, tình trạng được phép nhận hướng dẫn và thời gian sẵn sàng được xác nhận từ đâu? |
| Điều kiện sinh viên | Chương trình áp dụng cho khóa, học phần tiên quyết, lần đăng ký hợp lệ và điều kiện tham gia đợt được kiểm tra lúc nào? |
| Ngoại lệ | Ai được duyệt vượt mức, vượt đến đâu, cho ai, trong thời gian nào và dựa trên căn cứ gì? |
| Hiệu lực và chuyển tiếp | Phân công cũ giữ chính sách cũ hay chuyển sang chính sách mới? Dùng sự kiện nào để xác định phiên bản? |

Một người có thể đồng thời chịu giới hạn toàn cơ sở và giới hạn theo khoa. Việc còn chỗ ở khoa A không chứng minh rằng người đó còn chỗ toàn cơ sở.

Đối với điều kiện sinh viên, cần sử dụng **chương trình áp dụng cho đúng khóa của sinh viên**, không lấy chương trình mới nhất của ngành thay thế. Tín chỉ được công nhận có thể thỏa mãn một điều kiện tham gia nếu chính sách cho phép, nhưng chỉ quyết định công nhận có hiệu lực mới được dùng làm căn cứ.

### 3.2. Hồ sơ chính sách tối thiểu

Có thể đặc tả một phiên bản chính sách bằng các thành phần:

- Mã cơ sở đào tạo, mã chính sách và số phiên bản.
- Căn cứ ban hành, người hoặc đơn vị phê duyệt.
- Ngày hiệu lực và quy tắc xử lý các phân công chuyển tiếp.
- Đối tượng áp dụng: loại đợt, chương trình, khóa, đơn vị và vai trò.
- Các hạn mức, đơn vị tính, hệ số quy đổi và cách làm tròn nếu có.
- Tập trạng thái chiếm tải, thời hạn giữ chỗ và điều kiện trả chỗ.
- Thứ tự ưu tiên khi nhiều người tranh cùng một chỗ.
- Quyền duyệt, đổi, hủy và cho phép ngoại lệ.

Phân công cần tham chiếu đến phiên bản đã sử dụng khi ra quyết định. Nếu sửa trực tiếp giá trị “6” thành “5” mà không quản lý phiên bản, hệ thống không giải thích được vì sao một quyết định cũ từng hợp lệ.

Nếu chính sách thay đổi giữa đợt, phải có quy tắc chuyển tiếp đã được phê duyệt. Không tự hủy một phân công cũ chỉ vì định mức mới thấp hơn.

## 4. Mô hình hạn mức: đếm người và tính tải là hai phép kiểm tra khác nhau

### 4.1. Hạn mức theo đầu sinh viên

Giả sử chính sách giới hạn số sinh viên duy nhất mà một giảng viên hướng dẫn chính trong đợt:

```text
Số đang chiếm chỗ
= số sinh viên duy nhất có phân công hợp lệ thuộc phạm vi tính,
  ở trạng thái được tính và trong thời hạn được tính.

Yêu cầu mới hợp lệ về số lượng khi:
Số đang chiếm chỗ sau thay đổi <= giới hạn được phép.
```

Nếu một sinh viên vừa có hồ sơ đề tài vừa có hồ sơ lớp học phần, phải nhận diện đó là cùng một quan hệ nghiệp vụ thay vì đếm hai lần.

Tuy nhiên, khi quy định đếm số quan hệ hướng dẫn thay vì số sinh viên duy nhất, hai hoạt động riêng biệt của cùng sinh viên có thể được tính hai lượt. Hai quy tắc này cần được đặt tên rõ, không dùng chung một nhãn “số sinh viên”.

### 4.2. Hạn mức theo tải quy đổi

Một chính sách khác có thể giới hạn tải:

```text
Tải của một phân công = số sinh viên thuộc phân công x hệ số vai trò/hoạt động.

Tổng tải sau thay đổi
= tổng tải đang chiếm + tải được thêm - tải được giải phóng hợp lệ.

Yêu cầu mới hợp lệ về tải khi:
Tổng tải sau thay đổi <= trần tải áp dụng.
```

Nếu cơ sở dùng hệ số 1 cho hướng dẫn chính và 0,5 cho đồng hướng dẫn, một giảng viên đồng hướng dẫn bốn sinh viên có tải 2 đơn vị. Điều đó không có nghĩa người này chỉ đang hướng dẫn hai người.

Hệ số là dữ liệu chính sách giả định, không phải một chuẩn mặc nhiên. Cần làm rõ hệ số theo từng sinh viên, đề tài hay nhóm. Không tự chia đều tải giữa hai người hướng dẫn hoặc mặc định tổng hệ số phải bằng 1.

### 4.3. Hạn mức theo khoảng thời gian

Với giới hạn đồng thời, kiểm tra tải ở từng khoảng có thay đổi phân công, không chỉ so sánh tổng số phân công của cả năm.

Ví dụ, một phân công kết thúc trước khi phân công mới bắt đầu có thể không chồng tải. Nhưng một trường hợp “đã nộp báo cáo” chưa có quyết định kết thúc vẫn có thể tiếp tục chiếm tải nếu chính sách quy định như vậy.

Phải thống nhất ý nghĩa ngày kết thúc:

- Nếu ngày kết thúc là ngày cuối cùng còn trách nhiệm, phân công vẫn chiếm tải trong ngày đó.
- Nếu hệ thống dùng khoảng thời gian dạng từ thời điểm bắt đầu đến trước thời điểm kết thúc, phải chuyển đổi đúng khi hiển thị theo ngày.
- Khi gia hạn, kiểm tra lại các khoảng bị chồng với phân công đã nhận cho đợt tiếp theo.

Không dùng kỳ học làm cách xóa tải tự động nếu phân công kéo dài thực tế sang kỳ mới.

### 4.4. Các giới hạn phải cùng được thỏa mãn

Một quyết định có thể cần vượt qua tất cả các kiểm tra:

1. Người hướng dẫn đủ điều kiện cho hoạt động và vai trò.
2. Sinh viên đủ điều kiện và có lần đăng ký phù hợp.
3. Chưa có phân công chính khác đang hiệu lực cho cùng đối tượng.
4. Không vượt số sinh viên tối đa theo phạm vi liên quan.
5. Không vượt tải quy đổi.
6. Không xung đột các quy tắc độc lập như lịch hướng dẫn bắt buộc.
7. Có phê duyệt ngoại lệ nếu một quy tắc cho phép ngoại lệ.

Sức chứa “còn 1” là thông tin theo thời điểm. Nó không phải cam kết giữ chỗ cho người đang xem màn hình.

## 5. Vòng đời phân công và thời điểm chiếm chỗ

Một vòng đời tham khảo:

```mermaid
flowchart TD
    A["Đề xuất"] --> B["Chờ phản hồi người hướng dẫn"]
    B --> C["Giữ chỗ có thời hạn"]
    C --> D["Chờ phê duyệt"]
    D --> E["Đã phê duyệt"]
    E --> F["Đang thực hiện"]
    F --> G["Hoàn thành và giải phóng tải"]
    A --> H["Rút yêu cầu"]
    B --> I["Từ chối"]
    C --> J["Hết hạn giữ chỗ"]
    D --> J
    E --> K["Hủy theo quyết định"]
    F --> K
```

Đây không phải quy trình bắt buộc cho mọi trường. Cơ sở có thể không dùng bước giữ chỗ, hoặc dùng phê duyệt trực tiếp. Điều quan trọng là trạng thái phải có ý nghĩa nghiệp vụ rõ và không tạo khoảng hở trong cách tính tải.

| Trạng thái trong mô hình tham khảo | Có chiếm chỗ không? | Điều kiện đáng chú ý |
|---|---|---|
| Đề xuất | Không | Chưa tạo cam kết; sinh viên không được hiểu là đã được nhận. |
| Chờ phản hồi | Theo chính sách | Nếu không tính tải, phải kiểm tra lại khi nhận hướng dẫn. |
| Giữ chỗ còn hạn | Có | Có thời điểm hết hạn và chủ sở hữu giữ chỗ. |
| Chờ phê duyệt sau giữ chỗ | Có nếu giữ chỗ còn hiệu lực | Nộp hồ sơ không tự gia hạn chỗ vô thời hạn. |
| Đã phê duyệt/đang thực hiện | Có | Chuyển từ giữ chỗ sang chính thức không cộng thêm một lượt. |
| Tạm dừng/kéo dài | Theo quyết định và chính sách | Không tự giải phóng chỉ vì sinh viên ngừng cập nhật tiến độ. |
| Hoàn thành/hủy/hết hạn | Không kể từ thời điểm được giải phóng | Lịch sử vẫn phải giữ; không xóa hồ sơ để làm giảm số lượng. |

Cần phân biệt **từ chối yêu cầu chưa được duyệt** với **hủy một phân công đã có hiệu lực**. Hai hành động có thẩm quyền, tác động và nghĩa vụ thông báo khác nhau.

Một trạng thái tổng hợp như “đã có người hướng dẫn” không đủ để xác định tải. Phải biết phân công nào, vai trò nào, thời hạn nào và đã có hiệu lực hay chưa.

## 6. Quy trình phân công và trách nhiệm của từng bên

### 6.1. Tiếp nhận nguyện vọng

Sinh viên có thể đề xuất đề tài và người hướng dẫn; bộ môn cũng có thể phân bổ tập trung. Cần chốt rõ:

- Sinh viên được gửi đồng thời bao nhiêu nguyện vọng?
- Nguyện vọng có thứ tự ưu tiên không?
- Người hướng dẫn chấp nhận là quyết định cuối hay chỉ là một bước?
- Có cho phép tự nhận hướng dẫn ngoài danh sách đã công bố không?
- Khi không được nhận, yêu cầu bị đóng hay chuyển sang danh sách chờ?

Nguyện vọng không đồng nghĩa phân công. Nếu sinh viên được chọn nhiều người trong lúc chờ, phải tránh tạo nhiều giữ chỗ gây chiếm dụng không cần thiết.

### 6.2. Kiểm tra và xác nhận

Trước khi giữ chỗ hoặc phê duyệt, hệ thống cần kiểm tra dữ liệu còn hiệu lực:

- Sinh viên thuộc phạm vi đợt và có lần đăng ký hợp lệ.
- Điều kiện tham gia theo chương trình áp dụng cho khóa đã được đáp ứng.
- Người hướng dẫn có chuyên môn phù hợp và còn khả năng nhận trong thời gian dự kiến.
- Không có phân công chính trùng cho cùng hoạt động.
- Các giới hạn số lượng và tải đều còn dư.
- Người thực hiện quyết định có quyền đối với đơn vị và đợt đó.

Kết quả kiểm tra cần giải thích được. “Không hợp lệ” là thông báo quá chung; “người hướng dẫn đã đủ 6 sinh viên chính trong đợt KLTN-2027-1 theo HM-HD-2027.1” giúp người xử lý biết phải đổi nguyện vọng hay xin ngoại lệ.

### 6.3. Phê duyệt và thông báo

Sau phê duyệt, cần có:

- Mã quyết định hoặc tham chiếu quyết định theo cách quản lý của cơ sở.
- Người hướng dẫn, sinh viên, đề tài, vai trò và thời gian hiệu lực.
- Phiên bản chính sách và kết quả kiểm tra tại thời điểm duyệt.
- Người phê duyệt, thời điểm phê duyệt và ngoại lệ nếu có.
- Thông báo cho các bên liên quan và hướng dẫn bước tiếp theo.

Hệ thống không nên thông báo “đã được phân công” khi quyết định còn chờ phê duyệt. Thất bại gửi thông báo không được làm sinh thêm một phân công khi người xử lý bấm gửi lại.

## 7. Tranh chỗ cuối và danh sách chờ

### 7.1. Hai yêu cầu cùng nhìn thấy một chỗ

Giảng viên còn một chỗ nhưng hai sinh viên cùng nộp. Quy tắc “đọc số đang có, thấy nhỏ hơn giới hạn rồi lưu” không bảo đảm nghiệp vụ: cả hai có thể được duyệt từ cùng một số liệu cũ.

Yêu cầu nghiệp vụ cần nêu rõ:

> Kiểm tra hạn mức, cấp chỗ và tạo phân công/giữ chỗ phải là một quyết định nhất quán. Khi hai yêu cầu cạnh tranh cho chỗ cuối, chỉ yêu cầu thắng theo quy tắc ưu tiên đã công bố được chiếm chỗ.

BA không cần ấn định công nghệ khóa dữ liệu, nhưng phải đặc tả kết quả quan sát được:

- Không có hai kết quả thành công khiến vượt hạn mức.
- Yêu cầu thua không bị lưu dưới dạng đã được nhận.
- Nếu lần gửi lại có cùng mã yêu cầu nghiệp vụ, hệ thống trả về kết quả cũ, không cộng tải lần nữa.
- Việc phê duyệt phải kiểm tra lại trên dữ liệu hiện tại nếu kết quả sơ bộ đã cũ.
- Nếu nhiều phạm vi hạn mức cùng bị tác động, không được cập nhật thành công một phạm vi rồi bỏ sót phạm vi khác.

### 7.2. Danh sách chờ không phải là một chỗ được giữ

Mỗi mục chờ nên có đối tượng, người hướng dẫn mong muốn, thời điểm vào hàng, nhóm ưu tiên và trạng thái còn đủ điều kiện.

Khi có chỗ trống:

1. Chọn ứng viên theo quy tắc ưu tiên được công bố.
2. Kiểm tra lại điều kiện học vụ và nguyện vọng còn hiệu lực.
3. Nếu có cơ chế mời nhận chỗ, tạo giữ chỗ có hạn theo chính sách.
4. Chỉ chuyển thành phân công khi hoàn tất các bước được yêu cầu.
5. Hết hạn hoặc từ chối thì giải phóng và xét người tiếp theo.

Không tự động bỏ qua hàng chờ vì một sinh viên mới được giảng viên đồng ý riêng. Nếu cho phép xử lý ưu tiên đặc biệt, phải có căn cứ và người có quyền phê duyệt.

Giảng viên không còn chỗ cũng không nhất thiết là lý do từ chối vĩnh viễn. Giao diện nên phân biệt: hết hạn mức, chưa đủ điều kiện học vụ, thiếu chuyên môn phù hợp và đang chờ quyết định.

## 8. Đổi người hướng dẫn, học lại và các ngoại lệ

### 8.1. Đổi người hướng dẫn

Đổi người hướng dẫn là một thay đổi có hiệu lực tại thời điểm xác định, không phải ghi đè tên cũ.

Một yêu cầu đổi cần ghi nhận:

- Phân công nguồn, người nhận mới và lý do.
- Thời điểm chuyển trách nhiệm.
- Tình trạng tiến độ, tài liệu bàn giao và người xác nhận.
- Quyền phê duyệt và việc có cần đồng thuận của các bên hay không.
- Cách xử lý tải trong giai đoạn chuyển tiếp.

Nếu người mới không đủ điều kiện hoặc hết chỗ, phân công cũ phải được giữ nguyên trừ khi có quyết định chấm dứt độc lập. Không giải phóng chỗ cũ trước rồi mới thử cấp chỗ mới, khiến sinh viên mất người hướng dẫn khi thao tác thất bại.

Nếu hai người cùng chịu trách nhiệm một khoảng, phải thể hiện vai trò và tải đúng chính sách của giai đoạn đó. Không dùng một ngày chuyển giao tùy ý để che giấu tải chồng thực tế.

### 8.2. Học lại và bảo vệ lại

| Tình huống | Cách phân tích |
|---|---|
| Sinh viên đăng ký lại học phần khóa luận | Có lần đăng ký mới; kiểm tra điều kiện phân công và cách kết thúc hoặc liên kết phân công cũ. |
| Sinh viên bảo vệ lại trong cùng lần đăng ký | Xác minh phân công hiện tại còn hiệu lực không; không tự tạo thêm người hướng dẫn hay cộng thêm tải. |
| Kết quả thay đổi sau phúc khảo | Chỉ đổi trách nhiệm hướng dẫn nếu quyết định học vụ phát sinh yêu cầu đó; không suy ra từ việc điểm thay đổi. |
| Sinh viên được công nhận tín chỉ thay cho học phần | Kiểm tra quyết định công nhận có loại bỏ nhu cầu thực hiện đợt hiện tại không; việc kết thúc phân công phải theo quy trình. |
| Sinh viên gia hạn sang kỳ sau | Kiểm tra tải trong khoảng gia hạn và chính sách chuyển tiếp; không reset vì đổi kỳ học. |

Những tình huống này cho thấy cần liên kết phân công với lần đăng ký và đợt thực hiện, thay vì chỉ liên kết với mã sinh viên.

### 8.3. Vượt giới hạn có phê duyệt

Ngoại lệ hợp lệ cần có đối tượng cụ thể, giới hạn được nới, phạm vi, thời hạn và thẩm quyền. Phê duyệt tăng số sinh viên chính không mặc nhiên tăng trần tải quy đổi.

Ví dụ, nếu được cho phép nhận sinh viên chính thứ bảy nhưng tải sau phân công vượt trần tải chung, yêu cầu vẫn chưa đủ điều kiện trừ khi có ngoại lệ tương ứng cho trần tải.

Ngoại lệ phải được áp dụng trước hoặc trong quyết định phê duyệt theo quy trình, không hợp thức hóa bằng cách xóa cảnh báo sau khi đã vượt mức. Hệ thống cần phân biệt mức cơ bản và mức được phép sau ngoại lệ để báo cáo minh bạch.

## Sản phẩm mẫu: phân công khóa luận tại cơ sở Hòa Minh

### 9.1. Dữ kiện và chính sách giả định

Cơ sở đào tạo Hòa Minh tổ chức đợt KLTN-2027-1. Chính sách **HM-HD-2027.1**, có hiệu lực với đợt này, quy định:

- Chỉ phân công sinh viên có lần đăng ký khóa luận hợp lệ và đủ điều kiện theo chương trình áp dụng cho khóa của mình.
- Mỗi giảng viên nhận tối đa **6 sinh viên hướng dẫn chính** trong đợt.
- Tổng tải hướng dẫn của mỗi giảng viên trong đợt không quá **7 đơn vị**.
- Mỗi sinh viên hướng dẫn chính tính 1 đơn vị; đồng hướng dẫn tính 0,5 đơn vị.
- Hai giới hạn trên phải cùng thỏa mãn.
- Giữ chỗ còn hiệu lực, đã phê duyệt và đang thực hiện đều chiếm tải. Một giữ chỗ được phê duyệt chỉ đổi trạng thái, không cộng thêm tải.
- Danh sách chờ không chiếm tải. Yêu cầu đồng thời tranh chỗ được xét theo thời điểm tiếp nhận hợp lệ của hệ thống; nếu bằng nhau, dùng thứ tự tiếp nhận duy nhất do hệ thống cấp.
- Giữ chỗ có hiệu lực 24 giờ kể từ khi cấp. Tại đúng thời điểm hết hạn, giữ chỗ không còn hiệu lực, trừ khi đã được gia hạn hợp lệ.
- Không có ngoại lệ vượt mức trong tình huống này.

Giảng viên GV-AN có chuyên môn phù hợp và được phép hướng dẫn trong toàn bộ thời gian của đợt. Tại 09:00 ngày 05/01/2027:

| Hồ sơ hiện có của GV-AN | Số sinh viên | Trạng thái |
|---|---:|---|
| Hướng dẫn chính đã phê duyệt | 4 | Còn hiệu lực |
| Hướng dẫn chính cho SV-05 | 1 | Giữ chỗ đến 09:00 ngày 06/01/2027 |
| Đồng hướng dẫn | 2 | Đang thực hiện |
| SV-06 trong danh sách chờ | 1 | Chưa được cấp chỗ |

SV-07 và SV-08 đều có lần đăng ký hợp lệ, không có người hướng dẫn chính khác và đã đủ điều kiện theo chương trình áp dụng cho khóa. Hai người gửi yêu cầu nhận GV-AN gần như đồng thời; hệ thống tiếp nhận hợp lệ SV-07 trước SV-08.

Hồ sơ kiểm chứng bổ sung cho ví dụ: SV-06, SV-07 và SV-08 thuộc khóa K2023, áp dụng chương trình **HM-CNTT-K2023-v1**, đăng ký học phần **KLTN-10** tại lớp học phần **KLTN-10-2701**, kỳ **HK2-2026-2027**, với các lần đăng ký tương ứng **DK-06**, **DK-07**, **DK-08**. Chương trình này yêu cầu hoàn thành PPNC-01 trước khi thực hiện khóa luận; SV-06 và SV-08 đã đạt, SV-07 có quyết định **CN-007** công nhận tín chỉ tương đương PPNC-01 đã có hiệu lực. Không lấy chương trình của khóa khác để xét lại điều kiện này.

HM-HD-2027.1 trong ví dụ còn yêu cầu không trùng lịch giữa buổi hướng dẫn bắt buộc và lớp học phần bắt buộc của sinh viên. Lịch hướng dẫn dự kiến của GV-AN là thứ Ba, 14:00–16:00; ba sinh viên trên không có xung đột tại thời điểm kiểm tra. Nếu lịch hoặc kết quả công nhận thay đổi trước khi cấp chỗ, phải kiểm tra lại, không chỉ dựa vào cờ “đủ điều kiện” cũ.

### 9.2. Cách tính trước khi xử lý yêu cầu

```text
Số sinh viên chính đang chiếm chỗ = 4 + 1 = 5.
Tải đang chiếm = 4 x 1 + 1 x 1 + 2 x 0,5 = 6.

Dư theo giới hạn sinh viên chính = 6 - 5 = 1 sinh viên.
Dư theo giới hạn tải = 7 - 6 = 1 đơn vị.
```

Hai sinh viên đồng hướng dẫn không làm số sinh viên chính tăng từ 5 lên 7. Họ vẫn làm tổng tải tăng thêm 1 đơn vị.

SV-06 chưa chiếm chỗ, nhưng vị trí trong danh sách chờ có ý nghĩa với quyền ưu tiên khi có chỗ được cấp.

### 9.3. Kết quả phụ thuộc quy tắc hàng chờ, không chỉ thời điểm gửi mới

Vì chính sách đã có danh sách chờ, cần chốt thêm một điều trước khi cấp chỗ đang dư: **người chờ có quyền ưu tiên trước yêu cầu mới hay chỉ được xét khi một chỗ đã chiếm được trả lại?**

Để hoàn chỉnh ví dụ, giả định quy tắc được cơ sở phê duyệt là: **mọi chỗ có thể cấp đều phải xét danh sách chờ trước yêu cầu mới; SV-06 là người chờ đầu tiên, hiện đủ điều kiện và đã xác nhận vẫn muốn nhận chỗ**.

Khi đó:

1. Chỗ còn dư được giữ cho SV-06 theo quy trình mời nhận chỗ.
2. Sau khi cấp giữ chỗ này, số sinh viên chính là 6 và tải là 7.
3. SV-07 và SV-08 không được cấp chỗ ngay; nếu còn nguyện vọng, họ vào danh sách chờ theo thứ tự tiếp nhận.
4. Việc SV-07 gửi trước SV-08 chỉ xác định thứ tự giữa hai yêu cầu mới, không được dùng để vượt SV-06.

Nếu SV-06 không đủ điều kiện tại thời điểm xét, hệ thống cần ghi lý do xử lý mục chờ theo chính sách rồi mới xét người tiếp theo. Không coi kết quả kiểm tra ở ngày đăng ký chờ là còn đúng mãi.

### 9.4. Giải phóng và cấp lại chỗ

Giả sử SV-06 đã hoàn tất phê duyệt, còn SV-05 không được gia hạn và chưa được phê duyệt khi giữ chỗ hết hạn lúc 09:00 ngày 06/01/2027:

```text
Sau khi giữ chỗ SV-05 hết hiệu lực:
Số sinh viên chính = 6 - 1 = 5.
Tải = 7 - 1 = 6.
```

SV-07 được xét tiếp trước SV-08 nếu vẫn đủ điều kiện và còn nguyện vọng. Khi cấp giữ chỗ cho SV-07, số sinh viên chính trở về 6 và tải trở về 7.

Nếu SV-05 và người phê duyệt cùng thao tác tại ranh giới hết hạn, hệ thống phải dùng cùng một quy tắc thời điểm có hiệu lực. Không được vừa coi chỗ SV-05 đã hết hạn để cấp cho SV-07, vừa xác nhận thành công phân công SV-05 trên chỗ cũ.

Một lần mở lại trang, gửi lại yêu cầu hoặc chạy lại thông báo hết hạn không được trừ hoặc cộng tải lần thứ hai.

### 9.5. Sổ quyết định đầu-cuối

Bổ sung mốc xử lý giả định: SV-06 được cấp giữ chỗ lúc 09:05 và được phê duyệt lúc 09:10 ngày 05/01/2027, trước khi hết hạn giữ chỗ của mình. Sổ dưới đây là đầu ra nghiệp vụ hoàn chỉnh cho nhánh đã chọn; các số là tải của **GV-AN** sau từng sự kiện, không cộng với bài tập GV-LAN ở cuối bài.

| Sự kiện / mã hồ sơ | Kết quả được lưu | Sinh viên chính | Tải | Căn cứ và liên kết |
|---|---|---:|---:|---|
| Đối soát đầu đợt | 4 phân công chính, GC-05 còn hạn, 2 đồng hướng dẫn | 5 | 6 | HM-HD-2027.1; phạm vi GV-AN, KLTN-2027-1 |
| Cấp GC-06 cho SV-06 lúc 09:05 ngày 05/01 | Giữ chỗ chính đến 09:05 ngày 06/01 | 6 | 7 | DK-06; người đứng đầu hàng chờ còn đủ điều kiện; HM-CNTT-K2023-v1 |
| Tiếp nhận YC-07 và YC-08 | Hai yêu cầu ở hàng chờ; YC-07 đứng trước YC-08 | 6 | 7 | DK-07/DK-08; lưu thứ tự tiếp nhận, không tạo chỗ giữ cho hàng chờ |
| Duyệt GC-06 thành PC-06 lúc 09:10 ngày 05/01 | Phân công chính được phê duyệt, kết thúc trạng thái giữ chỗ của cùng quan hệ | 6 | 7 | Quyết định QD-06 tham chiếu GC-06; không cộng tải mới |
| GC-05 hết hạn đúng 09:00 ngày 06/01 | Hết hiệu lực, giải phóng đúng 1 chỗ và 1 đơn vị | 5 | 6 | Không có gia hạn; lịch sử GC-05 còn nguyên |
| Xét YC-07 sau khi giải phóng GC-05 | Cấp GC-07, hết hạn sau 24 giờ kể từ thời điểm cấp; YC-08 tiếp tục chờ | 6 | 7 | Kiểm tra lại DK-07, CN-007, lịch và tư cách GV-AN; chuyển YC-07 khỏi hàng chờ hoạt động |

Mỗi kết quả cần lưu mã yêu cầu, người ra quyết định, thời điểm thực hiện và phiên bản căn cứ. Nếu SV-07 được duyệt trong hạn GC-07, chỉ chuyển GC-07 thành phân công chính thức; sổ tải vẫn là 6 sinh viên chính và 7 đơn vị, không tăng thành 7 và 8.

**Các tiêu chí chấp nhận cho sản phẩm mẫu:**

| Mã | Cho trước | Khi | Thì |
|---|---|---|---|
| AC-01 | SV-06 đứng đầu hàng chờ, còn đủ điều kiện, GV-AN còn 1 chỗ và 1 tải | YC-07/YC-08 được tiếp nhận | Cấp GC-06 trước; hai yêu cầu mới không vượt hàng và không chiếm tải |
| AC-02 | GC-06 còn hạn, đã tính 1 chỗ và 1 tải | Người có quyền phê duyệt | Có PC-06 liên kết GC-06, tải không thay đổi; gửi lại cùng lệnh không sinh phân công thứ hai |
| AC-03 | GC-05 hết hạn tại 09:00 ngày 06/01, không gia hạn | Có yêu cầu duyệt GC-05 đúng thời điểm đó | Không được duyệt trên giữ chỗ cũ; YC-07 chỉ được cấp sau kiểm tra lại, không tồn tại hai chủ sở hữu chỗ |
| AC-04 | YC-07 đứng đầu sau GC-05, nhưng phát sinh lịch lớp bắt buộc trùng buổi hướng dẫn | Xét cấp GC-07 | Không cấp chỗ chỉ vì còn tải; lưu lý do không đạt và xử lý mục chờ theo chính sách trước khi xét YC-08 |

AC-04 là nhánh ngoại lệ **thay thế** dòng cấp GC-07 của sổ, không phải một sự kiện cộng tiếp vào kết quả đã cấp. Nếu quy chế chưa quy định việc giữ hay loại người không còn đủ điều kiện khỏi hàng chờ, đơn vị phải chốt quy tắc đó trước khi vận hành, không cho hệ thống tự đoán.

**Vì sao chọn thiết kế này:**

1. Tách đầu sinh viên và tải quy đổi để không nhận sai khi chỉ một trong hai trần còn dư; sổ giải thích được từng số tổng.
2. Liên kết lần đăng ký, chương trình của khóa và quyết định công nhận để kiểm chứng điều kiện tiên quyết; một lần bảo vệ lại không tự sinh DK mới hay chỗ mới.
3. Tách hàng chờ khỏi giữ chỗ để bảo toàn thứ tự ưu tiên mà không làm mọi người chờ đều chiếm nguồn lực; giữ chỗ chuyển sang chính thức vẫn là cùng một cam kết tải.
4. Dùng ranh giới hết hạn và lịch sử thay vì xóa hồ sơ để xử lý tranh chấp; mọi lần xử lý lại cho cùng yêu cầu phải trả đúng kết quả đã xác lập.

## 10. Dữ liệu cần có để giải thích một quyết định

Không nhất thiết dùng đúng mô hình kỹ thuật dưới đây, nhưng thông tin nghiệp vụ cần tách được:

| Nhóm thông tin | Thành phần quan trọng |
|---|---|
| Đối tượng học tập | Sinh viên, chương trình áp dụng cho khóa, học phần, lớp học phần, lần đăng ký, đợt thực hiện. |
| Người hướng dẫn | Định danh, đơn vị, chuyên môn, vai trò được phép, thời gian sẵn sàng và căn cứ xác nhận. |
| Phân công | Mã phân công, sinh viên/nhóm, đề tài, người hướng dẫn, vai trò, thời hạn và trạng thái. |
| Hạn mức | Phạm vi, đơn vị tính, giá trị cơ bản, phiên bản chính sách và cách tính tải. |
| Giữ chỗ/danh sách chờ | Mã yêu cầu, thời điểm tiếp nhận, thứ tự ưu tiên, hạn giữ chỗ và kết quả xử lý. |
| Ngoại lệ/quyết định | Người có quyền, căn cứ, giới hạn được nới, đối tượng và thời hạn. |
| Lịch sử | Sự kiện tạo, duyệt, từ chối, đổi, gia hạn, kết thúc; người thực hiện và lý do. |

Báo cáo hạn mức nên cho phép truy ngược từ con số tổng tới các phân công tạo nên con số đó. Nếu tổng tải là 7 nhưng danh sách chi tiết chỉ giải thích được 6, cần xử lý sai lệch trước khi tiếp tục phân công.

Không dùng số đếm lưu rời rạc làm sự thật duy nhất mà thiếu khả năng đối chiếu với hồ sơ gốc. Sau điều chỉnh dữ liệu hoặc nhập dữ liệu cũ, cần có cơ chế phát hiện đếm trùng, hồ sơ không có thời hạn và phân công thiếu căn cứ.

Quyền xem phải phù hợp: sinh viên cần biết kết quả và khả năng còn chỗ theo chính sách công bố, nhưng không mặc nhiên được xem hồ sơ cá nhân của toàn bộ sinh viên mà giảng viên đang hướng dẫn.

## Checklist nghiệm thu

### 11.1. Đối chiếu trước khi đưa quy trình vào vận hành

- [ ] Từ chối ca người hướng dẫn đủ chuyên môn nhưng hết hạn tư cách; lưu căn cứ kiểm tra tư cách còn hiệu lực.
- [ ] Xét sinh viên khóa cũ bằng chương trình của khóa cũ; lưu căn cứ đạt tiên quyết hoặc quyết định công nhận tín chỉ và kiểm tra lịch bắt buộc.
- [ ] Kiểm thử đề tài nhóm ba sinh viên chiếm ba chỗ nếu chính sách đếm theo sinh viên; không dùng số đề tài thay số người.
- [ ] Đối soát hai hồ sơ hành chính của cùng phân công không bị đếm hai lần; gửi lại cùng yêu cầu trả kết quả cũ.
- [ ] Kiểm thử giữ chỗ còn hạn chiếm tải đúng một lần, chuyển sang đã duyệt không tăng thêm.
- [ ] Kiểm thử tại đúng thời điểm hết hạn: trả đúng lượng tải, không đồng thời duyệt giữ chỗ cũ và cấp chỗ đó cho người khác.
- [ ] Cho hai yêu cầu tranh chỗ cuối; chỉ một yêu cầu thành công theo thứ tự ưu tiên, yêu cầu còn lại không được lưu là đã nhận.
- [ ] Kiểm tra đồng thời giới hạn toàn cơ sở, giới hạn đơn vị, trần sinh viên và trần tải; ngoại lệ cho một trần không tự nới các trần khác.
- [ ] Mô phỏng đổi người hướng dẫn thất bại; phân công nguồn vẫn còn, hồ sơ bàn giao và lịch sử không bị ghi đè.
- [ ] Mô phỏng gia hạn qua kỳ và bảo vệ lại/phúc khảo: tải không tự biến mất hoặc tăng thêm nếu không có quyết định thay đổi phân công.
- [ ] Xét hàng chờ theo quy tắc công bố, kiểm tra lại điều kiện và nguyện vọng; xác nhận mục chờ chưa được cấp chỗ không chiếm tải.
- [ ] Truy từ báo cáo tổng về từng hồ sơ, phiên bản chính sách và ngoại lệ; kiểm tra sinh viên không xem được hồ sơ riêng của các sinh viên khác.

### 11.2. Ví dụ kiểm tra dưới dạng tình huống

```text
Cho trước:
- GV-BINH còn 1 chỗ hướng dẫn chính và 1 đơn vị tải.
- Không có danh sách chờ ưu tiên.
- Hai yêu cầu hợp lệ cạnh tranh chỗ đó.

Khi:
- Cả hai được xử lý đồng thời.

Thì:
- Chỉ một yêu cầu nhận được chỗ.
- Yêu cầu còn lại nhận kết quả hết chỗ hoặc vào hàng chờ theo chính sách.
- Số sinh viên chính và tải không vượt trần.
- Mỗi yêu cầu gửi lại nhận đúng kết quả đã xác lập của chính nó.
```

Một trường hợp bổ sung cần kiểm tra riêng: giữ chỗ hết hạn đồng thời với phê duyệt. Kết quả phải phù hợp quy tắc hiệu lực đã chốt, không có hai chủ sở hữu cho cùng một chỗ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Đếm một nhóm ba sinh viên thành một chỗ | Nhầm đề tài với đơn vị hạn mức; báo còn tải dù đã đủ người | Sai: 1 đề tài = 1 sinh viên. Đúng: đếm ba sinh viên duy nhất khi chính sách giới hạn theo người, rồi tính tải theo từng vai trò. |
| Thấy còn chỗ chính nên duyệt dù tải quy đổi đã gần trần | Chỉ kiểm tra số người; đồng hướng dẫn bị bỏ khỏi tải | Kiểm tra cả hai trần. Với 5 chính và 3 đồng hướng dẫn hệ số 0,5, tải là 6,5; thêm 1 chính thành 7,5 nên không đạt trần 7. |
| Không tính giữ chỗ vì “chưa duyệt”; khi duyệt lại cộng thêm một lượt | Không xác định trạng thái chiếm tải; lúc thiếu đếm, lúc đếm trùng | Gắn cùng quan hệ nghiệp vụ xuyên suốt giữ chỗ → phê duyệt; giữ chỗ còn hạn tính một lần và chỉ đổi trạng thái khi duyệt. |
| Hai yêu cầu cùng thành công ở chỗ cuối | Quyết định dựa trên số dư cũ hoặc bỏ qua hàng chờ; vượt mức và tranh chấp quyền ưu tiên | Xét hàng chờ trước theo HM-HD-2027.1, kiểm tra và cấp chỗ nhất quán; giữ kết quả theo mã yêu cầu để gửi lại không cấp trùng. |
| Xét sinh viên bằng chương trình mới nhất; bỏ qua quyết định công nhận tín chỉ | Không gắn điều kiện với khóa và phiên bản; sinh viên bị từ chối hoặc nhận sai | Dùng HM-CNTT-K2023-v1 cho khóa K2023, đối chiếu CN-007 còn hiệu lực; kiểm tra lại tiên quyết và lịch bắt buộc tại thời điểm xét. |
| Ghi đè tên hướng dẫn khi đổi hoặc tạo phân công mới cho mọi lần bảo vệ lại | Nhầm thay đổi trách nhiệm với lần đánh giá; mất lịch sử hoặc tăng tải giả | Lưu phân công nguồn, thời điểm bàn giao và phân công nhận; chỉ tạo quan hệ mới khi có quyết định, không suy ra từ lần thi hay phúc khảo. |
| Xóa giữ chỗ hết hạn và trừ tải mỗi lần tác vụ chạy | Dùng xóa hồ sơ thay sự kiện kết thúc; không kiểm soát xử lý lại, dẫn tới tải âm hoặc cấp dư | Giữ lịch sử với thời điểm hết hiệu lực; giải phóng đúng một lần và đối soát báo cáo với các quan hệ còn chiếm tải. |

## Bài thực hành

### Dữ kiện chung cho bài 1–4

Áp dụng cùng cách tính của HM-HD-2027.1 tại cơ sở Hòa Minh cho GV-LAN, không xét dữ liệu GV-AN. Không có danh sách chờ và không có ngoại lệ. Các điều kiện học vụ, tư cách và lịch bắt buộc đã được kiểm tra đạt, trừ nội dung mà từng đề yêu cầu kiểm chứng.

GV-LAN hiện có:

- 5 sinh viên hướng dẫn chính đã phê duyệt.
- 2 sinh viên đồng hướng dẫn đang thực hiện.
- 1 giữ chỗ đồng hướng dẫn cho một sinh viên, còn hiệu lực.
- Tất cả thuộc cùng đợt và được tính tải.

Các yêu cầu sau **độc lập**, đều được xét từ dữ kiện ban đầu:

1. **Tính khả năng nhận thêm:** Một sinh viên đủ điều kiện xin GV-LAN hướng dẫn chính. Tính số chính và tải trước/sau dự kiến; kết luận được cấp chỗ hay không và chỉ ra trần quyết định kết quả.
2. **Kiểm chứng trạng thái chiếm tải:** Người xử lý muốn bỏ qua giữ chỗ đồng hướng dẫn vì chưa được phê duyệt, rồi nhận sinh viên chính mới. Viết kết quả đúng, chỉ ra sai lệch tải nếu làm theo đề xuất và một tiêu chí kiểm tra khi giữ chỗ được phê duyệt.
3. **Xử lý ranh giới hết hạn:** Giữ chỗ đồng hướng dẫn hết hiệu lực lúc 10:00 ngày 07/01/2027, không gia hạn. Yêu cầu hướng dẫn chính được xử lý đúng lúc 10:00. Tính tải sau hết hạn, sau cấp mới; nêu kết quả của lệnh duyệt giữ chỗ cũ đồng thời và cách tránh giải phóng tải hai lần.
4. **Thiết kế thay thế nhất quán:** Một sinh viên đồng hướng dẫn đang thực hiện được thay bằng sinh viên khác cùng vai trò trong cùng thời hạn; việc thay thế được phép và có phê duyệt. Tính tải cuối cùng và mô tả hồ sơ trước/sau, thời điểm hiệu lực và kết quả nếu tạo phân công nhận thất bại. Chỉ xét hạn mức, các điều kiện khác đã đạt.

### Bài 5. Tổng hợp điều kiện học vụ và hàng chờ

Tình huống độc lập tại Hòa Minh, vẫn dùng HM-HD-2027.1: GV-MAI có 5 sinh viên chính, không có đồng hướng dẫn hoặc giữ chỗ, nên tải là 5. SV-A đứng đầu hàng chờ, SV-B đứng thứ hai. Cả hai có lần đăng ký KLTN-10 hợp lệ trong đợt, chưa có phân công chính khác; GV-MAI đủ tư cách. Đối với bài này, quy tắc xử lý hàng chờ được phê duyệt bổ sung: người không còn đủ điều kiện được chuyển sang “tạm chưa đủ điều kiện”, không cản xét người tiếp theo; muốn quay lại phải được kiểm tra và tiếp nhận lại theo thứ tự mới, không tự lấy chỗ của người đã nhận.

SV-A khóa K2023 áp dụng HM-CNTT-K2023-v1, cần PPNC-01, đã có quyết định công nhận tín chỉ còn hiệu lực. Nhưng lớp bắt buộc của SV-A trùng buổi hướng dẫn thứ Ba 14:00–16:00, chưa có phương án lịch khác được duyệt. SV-B khóa K2024 áp dụng HM-CNTT-K2024-v1, cần PPNC-02, đã đạt và không trùng lịch. Không có yêu cầu đang xử lý khác.

Đầu ra: lập bảng quyết định cho từng sinh viên gồm chương trình/căn cứ tiên quyết, lịch, kết quả hàng chờ, số chính và tải sau quyết định; viết hai tiêu chí chấp nhận cho việc kiểm tra lại khi cấp chỗ và khi SV-A quay lại sau khi sửa lịch.

<details>
<summary>Đáp án gợi ý bài thực hành 1–5</summary>

Tại trạng thái ban đầu của **bài 1–4**:

```text
Số sinh viên chính = 5.
Tổng tải = 5 x 1 + 2 x 0,5 + 1 x 0,5 = 6,5.
```

1. **Không đủ tải:** nhận thêm một sinh viên chính tạo số sinh viên chính 6, vẫn trong trần, nhưng tải thành 7,5, vượt 7. Không được cấp chỗ.
2. **Không được tự bỏ giữ chỗ:** chính sách quy định giữ chỗ còn hiệu lực chiếm tải. Chưa phê duyệt không phải căn cứ để loại khỏi phép tính. Làm sai sẽ báo tải 6 thay vì 6,5 và nhận nhầm sinh viên chính vì dự kiến thành 7. Đúng là vẫn 6,5, thêm chính thành 7,5 nên không cấp; duyệt giữ chỗ đồng hướng dẫn chỉ đổi trạng thái, tải vẫn 6,5 và số chính vẫn 5.
3. **Có thể cấp xét riêng về hạn mức:** tại đúng 10:00, giữ chỗ hết hiệu lực làm tải còn 6; nhận một sinh viên chính tạo số sinh viên chính 6, tải 7. Quyết định còn phải qua quy trình phê duyệt. Lệnh duyệt giữ chỗ cũ không thành công trên chỗ đã hết hạn. Lưu sự kiện hết hiệu lực và kết quả xử lý để tác vụ chạy lại không trừ thêm 0,5; không vừa duyệt chỗ cũ vừa cấp chỗ mới.
4. **Không tăng tải sau thay thế:** kết thúc một phân công đồng hướng dẫn và tạo phân công thay thế tương ứng làm tải sau thay đổi vẫn là 6,5, số sinh viên chính vẫn là 5. Việc thay thế phải nhất quán và giữ lịch sử, không để hai quan hệ cùng chiếm tải ngoài giai đoạn chuyển tiếp được phê duyệt. Lưu phân công nguồn, phân công nhận, quyết định và thời điểm bàn giao; nếu tạo phân công nhận thất bại thì thay thế chưa có hiệu lực, nguồn vẫn giữ trách nhiệm và 0,5 tải của mình.
5. **Cấp chỗ cho SV-B, không bỏ qua điều kiện lịch của SV-A:**

   | Sinh viên | Kiểm tra theo chương trình của khóa | Kiểm tra lịch | Quyết định | Số chính / tải sau bước xét |
   |---|---|---|---|---|
   | SV-A | K2023-v1, PPNC-01 được đáp ứng bởi quyết định công nhận còn hiệu lực | Trùng buổi bắt buộc, chưa có lịch khác được duyệt | Chuyển mục chờ sang tạm chưa đủ điều kiện; không giữ chỗ | 5 / 5 |
   | SV-B | K2024-v1, đã đạt PPNC-02 | Không trùng | Cấp giữ chỗ chính có hạn 24 giờ; ra khỏi hàng chờ hoạt động | 6 / 6 |

   Tiêu chí 1: Cho trước SV-B đứng tiếp theo và dữ liệu đã kiểm tra từ trước, khi cấp chỗ phải kiểm tra lại DK, chương trình của khóa, lịch, tư cách GV-MAI và hạn mức hiện tại; chỉ cấp nếu tất cả còn đạt, vì hàng chờ không bảo đảm điều kiện còn nguyên. Tiêu chí 2: Khi SV-A đã sửa lịch, phải kiểm tra lại và tiếp nhận lại theo thứ tự mới; không hủy chỗ SV-B để trả thứ tự cũ cho SV-A. Tuy tải 6 còn thấp hơn 7, trần 6 sinh viên chính đã đầy nên SV-A chưa được cấp thêm chỗ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không thể dùng duy nhất cặp mã sinh viên và mã học phần làm khóa nghiệp vụ cho mọi phân công?
2. Hai giảng viên đồng hướng dẫn cùng một nhóm có nhất thiết chia đôi một tải chung không? Cần xác minh dữ liệu chính sách nào?
3. Danh sách chờ và giữ chỗ khác nhau thế nào về quyền được nhận và thời điểm chiếm tải?
4. Tại sao một ngoại lệ cho phép sinh viên chính thứ bảy chưa đủ để quyết định nhận người đó?
5. Phúc khảo đổi kết quả từ chưa đạt sang đạt có tự kết thúc hoặc tạo mới quan hệ hướng dẫn không? Vì sao?
6. Chính sách mới giảm trần giữa đợt có cho phép hệ thống tự hủy những phân công đang vượt trần mới không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Không đủ vì một học phần có thể có nhiều lớp mở, nhiều lần đăng ký khi học lại và nhiều đợt thực hiện. Phân công cần nhận diện lần đăng ký và đợt cụ thể; ngược lại, một lần đánh giá lại không mặc nhiên là lần đăng ký mới.
2. Không nhất thiết. Phải xác minh đơn vị tính theo người/nhóm/đề tài, hệ số theo vai trò và hoạt động, thời hạn và phạm vi hạn mức. Tổng hệ số của hai người không mặc nhiên bằng 1, nếu giả định sai sẽ tính sai khả năng nhận thêm.
3. Hàng chờ ghi thứ tự được xét, trong mô hình này chưa chiếm tải và chưa bảo đảm chỗ. Giữ chỗ là cam kết tạm thời có hạn, đã chiếm tải theo chính sách; chỉ trở thành phân công chính thức khi đáp ứng điều kiện phê duyệt trong hạn.
4. Vì trần đầu sinh viên và tải là hai điều kiện độc lập; còn có giới hạn toàn cơ sở/đơn vị, điều kiện người hướng dẫn, học vụ và lịch. Ngoại lệ chỉ nới đúng phạm vi được phê duyệt, không vô hiệu toàn bộ quy tắc.
5. Không. Phúc khảo thay kết quả của lần đánh giá; trách nhiệm hướng dẫn chỉ thay khi chính sách và quyết định học vụ có hiệu lực yêu cầu. Tự thay quan hệ sẽ tạo tải giả hoặc chấm dứt trách nhiệm khi chưa có bàn giao.
6. Không được tự suy ra như vậy. Phải có quy tắc chuyển tiếp của cơ sở cho phân công cũ và dùng đúng phiên bản tại từng quyết định; giữ lịch sử giúp giải thích quyết định cũ từng hợp lệ và xác định cách xử lý tiếp theo.

</details>

## 13. Kết luận

Phân công người hướng dẫn là quản lý trách nhiệm và nguồn lực học thuật có thời hạn. Mô hình đúng phải gắn sinh viên với lần đăng ký, đợt thực hiện và chương trình áp dụng cho khóa; gắn người hướng dẫn với vai trò, điều kiện và phạm vi hạn mức.

Ba nguyên tắc cần giữ xuyên suốt:

1. **Định nghĩa đúng đại lượng:** số sinh viên, số đề tài và tải quy đổi không thay thế cho nhau.
2. **Ra quyết định nhất quán:** giữ chỗ, hàng chờ, đổi người và tranh chỗ cuối đều phải tuân cùng chính sách và dữ liệu còn hiệu lực.
3. **Giải thích được lịch sử:** mọi phân công, ngoại lệ và thay đổi có căn cứ, thời hạn và phiên bản chính sách của cơ sở đào tạo cụ thể.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tìm căn cứ theo **đúng trình độ đào tạo** và đối chiếu với quy chế nội bộ, không phải căn cứ cho định mức 6 sinh viên/7 đơn vị giả định của Hòa Minh. Tra đúng bản văn, văn bản sửa đổi và quy định chuyển tiếp áp dụng cho cơ sở, khóa, đợt đang phân tích; không chuyển định mức hướng dẫn của sau đại học sang khóa luận đại học.

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học**. Tra cứu khung quản lý học phần, đăng ký học tập, đánh giá và công nhận kết quả để xác định mối liên hệ giữa lần đăng ký khóa luận với quyết định học vụ. Cổng chính thức để tra theo số văn bản: [Bộ Giáo dục và Đào tạo](https://moet.gov.vn/).
2. **Bộ Giáo dục và Đào tạo, Thông tư 23/2021/TT-BGDĐT ban hành Quy chế tuyển sinh và đào tạo trình độ thạc sĩ**. Tra cứu phần người hướng dẫn, luận văn và tổ chức đào tạo khi mô hình được mở rộng cho thạc sĩ; phân biệt điều kiện theo trình độ, không áp vào sinh viên đại học. Cổng chính thức: [Bộ Giáo dục và Đào tạo](https://moet.gov.vn/).
3. **Bộ Giáo dục và Đào tạo, Thông tư 18/2021/TT-BGDĐT ban hành Quy chế tuyển sinh và đào tạo trình độ tiến sĩ**. Tra cứu quy định người hướng dẫn nghiên cứu sinh và phạm vi giới hạn hướng dẫn để đối chiếu cách mô hình hóa nhiều vai trò, thời gian và đối tượng tính; chỉ sử dụng cho bối cảnh tiến sĩ phù hợp. Cổng chính thức: [Bộ Giáo dục và Đào tạo](https://moet.gov.vn/).
