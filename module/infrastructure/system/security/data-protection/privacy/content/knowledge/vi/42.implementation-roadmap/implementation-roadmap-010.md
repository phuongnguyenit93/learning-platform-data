# Bài tập tổng hợp Data Protection Privacy

Bài tập này yêu cầu thiết kế và chứng minh một phương án bảo vệ quyền riêng tư cho một luồng xử lý dữ liệu hoàn chỉnh. Người học cần nối mục đích nghiệp vụ với dữ liệu được thu, cách sử dụng, thông báo, quyền truy cập, chia sẻ, lưu giữ, xóa và quyền của cá nhân.

Sản phẩm cuối cùng không phải một danh sách công cụ bảo mật. Đó là một hồ sơ quyết định có thể được người làm sản phẩm, kỹ thuật và vận hành cùng sử dụng để triển khai, kiểm tra và theo dõi rủi ro còn lại.

Toàn bộ tổ chức, tài khoản và dữ liệu trong đề là giả lập. Không đưa dữ liệu cá nhân thật vào bản nộp, môi trường thực hành hoặc công cụ kiểm thử. Các thời hạn vận hành do người học đề xuất là lựa chọn thiết kế cho tình huống, không phải thời hạn pháp lý chung.

## 1. Mục tiêu và cách thực hiện

Sau bài tập, người học cần chứng minh được khả năng:

- Phân biệt mục đích chính với mục đích bổ sung và xác định dữ liệu tối thiểu cho từng mục đích.
- Tìm rủi ro đối với cá nhân, kể cả khi không có truy cập trái phép.
- Áp dụng Privacy by Design vào API, báo cáo, sự kiện và tác vụ nền.
- Thiết kế thông báo, lựa chọn và việc thực hiện quyền gắn với xử lý thực tế.
- Đề xuất và kiểm chứng cơ chế lưu giữ, xóa và quản lý bản sao.
- Sàng lọc nhu cầu đánh giá tác động quyền riêng tư, ghi nhận quyết định và rủi ro còn lại.

Có thể thực hiện cá nhân hoặc theo nhóm. Nếu làm theo nhóm, nên phân vai sản phẩm, kỹ thuật, vận hành và người phản biện để kiểm tra các giả định từ nhiều góc nhìn. Đây là một hình thức tổ chức bài tập; một người vẫn có thể lần lượt đóng các vai.

Không cần xây dựng một ứng dụng hoàn chỉnh. Bản thiết kế, mô hình dữ liệu tối thiểu và các phép kiểm chứng có thể được thể hiện bằng tài liệu, sơ đồ, mã giả hoặc một chương trình nhỏ. Nếu triển khai mã, cần làm rõ phần nào chạy được và phần nào mới là đề xuất.

## 2. Bối cảnh: nền tảng học tập LearnBridge

LearnBridge là một nền tảng giả lập cung cấp khóa học cho người dùng thuộc các tổ chức đối tác. Hai tổ chức trong bài tập là `ORG-A` và `ORG-B`. Mỗi người học thuộc một tổ chức trong phạm vi tình huống này.

Các chức năng đang có:

1. Người học đăng nhập, tham gia khóa học và xem tiến độ của mình.
2. Nền tảng gửi thông báo cần thiết để vận hành khóa học qua một nhà cung cấp gửi thư.
3. Nhân viên hỗ trợ xử lý yêu cầu khi người học gặp lỗi.
4. Hệ thống ghi sự kiện sử dụng để vận hành và phân tích mức sử dụng dịch vụ.

Sản phẩm sắp bổ sung:

- Báo cáo tiến độ hằng tuần cho người phụ trách đào tạo của mỗi đối tác.
- Gợi ý khóa học bổ sung dựa trên hành vi học.
- Chức năng tiếp nhận và theo dõi yêu cầu xem, sửa hoặc xóa dữ liệu của cá nhân.

Trong bản thiết kế ban đầu, nhóm sản phẩm dự định dùng cùng một bản ghi hồ sơ đầy đủ cho tất cả các chức năng. Báo cáo đối tác sẽ được gửi dưới dạng tệp, còn sự kiện học tập được sao chép vào kho phân tích. Chưa có danh mục thời hạn lưu thống nhất.

### 2.1. Các điều kiện nghiệp vụ đã biết

| Điều kiện | Nội dung |
| --- | --- |
| Mục đích xem tiến độ | Người học cần biết mình đã hoàn thành phần nào để tiếp tục học |
| Mục đích báo cáo chương trình | Đối tác cần biết mức sử dụng và tỷ lệ hoàn thành chương trình đã tài trợ |
| Hỗ trợ cá nhân | Có thể cần xem dữ liệu cụ thể khi có yêu cầu hỗ trợ được xác minh |
| Thông báo vận hành | Gửi nội dung liên quan trực tiếp đến việc sử dụng khóa học |
| Gợi ý bổ sung | Là tính năng riêng; cần đánh giá dữ liệu, điều kiện xử lý và lựa chọn thích hợp |
| Phân quyền | Người phụ trách `ORG-A` không được xem dữ liệu của `ORG-B` |
| Quyền của cá nhân | Phải có cách tiếp nhận, xác minh phù hợp và điều phối yêu cầu đến nơi liên quan |
| Phụ thuộc bên ngoài | Có nhà cung cấp gửi thư và hệ thống nhận báo cáo của đối tác |

Đề chưa xác định luật, khu vực hoạt động hoặc vai trò pháp lý cuối cùng của các bên. Người học phải ghi các thông tin cần làm rõ và người cần quyết định, thay vì tự khẳng định một cơ sở xử lý hoặc vai trò áp dụng cho mọi luồng. Những điểm chưa rõ không ngăn việc thiết kế các biện pháp giảm dữ liệu và giới hạn truy cập ngay từ đầu.

### 2.2. Danh mục dữ liệu ban đầu

| Nhóm dữ liệu | Trường dự kiến | Vấn đề cần xem xét |
| --- | --- | --- |
| Tài khoản | `learnerId`, `organizationId`, tên hiển thị, địa chỉ liên hệ | Trường nào cần cho đăng nhập, hiển thị và gửi thông báo? |
| Tiến độ | `courseId`, trạng thái hoàn thành, điểm kiểm tra, thời điểm cập nhật | Ai cần xem từng trường và mức chi tiết nào? |
| Hành vi | Thời điểm mở bài, thời lượng, thiết bị, địa chỉ mạng | Có cần thu toàn bộ cho từng mục đích không? |
| Hỗ trợ | Nội dung yêu cầu và ghi chú của nhân viên | Người dùng có thể tự đưa thêm dữ liệu ngoài dự kiến không? |
| Lựa chọn | Trạng thái của từng lựa chọn, phiên bản thông tin liên quan, thời điểm thay đổi | Có đủ để áp dụng và giải thích lựa chọn không? |
| Báo cáo | Bản xuất theo kỳ, người tạo, người nhận | Có thể tổng hợp hoặc loại bớt định danh không? |
| Vận hành | Log, trace, hàng đợi lỗi, bản sao lưu | Các bản sao này có mục đích và thời hạn riêng không? |

Mã tài khoản hoặc tổ chức không tự làm dữ liệu trở thành ẩn danh. Trong hệ thống thực tế, nếu có thể liên kết chúng với cá nhân thì cần tiếp tục quản lý rủi ro liên quan.

## 3. Những điểm yếu được cài vào đề

Nhóm phát triển cung cấp mô tả hiện trạng sau. Đây là các giả thiết của bài tập, không phải hướng dẫn triển khai:

```text
GET /learners/{learnerId}/progress
    trả về toàn bộ hồ sơ cộng với tiến độ;
    chỉ kiểm tra người gọi đã đăng nhập.

POST /reports/weekly
    tạo tệp chứa tên, liên hệ, điểm và lịch sử từng lần mở bài;
    gửi tệp theo danh sách người nhận cấu hình trong tác vụ.

Sự kiện LearningActivity
    sao chép toàn bộ hồ sơ người học vào payload;
    nhiều consumer có thể đọc cùng topic.

Log hỗ trợ
    ghi toàn bộ request và response để dễ tìm lỗi.

Xóa tài khoản
    đặt accounts.deleted = true;
    chưa có bước xử lý kho phân tích, cache hoặc bản xuất.

Khôi phục
    bản sao lưu có thể đưa dữ liệu cũ trở lại;
    chưa có bước đối chiếu với các quyết định sửa hoặc xóa.
```

Không mặc định rằng mọi điểm yếu có cùng mức rủi ro. Người học cần phân tích ai có thể bị ảnh hưởng, dữ liệu nào và hậu quả nào có thể xảy ra. Một điểm kỹ thuật nhỏ có thể gây hậu quả lớn nếu nó mở toàn bộ hồ sơ cho người ngoài phạm vi.

## 4. Bộ dữ liệu giả lập tối thiểu

Tạo bộ dữ liệu có ít nhất các chủ thể sau. Các mã chỉ dùng để thực hành, không gắn với người thật.

| Mã | Tổ chức | Vai trò trong phép thử |
| --- | --- | --- |
| `U-101` | `ORG-A` | Người học có dữ liệu tiến độ và một yêu cầu hỗ trợ |
| `U-102` | `ORG-A` | Người học đã tắt tính năng gợi ý bổ sung |
| `U-201` | `ORG-B` | Người học dùng để kiểm tra truy cập chéo tổ chức |
| `M-A` | `ORG-A` | Người phụ trách đào tạo của đối tác A |
| `M-B` | `ORG-B` | Người phụ trách đào tạo của đối tác B |
| `S-01` | Nội bộ | Nhân viên hỗ trợ có phạm vi nhiệm vụ được giới hạn |

Bổ sung các tình huống dữ liệu:

- Một nhóm báo cáo chỉ có một người hoàn thành trong kỳ.
- Một bản ghi đã hết thời hạn lưu do người học đề xuất.
- Một yêu cầu xóa đã hoàn tất ở cơ sở dữ liệu chính nhưng chưa xử lý ở kho tìm kiếm hoặc phân tích.
- Một tác vụ gợi ý được đưa vào hàng đợi trước khi `U-102` thay đổi lựa chọn.
- Một bản sao lưu tạo trước yêu cầu xóa của `U-101`.
- Một bản ghi log lỗi chứa payload giả lập quá rộng.

Nếu dùng tên hoặc địa chỉ liên hệ giả, đánh dấu rõ đó là dữ liệu tổng hợp. Không cần tạo số điện thoại, giấy tờ hoặc thông tin nhạy cảm giống dữ liệu thật để làm bài. Chỉ tạo các trường phục vụ phép thử.

## 5. Nhiệm vụ A — Chốt mục đích và giảm dữ liệu

Lập một bảng cho từng hoạt động, tối thiểu gồm: xem tiến độ cá nhân, báo cáo chương trình, hỗ trợ, thông báo vận hành, gợi ý bổ sung và giám sát kỹ thuật.

| Hoạt động | Kết quả cần đạt | Dữ liệu tối thiểu | Không cần thu hoặc chia sẻ | Người nhận |
| --- | --- | --- | --- | --- |
| Xem tiến độ cá nhân | Người học tiếp tục đúng phần đang học | Điền theo phân tích | Điền theo phân tích | Người học có quyền |
| Báo cáo chương trình | Đánh giá mức sử dụng chương trình | Điền theo phân tích | Điền theo phân tích | Người phụ trách đúng đối tác |
| Hỗ trợ | Giải quyết một vấn đề xác định | Điền theo phân tích | Điền theo phân tích | Nhân viên theo nhiệm vụ |

Cần trả lời thêm:

1. Mục đích nào có thể đạt được bằng dữ liệu tổng hợp hoặc ít chi tiết hơn?
2. Trường nào đang được dùng vì tiện triển khai chứ chưa có nhu cầu rõ?
3. Dữ liệu nào phát sinh hoặc suy luận dù không được người dùng trực tiếp nhập?
4. Nếu đổi mục đích sử dụng, cần điểm xem xét và quyết định nào trước khi mở luồng mới?
5. Thông tin nào còn thiếu để xác định điều kiện xử lý và trách nhiệm giữa các bên?

**Đầu ra A:** bảng mục đích – dữ liệu và nhật ký giả định. Mỗi giả định phải có lý do, tác động nếu sai và người hoặc nguồn cần xác minh. Không tự dùng một lựa chọn đồng ý chung cho mọi hoạt động để đóng toàn bộ câu hỏi về điều kiện xử lý.

## 6. Nhiệm vụ B — Vẽ luồng và kiểm kê bản sao

Vẽ một sơ đồ từ người học đến các nơi lưu hoặc nhận dữ liệu. Sơ đồ phải thể hiện:

- Ứng dụng chính, cơ sở dữ liệu và cache.
- Hàng đợi hoặc cơ chế sự kiện.
- Kho phân tích, báo cáo và tệp tạm.
- Log, hệ thống theo dõi lỗi và công cụ hỗ trợ.
- Nhà cung cấp gửi thư và đối tác nhận báo cáo.
- Bản sao lưu và đường khôi phục.

Với mỗi mũi tên, ghi dữ liệu hoặc nhóm trường, mục đích và bên chịu trách nhiệm vận hành. Với mỗi nơi lưu, ghi định danh dùng để tìm dữ liệu của một người và cơ chế cập nhật hoặc xóa liên quan.

Nếu không biết dữ liệu có được sao chép tiếp ở phía người nhận hay không, phải ghi đó là điểm cần làm rõ. Không để sơ đồ kết thúc ở chữ “bên thứ ba” mà không có mô tả trách nhiệm.

**Đầu ra B:** sơ đồ và danh mục nơi lưu. Người khác phải có thể dùng chúng để đi theo một yêu cầu sửa hoặc xóa mà không phải đoán các hệ thống phụ.

## 7. Nhiệm vụ C — Đánh giá rủi ro và chọn biện pháp

Viết ít nhất sáu kịch bản rủi ro. Tối thiểu hai kịch bản phải không bắt nguồn từ truy cập trái phép, chẳng hạn dùng đúng quyền nhưng chia sẻ quá chi tiết hoặc giữ dữ liệu quá lâu.

Mẫu diễn đạt:

> Do **nguyên nhân**, trong **luồng xử lý**, **sự kiện** có thể xảy ra với **nhóm người**, dẫn đến **tổn hại cụ thể**.

Sử dụng cấu trúc:

| Mã | Kịch bản tổn hại | Hậu quả | Khả năng | Biện pháp hiện có | Độ tin cậy |
| --- | --- | --- | --- | --- | --- |
| R-01 | Điền theo phân tích | Nêu mức và lý do | Nêu mức và lý do | Chỉ ghi biện pháp có thật trong đề hoặc đã đề xuất rõ | Nêu phần còn thiếu bằng chứng |

Phải giải thích thang đánh giá mà mình dùng. Không cần một công thức số học nếu chưa có cơ sở; quan trọng là đánh giá nhất quán và không bỏ qua hậu quả nghiêm trọng chỉ vì tần suất chưa rõ.

Với mỗi rủi ro, chọn hướng xử lý: bỏ hoặc thu hẹp hoạt động, giảm rủi ro bằng thay đổi thiết kế, làm rõ trách nhiệm với bên liên quan, hoặc đưa phần còn lại đến người có thẩm quyền quyết định. Mỗi rủi ro cần ít nhất một biện pháp tác động vào nguyên nhân.

**Đầu ra C:** sổ rủi ro và kế hoạch xử lý có người phụ trách, thứ tự ưu tiên, tiêu chí nghiệm thu và rủi ro còn lại dự kiến. Phân biệt rõ mức hiện tại với mức dự kiến sau biện pháp; chưa kiểm chứng thì chưa khẳng định đã giảm.

## 8. Nhiệm vụ D — Thiết kế lại hợp đồng dữ liệu và truy cập

Đề xuất đầu vào, đầu ra và kiểm tra quyền cho ba luồng:

1. Người học đọc tiến độ của chính mình.
2. Người phụ trách xem báo cáo của đúng tổ chức.
3. Nhân viên hỗ trợ xem dữ liệu cần thiết cho một yêu cầu cụ thể.

Không chỉ mô tả tên vai trò. Hãy chỉ ra cách liên kết người gọi với đối tượng dữ liệu, phạm vi tổ chức và thao tác được phép. Các luồng chạy nền hoặc xuất tệp cũng cần chính sách tương ứng.

Một cấu trúc đầu ra minh họa cho màn hình tiến độ:

```json
{
  "courseId": "COURSE-01",
  "completedUnits": 4,
  "totalUnits": 10
}
```

Đây là ví dụ về giới hạn đầu ra, không phải hợp đồng bắt buộc cho mọi hệ thống. Nếu màn hình cần thêm trường, hãy giải thích mục đích. Không đưa hồ sơ đầy đủ vào response chỉ vì đối tượng lưu trữ đã có sẵn.

Đối với báo cáo đối tác, phải quyết định:

- Khi nào chỉ cần số liệu tổng hợp và khi nào thực sự cần mức cá nhân.
- Nhóm nhỏ, bộ lọc và so sánh giữa các kỳ có thể làm lộ cá nhân như thế nào.
- Ai được tạo, tải và chuyển tiếp kết quả; có giới hạn thời gian nào.
- Dữ liệu đã xuất trước đó được quản lý ra sao.

Đối với sự kiện, đề xuất payload riêng cho từng mục đích hoặc một cách giới hạn phù hợp. Tránh sao chép nguyên entity người học sang mọi consumer.

**Đầu ra D:** hợp đồng dữ liệu, ma trận quyền và mã giả cho một luồng kiểm tra quyền. Phải có ít nhất một ca bị từ chối ở cùng vai trò nhưng khác phạm vi dữ liệu.

## 9. Nhiệm vụ E — Thông báo, lựa chọn và quyền của cá nhân

Soạn một thông báo ngắn cho người học về báo cáo đối tác. Thông báo cần phản ánh thiết kế thực tế: dữ liệu nào, dùng để làm gì, ai nhận, cách tìm thông tin lưu giữ và kênh gửi yêu cầu hoặc thắc mắc. Không hứa “không chia sẻ dữ liệu” nếu vẫn có nhà cung cấp hoặc đối tác nhận thông tin.

Thiết kế riêng việc quản lý lựa chọn cho tính năng gợi ý bổ sung nếu phương án của người học sử dụng lựa chọn đó. Cần thể hiện:

- Nội dung và phạm vi của lựa chọn, không gộp với thông báo vận hành bắt buộc cho dịch vụ.
- Mặc định, thời điểm đưa ra lựa chọn và cách thay đổi.
- Trạng thái phía máy chủ và cách truyền thay đổi đến các nơi xử lý.
- Cách xử lý một tác vụ đang chờ khi lựa chọn thay đổi.
- Bằng chứng cần giữ để giải thích trạng thái, với phạm vi và thời hạn phù hợp.

Tiếp theo, thiết kế quy trình tiếp nhận yêu cầu xem, sửa hoặc xóa dữ liệu:

```text
Tiếp nhận -> Xác minh phù hợp -> Xác định phạm vi
          -> Thực hiện tại các hệ thống liên quan
          -> Kiểm chứng / xử lý ngoại lệ -> Phản hồi
```

Bổ sung trạng thái thất bại, thử lại và phần đang chờ bên nhận. Không đánh dấu hoàn tất chỉ vì lệnh xóa ở một bảng đã trả về thành công. Việc xác minh danh tính phải tương xứng; không mặc định yêu cầu thêm giấy tờ nhạy cảm cho mọi yêu cầu.

**Đầu ra E:** bản thông báo, thiết kế lựa chọn và sơ đồ xử lý yêu cầu. Ghi các câu hỏi về thời hạn hoặc ngoại lệ cần được xác định theo quy tắc áp dụng, thay vì tự đặt chúng thành nghĩa vụ pháp lý chung.

## 10. Nhiệm vụ F — Lưu giữ, xóa và khôi phục

Đề xuất ma trận lưu giữ cho tối thiểu sáu nhóm: tài khoản, tiến độ, hành vi thô, báo cáo, hồ sơ hỗ trợ và log. Thêm hàng cho bản sao lưu và dữ liệu điều phối yêu cầu nếu cần.

| Nhóm dữ liệu | Mục đích còn cần | Mốc bắt đầu tính | Thời hạn hoặc điều kiện kết thúc | Cơ chế thực thi | Ngoại lệ |
| --- | --- | --- | --- | --- | --- |
| Hành vi thô | Điền theo phân tích | Điền theo phân tích | Đề xuất và giải thích | Tác vụ hoặc cơ chế cụ thể | Phạm vi và người quyết định |

Nếu đưa ra số ngày hoặc tháng, giải thích vì sao khoảng thời gian đó cần cho mục đích của tình huống. Không dùng một con số chung cho mọi dữ liệu chỉ để dễ cấu hình.

Thiết kế luồng xóa cho `U-101`, bao gồm:

1. Dữ liệu đang phục vụ, cache và chỉ mục.
2. Kho phân tích và các tập dữ liệu dẫn xuất còn liên quan đến cá nhân.
3. Sự kiện hoặc tác vụ chưa xử lý.
4. Bản xuất và trách nhiệm phối hợp với bên nhận.
5. Trường hợp cần giữ một phần theo căn cứ phù hợp: phạm vi, hạn chế sử dụng và xem lại.
6. Bản sao lưu và bước áp lại quyết định khi khôi phục.

Giải thích khác nhau giữa xóa mềm, xóa khỏi hệ thống đang phục vụ, thay định danh và dữ liệu không còn khả năng nhận diện theo đánh giá phù hợp. Không coi chúng là cùng một thao tác.

**Đầu ra F:** ma trận lưu giữ, luồng xóa có xử lý lỗi và kịch bản khôi phục. Mọi dấu vết dùng để chứng minh xóa cũng phải có phạm vi dữ liệu, quyền đọc và thời hạn của chính nó.

## 11. Nhiệm vụ G — Sàng lọc và phác thảo đánh giá tác động quyền riêng tư

Thực hiện một lượt sàng lọc cho thiết kế dự kiến. Cần cân nhắc ít nhất:

- Mức độ theo dõi hành vi và khả năng liên kết theo thời gian.
- Việc chia sẻ dữ liệu học tập trong quan hệ giữa người học và tổ chức tài trợ.
- Độ chi tiết, số người, thời gian xử lý và khả năng suy luận.
- Tính năng gợi ý và việc sử dụng dữ liệu ngoài chức năng cốt lõi.
- Khả năng lựa chọn, thực hiện quyền và khắc phục của cá nhân.
- Dữ liệu hoặc trường hợp đặc biệt mà đề chưa làm rõ.

Kết luận cần nêu: có đủ thông tin để quyết định chưa, cần đánh giá sâu phần nào và ai phải tham gia. Các tiêu chí nội bộ không thay thế việc xác định khi nào đánh giá hoặc bước xem xét khác là bắt buộc theo quy tắc áp dụng.

Phác thảo hồ sơ đánh giá tác động gồm: mô tả xử lý, tính cần thiết và mức phù hợp, các phương án ít dùng dữ liệu hơn, tổn hại có thể xảy ra, biện pháp, tham vấn thích hợp, rủi ro còn lại và quyết định. Không cần giả vờ đã tham vấn người dùng hoặc chuyên gia; ghi kế hoạch tham vấn nếu chưa thực hiện.

**Đầu ra G:** kết quả sàng lọc và bản phác thảo đánh giá có các câu hỏi còn mở. Những câu hỏi ảnh hưởng điều kiện mở xử lý phải trở thành điểm cần quyết định trước khi phát hành phạm vi đó.

## 12. Nhiệm vụ H — Chứng minh bằng các tình huống kiểm tra

Xây dựng kế hoạch kiểm chứng với đầu vào, thao tác, kết quả mong đợi và bằng chứng. Tối thiểu có các ca sau:

| Mã | Tình huống | Điều cần chứng minh |
| --- | --- | --- |
| T-01 | `U-101` yêu cầu dữ liệu của `U-201` | Không được đọc dữ liệu ngoài phạm vi; không lộ thêm thông tin trong lỗi |
| T-02 | `M-A` đổi tham số tổ chức sang `ORG-B` | Phạm vi được kiểm soát phía máy chủ, không phụ thuộc giá trị do người gọi gửi |
| T-03 | Entity được bổ sung một trường hồ sơ | API và sự kiện hiện tại không tự mở rộng đầu ra |
| T-04 | Request lỗi có payload nhiều trường | Log, trace và công cụ báo lỗi không nhận toàn bộ payload ngoài thiết kế |
| T-05 | `U-102` thay đổi lựa chọn trong khi job đang chờ | Tác vụ thực hiện theo quy tắc đã xác định cho điều kiện hiện tại |
| T-06 | Báo cáo chỉ có một người trong một nhóm | Có kiểm soát nguy cơ suy luận và đánh giá các bộ lọc, so sánh liên quan |
| T-07 | Xóa thất bại ở kho phân tích | Phát hiện lỗi, thử lại và không phản hồi hoàn tất sai |
| T-08 | Bản ghi vừa hết hạn và tác vụ chạy lại | Kết quả đúng ở biên thời gian; chạy lại không tạo lỗi ngoài dự kiến |
| T-09 | Khôi phục bản sao lưu trước yêu cầu xóa | Dữ liệu cần loại bỏ không bị đưa trở lại sử dụng trái với quyết định |
| T-10 | Thu hồi quyền của `M-A` trước lúc tải báo cáo | Quyền truy cập kết quả được xử lý theo thiết kế tại thời điểm phù hợp |

Không bắt buộc mọi ca đều là kiểm thử tự động. Kiểm tra cấu hình, diễn tập vận hành hoặc rà soát đầu ra có thể phù hợp, nhưng phải nêu giới hạn. Phân biệt rõ **đã chạy**, **mới thiết kế** và **chưa thể chạy**. Không dùng dữ liệu thật để khiến bằng chứng trông thuyết phục hơn.

**Đầu ra H:** kế hoạch, kết quả thực hiện nếu có, các lỗi và giới hạn. Bằng chứng chỉ cần đủ để xác minh, tránh tạo thêm một bản sao dữ liệu không cần thiết.

## 13. Nhiệm vụ I — Lộ trình và quyết định phát hành

Tạo một lộ trình theo phụ thuộc thay vì chỉ liệt kê việc theo mức độ dễ làm. Phân biệt:

- Điều kiện cần trước khi xử lý hoặc chia sẻ dữ liệu trong phạm vi dự kiến.
- Biện pháp có thể triển khai sau nhưng phải có lý do, chủ sở hữu và giới hạn tạm thời phù hợp.
- Các giả định hoặc nghĩa vụ chưa rõ cần người có thẩm quyền xác định.
- Cơ chế theo dõi sau triển khai và tín hiệu phải đánh giá lại.

Mẫu:

| Công việc | Rủi ro liên quan | Phụ thuộc | Người phụ trách | Nghiệm thu | Điều kiện mở xử lý |
| --- | --- | --- | --- | --- | --- |
| Tách đầu ra báo cáo đối tác | Mã rủi ro tương ứng | Chốt mục đích và trường cần thiết | Vai trò cụ thể | Bằng chứng cụ thể | Phạm vi nào chỉ mở sau khi đạt |

Bổ sung một quyết định giả lập: phát hành, thu hẹp phạm vi hoặc tạm chưa phát hành. Quyết định phải dựa trên kết quả và giới hạn, không dựa vào việc đã hoàn thành bao nhiêu phần trăm checklist.

**Đầu ra I:** lộ trình, rủi ro còn lại và bản ghi quyết định. Ghi người cần phê duyệt trong thực tế; bài tập không phải một quyết định cho phép xử lý dữ liệu thật.

## 14. Gợi ý hướng giải và điểm cần phản biện

Phần này dùng để đối chiếu sau khi đã tự phân tích. Có thể có nhiều phương án đạt yêu cầu nếu giải thích được mục đích, rủi ro và bằng chứng.

### 14.1. Một hướng giảm dữ liệu hợp lý

Màn hình tiến độ cá nhân có thể chỉ cần trạng thái khóa học và số phần hoàn thành. Dữ liệu liên hệ phục vụ gửi thông báo không cần xuất hiện trong mọi response tiến độ.

Báo cáo chương trình nên bắt đầu từ câu hỏi liệu tổng số người tham gia và tỷ lệ hoàn thành có đủ hay không. Nếu có nhu cầu hỗ trợ một người cụ thể, có thể thiết kế một luồng riêng với quyền và mục đích rõ, thay vì gửi danh sách chi tiết cho mọi người phụ trách.

Không nên coi việc ẩn tên là đã giải quyết xong báo cáo nhóm nhỏ. Người nhận có thể biết danh sách thành viên và suy ra cá nhân từ thay đổi giữa các kỳ. Cần thử các tổ hợp bộ lọc, giới hạn chi tiết hoặc lựa chọn cách trình bày khác phù hợp với bối cảnh; không có một ngưỡng nhóm duy nhất bảo đảm mọi báo cáo đều an toàn.

### 14.2. Một hướng kiểm soát kiến trúc

Tách DTO hoặc hợp đồng dữ liệu theo mục đích giúp tránh việc thêm cột vào entity rồi vô tình chia sẻ rộng hơn. Kiểm tra quyền phải có ở phía máy chủ và bao gồm đối tượng, tổ chức, thao tác và hoàn cảnh liên quan. Tác vụ nền không nên dựa mãi vào quyền tại thời điểm tạo nếu thiết kế yêu cầu kiểm tra lại trước khi chạy hoặc giao kết quả.

Payload sự kiện cần được thiết kế cho consumer. Nếu consumer chỉ cần biết tiến độ đã thay đổi, không nhất thiết đưa toàn bộ hồ sơ vào sự kiện. Nếu chỉ gửi mã tham chiếu rồi để consumer tra cứu, vẫn phải kiểm soát quyền tra cứu và tính cần thiết của dữ liệu mà consumer lấy thêm.

### 14.3. Một hướng xử lý yêu cầu và bản sao

Yêu cầu xóa nên có cơ chế theo dõi từng nơi cần xử lý, phân biệt thành công, thất bại và ngoại lệ. Tác vụ cần chịu được việc chạy lại; nếu một nơi lỗi, cần phát hiện và tiếp tục xử lý theo quy trình thay vì báo hoàn tất cho toàn bộ yêu cầu.

Bản sao lưu cần được xem xét theo cách sử dụng và vòng đời thực tế. Nếu chưa xóa riêng từng bản ghi trong backup, thiết kế phải giải thích hạn chế truy cập, thời điểm loại bỏ và bước ngăn tái đưa dữ liệu đã có quyết định xóa trở lại sử dụng sau khôi phục. Không thể chỉ nói “backup không nằm trong phạm vi”.

### 14.4. Một hướng minh bạch và ra quyết định

Thông báo phải mô tả luồng đã thiết kế và có thể kiểm chứng. Việc dùng lựa chọn cho gợi ý bổ sung cần tách khỏi xử lý cần thiết để vận hành khóa học; đồng thời vẫn phải xác định điều kiện xử lý phù hợp cho từng mục đích theo bối cảnh.

Nếu còn lỗi truy cập chéo tổ chức hoặc chưa kiểm soát được báo cáo chứa hồ sơ quá rộng, phương án hợp lý có thể là giữ tính năng ở môi trường giả lập, bỏ phần chia sẻ chi tiết hoặc thu hẹp phạm vi phát hành. Một kế hoạch sẽ sửa về sau không tự làm rủi ro hiện tại trở nên chấp nhận được.

## 15. Rubric đánh giá

Có thể dùng thang sau để phản hồi bài làm. Điểm số hỗ trợ so sánh chất lượng bài tập, không thay thế điều kiện an toàn của một hệ thống thật.

| Tiêu chí | Điểm tối đa | Dấu hiệu đạt tốt |
| --- | --- | --- |
| Mục đích và giảm dữ liệu | 15 | Phân biệt mục đích, giải thích từng nhóm dữ liệu và loại được phần không cần |
| Luồng và bản sao | 10 | Bao gồm hệ thống phụ, bên nhận, backup và cách tìm dữ liệu liên quan |
| Phân tích rủi ro | 15 | Mô tả tổn hại với con người, đánh giá có lý do và không chỉ nói về rò rỉ |
| Thiết kế truy cập và chia sẻ | 15 | Quyền theo đối tượng/phạm vi; đầu ra tối thiểu; xử lý nhóm nhỏ và bản xuất |
| Minh bạch, lựa chọn và quyền | 15 | Nội dung khớp hành vi; có điều phối yêu cầu, lỗi và xác minh phù hợp |
| Lưu giữ, xóa và khôi phục | 10 | Có cơ chế thực thi, ngoại lệ cụ thể và thử tình huống khôi phục |
| Kiểm chứng | 10 | Có ca thất bại, bằng chứng và phân biệt rõ phần đã chạy với phần đề xuất |
| Đánh giá tác động và quyết định | 10 | Ghi giả định, rủi ro còn lại, trách nhiệm và điều kiện phát hành |
| **Tổng** | **100** | |

Dù tổng điểm cao, bài cần bổ sung nếu còn một trong các thiếu sót cốt lõi: chưa xác định mục đích, cho phép truy cập chéo phạm vi, không có cách xử lý yêu cầu của cá nhân trong phạm vi bài, hoặc tuyên bố đã xóa trong khi bỏ qua các bản sao đã biết. Những thiếu sót này phải trở thành hành động cụ thể, không được bù bằng chất lượng trình bày.

## 16. Checklist tự kiểm trước khi nộp

- Tôi đã dùng hoàn toàn dữ liệu giả lập và không đưa dữ liệu thật vào bằng chứng.
- Mỗi dữ liệu được giữ hoặc chia sẻ đều nối được với một mục đích cụ thể.
- Tôi đã phân biệt bảo mật với quyền riêng tư và có rủi ro ngoài truy cập trái phép.
- Sơ đồ bao gồm log, hàng đợi, kho phân tích, bên nhận và bản sao lưu.
- Biện pháp tác động vào nguyên nhân, không chỉ bổ sung mã hóa hoặc thông báo.
- Quyền truy cập được kiểm tra ở phía máy chủ theo phạm vi và đối tượng.
- Tôi không gọi dữ liệu thay tên bằng mã là ẩn danh nếu chưa có cơ sở đánh giá.
- Lựa chọn và yêu cầu của cá nhân có hiệu lực ở các luồng liên quan.
- Lưu giữ và xóa có cách thực thi, phát hiện lỗi, thử lại và xử lý khôi phục.
- Tôi đã ghi rõ phần đã kiểm chứng, phần chưa biết và người cần quyết định.
- Lộ trình có điều kiện mở xử lý và tín hiệu phải đánh giá lại.

Một bài làm hoàn chỉnh cho thấy đường đi từ nhu cầu nghiệp vụ đến dữ liệu tối thiểu, từ tổn hại có thể xảy ra đến biện pháp có bằng chứng, và từ quyết định phát hành đến trách nhiệm theo dõi lâu dài. Đó là năng lực cần có để bảo vệ quyền riêng tư xuyên suốt vòng đời dữ liệu cá nhân.