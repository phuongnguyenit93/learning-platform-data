# Thiết kế cách bù trừ khi chỉ một phần quá trình tạo đơn thành công

> **Trọng tâm bài học:** Thiết kế bù trừ theo tác động đã có bằng chứng khi tạo đơn chỉ thành công một phần, nối đúng quyền giữ hàng, ưu đãi và tiền với cùng lần xác nhận mua. **Nguyên tắc cốt lõi:** Chốt ranh giới chấp nhận trước khi bù, giữ từng nghĩa vụ cùng hạn mức riêng và không biến kết quả chưa rõ hoặc lần gửi lại thành tác động ngược mới.

## Mục tiêu học tập

- Phân biệt tiếp tục thực hiện, bù trừ và mở ngoại lệ từ kết quả chấp nhận cùng bằng chứng tác động gốc.
- Lập hợp đồng bù chỉ rõ phạm vi, lượng hoặc tiền tối đa, danh tính nghĩa vụ và bằng chứng kết thúc.
- Tính số còn phải hoàn, phần đang xử lý và dư địa tạo lần hoàn mới mà không cộng trùng giao dịch.
- Đặc tả cạnh tranh giữa chấp nhận và hết hạn, thu muộn, gửi lại hoặc bù thất bại mà không ảnh hưởng quyền của khách khác.
- Xây dựng bảng bàn giao và tiêu chí nghiệm thu đối chiếu riêng sổ đơn, hàng, ưu đãi và tiền.

## 1. Bù trừ giải quyết một sự thật chưa thể coi là đơn thành công

Một lần khách xác nhận mua có thể tác động tới nhiều đối tượng: hồ sơ yêu cầu, đơn tạm, quyền giữ tồn, hạn mức mã ưu đãi và giao dịch tiền. Các tác động không nhất thiết cùng thành công hoặc cùng thất bại. Hệ thống có thể đã giữ hàng nhưng chưa giữ được mã; đã thu tiền nhưng chưa chấp nhận đơn; hoặc đã chấp nhận đơn nhưng thông báo kết quả chưa đến được khách.

Câu hỏi phân tích không phải chỉ là “bước nào lỗi?”. Cần xác định **nghiệp vụ nào đã có hiệu lực, bằng chứng ở đâu, nghĩa vụ nào đã hình thành và tác động nào cần được hoàn nguyên hoặc xử lý tiếp**. Đánh dấu toàn bộ lần mua là `FAILED` rồi yêu cầu khách làm lại không trả lại được tiền đã thu, cũng không giải phóng được quyền giữ hàng đã có thật.

Bù trừ là một hành động nghiệp vụ có kiểm soát để triệt tiêu hoặc điều chỉnh tác động không còn phù hợp với kết quả đã quyết định. Ví dụ: bỏ một quyền giữ tồn còn hiệu lực, giải phóng một lượt mã mới được giữ, hủy quyền thu tiền chưa bị thu, hoặc hoàn một khoản đã thu thành công. Mỗi hành động có điều kiện, phạm vi, kết quả và dấu vết riêng. Từ “bù” không cho phép tạo một giao dịch tiền tùy ý để ép tổng đơn về không.

Phạm vi bài này là quá trình **tạo và chấp nhận đơn**. Khi đơn đã được chấp nhận hợp lệ, không thể coi mọi lỗi sau đó là lỗi tạo đơn để tự xóa cam kết. Hủy đơn, sửa đơn và trả hàng sau chấp nhận phải theo quyền cùng chính sách tương ứng. Tương tự, không gửi được thư xác nhận không có nghĩa khách chưa mua thành công.

## 2. Phân biệt hoàn tác kỹ thuật, bù trừ nghiệp vụ và xử lý ngoại lệ

### 2.1. Bốn cách xử lý không thay thế nhau

| Cách xử lý | Ý nghĩa | Ví dụ | Giới hạn cần nói rõ |
| :--- | :--- | :--- | :--- |
| Hoàn tác trong một phạm vi ghi còn chưa có hiệu lực | Không công nhận một nhóm thay đổi nội bộ chưa được chốt | Chưa ghi nhận quyết định chấp nhận thì toàn bộ thay đổi cùng phạm vi bị bỏ | Không suy rộng sang tiền đã thu hoặc quyền giữ đã chốt ở nơi khác |
| Bù trừ tác động đã có hiệu lực | Tạo hành động ngược hoặc điều chỉnh có bằng chứng | Giải phóng giữ hàng, giải phóng lượt mã, hoàn khoản đã thu | Có thể diễn ra sau, có thể chờ hoặc thất bại; không xóa lịch sử gốc |
| Tiếp tục hoàn thành phần còn thiếu | Giữ quyết định thành công và xử lý tác động phụ còn lại | Đơn đã được chấp nhận, gửi lại thông báo chưa gửi được | Chỉ đúng khi phần thiếu không làm vô hiệu điều kiện bắt buộc của chấp nhận |
| Mở ngoại lệ đối soát | Cách ly quyết định chưa đủ căn cứ để tự kết luận | Tiền báo thành công nhưng chưa xác định được thuộc yêu cầu nào | Không biến “chờ kiểm tra” thành “chưa thu” hay “đã hoàn” |

Hoàn tiền cũng không phải xóa khoản thu. Khoản thu gốc vẫn là bằng chứng; khoản hoàn là giao dịch khác liên kết với nguồn thu và lý do hoàn. Báo cáo cần đọc được cả hai thay vì chỉ thấy một số ròng bằng không.

### 2.2. Hành động ngược không luôn đưa thế giới về trạng thái cũ

Khi quyền giữ món hàng cuối đã hết và khách khác đã giữ hợp lệ, không thể lấy lại hàng của người đó để phục hồi yêu cầu cũ. Giải phóng mã có thể trả lại lượt sử dụng theo chính sách, nhưng chương trình có thể đã hết hạn và không còn cho phép một lần mua mới. Hoàn tiền có thể đang xử lý dù đã dừng việc thực hiện đơn. Những điều này không làm bù trừ sai; chúng cho thấy cần định nghĩa **điều kiện kết thúc của từng nghĩa vụ**, không dùng ý tưởng “quay lại đúng trạng thái ban đầu” một cách tuyệt đối.

Vì vậy, bản đặc tả nên chỉ rõ: tác động gốc nào bị triệt tiêu, giá trị nào được khôi phục, điều gì không hứa khôi phục và ai chịu trách nhiệm nếu chưa xử lý xong. Không hứa “mã vẫn dùng được” chỉ vì đã trả lại một lượt giữ.

## 3. Chốt ranh giới chấp nhận trước khi lập kế hoạch bù

### 3.1. Các mốc của một lần mua

Một mô hình tham chiếu để thảo luận có thể tách các mốc sau. Đây là lựa chọn của tình huống học tập, không phải quy tắc bắt buộc cho mọi cửa hàng.

| Mốc | Điều đã biết | Điều chưa được suy ra |
| :--- | :--- | :--- |
| Tiếp nhận ý định mua | Có định danh lần xác nhận và bản dữ kiện khách đồng ý | Chưa chắc có hàng, mã hoặc tiền |
| Có hồ sơ đơn tạm | Có mã để truy vết lần xử lý | Chưa có cam kết bán cuối cùng |
| Đủ quyền tạm giữ | Các giữ hàng và giữ ưu đãi đáp ứng bản xác nhận hiện tại | Chưa chắc đã qua cửa tiền hoặc chấp nhận |
| Đủ điều kiện tiền | Thỏa mô hình thu trước, ủy quyền hoặc COD đã công bố | Chưa chắc giữ hàng vẫn còn hiệu lực |
| Quyết định chấp nhận có hiệu lực | Cam kết đã được chốt theo điều kiện bắt buộc | Không đồng nghĩa đã gửi thành công mọi thông báo |
| Thông báo kết quả | Khách có thể nhận biết quyết định đã có | Kết quả gửi không tạo hoặc xóa lại quyết định chấp nhận |

Nếu cửa hàng cho phép chấp nhận trước rồi thu tiền sau, điều kiện tiền của mốc chấp nhận phải được thay tương ứng. Không áp dụng quy tắc thu trước của ví dụ cho COD.

### 3.2. Phân loại hậu quả khi một bước báo lỗi

Trước khi chọn bù, hỏi lần lượt:

1. Đã có quyết định chấp nhận hợp lệ cho ý định mua này chưa?
2. Lỗi nằm ở điều kiện bắt buộc của quyết định hay ở phần theo sau như gửi thông báo?
3. Kết quả báo lỗi có chắc là thất bại cuối cùng, hay chỉ mất phản hồi?
4. Tác động gốc nào đã được xác minh thành công, vẫn còn hiệu lực hoặc đã được bù trước đó?
5. Có một quyết định chấp nhận, hết hạn, hủy hoặc bù khác đang cạnh tranh trên cùng phạm vi không?

Nếu quyết định chấp nhận đã có hiệu lực và chỉ phản hồi về điện thoại bị mất, việc đúng thường là trả lại cùng mã đơn và trạng thái hiện tại. Không giải phóng tồn hay hoàn tiền chỉ vì khách bấm lại. Nếu không thể chấp nhận vì điều kiện bắt buộc thực sự không còn, cần chốt không chấp nhận rồi xử lý các nghĩa vụ đã phát sinh.

## 4. Tách trạng thái của lần mua, tác động và công việc bù

Một trường “trạng thái tạo đơn” không đủ mô tả mọi sự thật. Phải giữ ít nhất ba lớp có thể đối chiếu.

### 4.1. Kết quả nghiệp vụ của ý định mua

- **Đang xác định:** chưa có quyết định cuối, còn chờ các điều kiện hoặc bằng chứng.
- **Đã chấp nhận:** có cam kết bán được xác lập đúng cửa quyết định.
- **Không chấp nhận:** không hình thành cam kết bán cho bản xác nhận đó; vẫn có thể còn tiền phải hoàn hoặc quyền giữ phải giải phóng.
- **Ngoại lệ cần quyết định:** bằng chứng mâu thuẫn khiến chưa thể tự chốt một trong hai kết quả trên.

Không dùng “không chấp nhận” để che một đơn đã được chấp nhận rồi bị cửa hàng hủy. Hai sự kiện có quyền lợi và lời giải thích khác nhau.

### 4.2. Sự thật của từng tác động gốc

| Đối tượng | Trạng thái cần phân biệt | Câu hỏi kiểm chứng |
| :--- | :--- | :--- |
| Giữ hàng | Chưa tạo, còn hiệu lực, đã tiêu thụ theo chấp nhận, hết hạn, đã giải phóng | Quyền giữ nào, của ai, còn lượng nào? |
| Giữ ưu đãi | Chưa giữ, đang giữ, đã dùng, đã trả lại, hết hiệu lực | Đó là giữ hạn mức hay đã ghi nhận một lần dùng? |
| Tiền | Chưa khởi tạo, đang xác định, chỉ ủy quyền, đã thu, đã hủy ủy quyền, đã hoàn một phần/toàn phần | Có khoản tiền thật hoặc quyền thu nào được xác nhận? |
| Đơn | Tạm, được chấp nhận, đã thay đổi theo nghiệp vụ sau chấp nhận | Mã hồ sơ có đi kèm bằng chứng chấp nhận không? |

### 4.3. Công việc bù có vòng đời riêng

Công việc bù nên chỉ rõ: được đề xuất, đã được phép, đang thực hiện, chưa rõ kết quả, thành công, thất bại xác định hoặc cần can thiệp. Ví dụ, “đã yêu cầu hoàn 750.000 đồng” không thể hiển thị là “đã hoàn 750.000 đồng”.

Trạng thái của toàn bộ kế hoạch bù được tổng hợp từ các nghĩa vụ con. Hai việc giải phóng tài nguyên đã xong nhưng khoản hoàn còn chờ thì kế hoạch chưa hoàn tất. Ngược lại, một tác động chưa từng thành công không cần được tạo thêm một hành động ngược cho đủ số bước.

## 5. Lập danh mục tác động và hợp đồng bù

### 5.1. Mỗi loại tác động cần một câu trả lời đầy đủ

| Tác động đã có bằng chứng | Điều kiện được bù | Phạm vi hành động | Bằng chứng kết thúc | Điều không được làm |
| :--- | :--- | :--- | :--- | :--- |
| Quyền giữ tồn còn hiệu lực | Ý định không được chấp nhận, phần giữ chưa dùng cho cam kết khác | Đúng mã giữ, dòng và lượng còn hiệu lực | Giữ đã chuyển sang giải phóng hoặc xác minh đã hết hạn | Cộng tồn khả dụng từ số lượng giỏ mà không xét giữ thực tế |
| Lượt mã mới đang giữ | Không còn phục vụ một chấp nhận có hiệu lực | Đúng lượt giữ trong đúng chương trình/phạm vi khách | Lượt giữ được giải phóng một lần | Tăng cả tổng hạn mức và lượt khách nhiều lần vì yêu cầu lặp |
| Ưu đãi đã tiêu thụ sai trước chấp nhận | Chính sách cho phép phục hồi do lỗi tạo đơn | Bản ghi tiêu thụ cụ thể, kèm quan hệ điều chỉnh | Dấu vết dùng và phục hồi cân đối | Xóa lịch sử dùng khiến không giải thích được lượt phục hồi |
| Chỉ có ủy quyền thu | Không cần tiếp tục thu theo quyết định không chấp nhận | Phần quyền thu còn có thể hủy | Nguồn tiền xác nhận hủy/giải tỏa phù hợp | Ghi “hoàn tiền” dù chưa có tiền đã thu |
| Đã thu thành công | Có nghĩa vụ hoàn được phê duyệt do không chấp nhận | Đúng khoản thu, tiền tệ, số tiền phải trả lại | Giao dịch hoàn thành công, còn số chưa hoàn bằng không | Tạo khoản hoàn mới khi khoản cũ chưa rõ hoặc vượt nguồn thu |
| Đã tạo đơn tạm | Có quyết định không chấp nhận | Đóng ý định và hồ sơ tạm, giữ dấu vết | Đọc được kết quả và liên kết tới kế hoạch bù | Xóa mã theo dõi, để khách gửi lại thành một lần mua mới ngoài ý muốn |
| Đã chấp nhận đơn, gửi thư lỗi | Cam kết vẫn hợp lệ | Tiếp tục công việc gửi hoặc cung cấp kênh tra cứu | Kết quả gửi và trạng thái đơn rõ | Bù hàng và tiền như thể đơn chưa tồn tại |

Bảng này là hợp đồng phân tích. Việc triển khai dùng một hay nhiều hệ thống không làm thay đổi yêu cầu phải chứng minh đúng tác động, đúng phạm vi và đúng kết quả.

### 5.2. Không bù theo tên bước, bù theo bằng chứng

“Bước giữ mã bị quá thời gian” có hai khả năng: chưa tạo lượt giữ, hoặc đã tạo nhưng phản hồi bị mất. Trong trường hợp thứ hai, bỏ qua vì nhìn thấy lỗi kết nối sẽ rò rỉ hạn mức. Trong trường hợp thứ nhất, phát lệnh “trả lại một lượt” theo số ước lượng sẽ tự tăng hạn mức.

Đầu ra cần là một trong các kết luận: tác động không tồn tại; tác động tồn tại và cần bù; tác động đã được bù; hoặc chưa đủ căn cứ, cần xác minh. Không cho nhân viên lựa chọn tùy cảm nhận giữa các kết luận đó mà không lưu bằng chứng.

## 6. Định danh, giới hạn và chống bù hai lần

### 6.1. Các quan hệ tối thiểu

Một hồ sơ bù có thể được mô tả bằng các trường nghiệp vụ sau, không nhất thiết tương ứng một bảng cơ sở dữ liệu duy nhất:

| Nhóm thông tin | Nội dung |
| :--- | :--- |
| Danh tính lần mua | Mã ý định, chủ thể, kênh, phiên bản bản xác nhận |
| Quyết định | Chấp nhận hay không, lý do, thời điểm hiệu lực, người hoặc quy tắc quyết định |
| Tác động gốc | Loại, mã gốc, dòng/phần số lượng, chương trình hoặc nguồn tiền |
| Nghĩa vụ bù | Mã nghĩa vụ, loại, lượng/tiền được phép, căn cứ và phạm vi |
| Lần thực hiện | Mã lần thử, tham chiếu đối tác, thời điểm gửi và bằng chứng kết quả |
| Kiểm soát | Số đã bù thành công, đang chờ, còn có thể bù; phiên bản kiểm tra |
| Vận hành | Chủ trách nhiệm, hạn xử lý theo chính sách, bước tiếp theo, lý do cần can thiệp |

Một nghĩa vụ có thể có nhiều lần thử nhưng không được nhân thành nhiều nghĩa vụ chỉ vì lỗi truyền. “Hai lệnh đã gửi” cũng không chứng minh có hai lần hoàn tiền thật; cần đọc tham chiếu giao dịch và kết quả cuối của nguồn tiền.

### 6.2. Các bất biến phải giữ

Với quyền giữ hàng riêng lẻ, các lượng **còn hiệu lực**, **đã tiêu thụ**, **đã hết hạn** và **đã giải phóng** là các phần không chồng lấn của lượng giữ gốc trong mô hình đang dùng. Không được ghi cùng một đơn vị vừa hết hạn vừa được giải phóng thêm. Việc hết hạn hay giải phóng là hai căn cứ khác nhau để quyền giữ kết thúc, không phải hai lần hàng quay lại kho.

Với nghĩa vụ hoàn tiền:

```text
Hoàn thành công + Hoàn đang xử lý hoặc chưa rõ cho cùng nghĩa vụ
    <= Tổng nghĩa vụ hoàn được duyệt

Tổng hoàn thành công và đang xử lý hoặc chưa rõ từ khoản thu gốc
    <= Trần tổng hoàn được phép từ khoản thu đó

Còn phải hoàn theo nghĩa vụ
    = Nghĩa vụ được duyệt - Hoàn thành công
```

“Còn phải hoàn” có thể chứa cả khoản đang chờ và khoản chưa được khởi tạo. Vì vậy không lấy trực tiếp số này làm số tiền được phép tạo thêm một lệnh mới. Dư địa tạo mới phải trừ cả phần đang xử lý hoặc chưa rõ kết quả.

Trần tổng hoàn là tổng giá trị được phép hoàn từ khoản thu gốc, không phải số dư đã trừ các khoản hoàn ở vế trái. Trong ca không có điều chỉnh nguồn tiền khác của bài, trần này bằng tiền đã thu thành công. Mỗi khoản chỉ được xếp vào một nhóm thành công, đang xử lý hoặc chưa rõ ở cùng thời điểm, tránh cộng trùng chính một giao dịch.

Với ưu đãi, xác định rõ phục hồi theo hạn mức nào. Một lượt dùng có thể ràng buộc cả tổng chương trình và một khách hàng. Điều chỉnh phải giữ quan hệ cùng một tác động gốc, không tạo hai lượt cho khách vì hai thông báo hoàn cùng đến.

### 6.3. Gửi lại phải trả cùng công việc bù đang có

Khi khách bấm lại lần xác nhận đã bị từ chối, phản hồi phải trỏ về kết quả không chấp nhận và tình trạng giải quyết các nghĩa vụ, không tự tạo một đơn khác hoặc một kế hoạch bù thứ hai. Khi nhân viên bấm lại “tiếp tục hoàn”, hệ thống phải nhận ra nghĩa vụ đang xử lý và kiểm tra giao dịch hiện có trước khi tạo một lần thử thay thế.

Cùng mã nhưng nội dung thay đổi là xung đột cần được giải thích. Không dùng công việc bù cho yêu cầu cũ để hợp thức hóa giỏ mới, đổi số lượng giữ hoặc hoàn theo tổng mới.

## 7. Chọn thứ tự xử lý và điểm kết thúc

### 7.1. Không có quy tắc “đảo ngược các bước là đủ”

Thứ tự bù phải dựa trên quan hệ phụ thuộc và rủi ro. Một luồng tham chiếu:

1. Xác minh kết quả chấp nhận và chốt quyền quyết định cho ý định mua.
2. Ngăn tác động mới không phù hợp với quyết định, ví dụ chặn bàn giao từ hồ sơ chưa được chấp nhận.
3. Lập danh sách tác động đã có hiệu lực và các kết quả chưa rõ.
4. Tạo một kế hoạch nghĩa vụ có định danh, có giới hạn và người chịu trách nhiệm.
5. Giải phóng những quyền giữ đã chắc chắn không còn dùng; không đợi một khoản hoàn lâu mới trả tồn nếu không có quan hệ phụ thuộc thực sự.
6. Hủy ủy quyền hoặc thực hiện hoàn tùy sự thật của nguồn tiền; kiểm soát kết quả chưa rõ.
7. Đối chiếu từng nghĩa vụ và thông báo trạng thái đúng cho khách, vận hành.
8. Chỉ kết thúc kế hoạch khi mọi nghĩa vụ bắt buộc đã có kết quả cuối hoặc đã được chuyển giao bằng một quyết định ngoại lệ có trách nhiệm rõ.

Bước chuyển giao không tự xóa nghĩa vụ với khách. Nếu một hồ sơ hỗ trợ tiếp quản khoản hoàn, bản tổng hợp vẫn phải thấy tiền chưa trả xong và ai đang xử lý. Có thể đóng công việc tự động nhưng không được tuyên bố đã hoàn tất nghĩa vụ tiền.

Sơ đồ sau thể hiện các cửa quyết định, không bắt buộc giải phóng hàng và xử lý tiền phải tuần tự. Từng nhánh chỉ áp dụng sau khi đã xác minh tác động gốc và quyền thực hiện:

```mermaid
flowchart TD
    A["Phát hiện lỗi hoặc mất phản hồi khi tạo đơn"] --> B{"Đã có chấp nhận hợp lệ?"}
    B -- "Có" --> C["Giữ cam kết và tiếp tục phần theo sau còn thiếu"]
    B -- "Bằng chứng mâu thuẫn" --> D["Mở ngoại lệ và chặn tác động nguy hiểm"]
    B -- "Chưa có, đủ căn cứ không chấp nhận" --> E["Chốt quyết định cho đúng lần xác nhận"]
    E --> F["Kiểm kê tác động gốc của hàng, ưu đãi và tiền"]
    F --> G{"Đã rõ kết quả và phạm vi?"}
    G -- "Chưa" --> H["Xác minh theo tham chiếu hiện có, giữ hạn mức liên quan"]
    H --> F
    G -- "Rồi" --> I["Tạo hoặc tiếp tục cùng nghĩa vụ bù có định danh và giới hạn"]
    I --> J["Giải phóng đúng quyền hàng và ưu đãi còn hiệu lực"]
    I --> K["Hủy quyền thu hoặc hoàn khoản đã thu theo bằng chứng"]
    J --> L{"Mọi nghĩa vụ bắt buộc đã được đáp ứng?"}
    K --> L
    L -- "Chưa" --> M["Giữ nghĩa vụ mở, chủ trách nhiệm và bước tiếp theo"]
    M --> H
    L -- "Đủ" --> N["Đối chiếu từng sổ và kết thúc kế hoạch"]
```

Nhánh C không cho phép bỏ qua điều kiện bắt buộc đã thiếu tại lúc chấp nhận; nó chỉ áp dụng khi chấp nhận thực sự hợp lệ. Nhánh D phải có quyết định xác minh riêng trước khi chuyển sang bù hoặc tiếp tục; sơ đồ không coi bằng chứng mâu thuẫn là một quyết định từ chối tự động.

### 7.2. Chấp nhận và hết hạn phải có một kết quả hiệu lực

Giữ hàng hết hạn có thể cạnh tranh với chấp nhận. Phân tích cần quy định ai có quyền chốt và nguồn nào xác định kết quả. Một nhánh hợp lệ là chấp nhận thắng khi mọi giữ còn hợp lệ và được tiêu thụ đúng; lúc đó công việc hết hạn không giải phóng phần đã tiêu thụ. Nhánh còn lại là hết hạn thắng, điều kiện chấp nhận không còn; lúc đó không tự chấp nhận trên bằng chứng cũ.

Không chọn nhánh chỉ dựa trên thông báo nào xuất hiện trước trên giao diện. Nếu ghi nhận cả chấp nhận lẫn giải phóng cho cùng phần đã dùng, đó là mâu thuẫn cần đối soát, không phải lý do tự cộng bù thêm một lần.

## 8. Ví dụ hoàn chỉnh: đã thu tiền nhưng không còn đủ điều kiện chấp nhận

### 8.1. Dữ kiện và chính sách giả định

Cửa hàng trong bài chỉ chấp nhận đơn trả trước khi toàn bộ quyền giữ hàng, quyền dùng ưu đãi và kết quả thu tiền đáp ứng bản xác nhận vẫn hợp lệ tại điểm chốt. Mã đơn tạm không phải bằng chứng chấp nhận. Nếu không chấp nhận, cửa hàng hoàn toàn bộ tiền đã thu cho lần mua đó, không thu phí xử lý. Khách không đồng ý tách mua tự động.

Ý định `PI-829`, bản xác nhận `v7`, tạo hồ sơ tạm `O-829` với các dữ kiện:

| Dòng | Hàng | Lượng | Đơn giá | Tiền trước giảm | Giảm được phân bổ | Tiền hàng thực trả |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| L1 | Áo | 2 | 300.000 | 600.000 | 60.000 | 540.000 |
| L2 | Bình | 1 | 200.000 | 200.000 | 20.000 | 180.000 |
| Tổng hàng | | 3 | | 800.000 | 80.000 | 720.000 |

Phí giao một lần là 30.000 đồng, nên tổng khách xác nhận là **750.000 đồng**. Mỗi áo có giá trị thực trả 270.000 đồng. Lượt mã `PR-829` giữ một lần dùng, giảm 80.000 đồng; chưa tiêu thụ thành lượt dùng cuối. Quyền giữ `H-A` dành hai áo cho `PI-829`; `H-B` dành chiếc bình cuối cho cùng ý định.

Nguồn tiền có giao dịch `CHG-829` trị giá 750.000 đồng. Việc bắt đầu thanh toán không tự kéo dài quyền giữ hàng. Trước lúc chốt chấp nhận, quyền `H-B` đã hết hạn theo quyết định có hiệu lực; chiếc bình được giải phóng và sau đó khách khác giữ hợp lệ. `H-A` vẫn còn hiệu lực. Kết quả thu tiền đến sau, xác nhận `CHG-829` đã thu thành công. Không có quyết định chấp nhận hợp lệ nào cho `PI-829`.

### 8.2. Chốt quyết định, không sửa giỏ thành một đơn khác

Kết quả lần mua `PI-829/v7` là **không được chấp nhận vì không còn đủ hàng theo bản xác nhận**. Không tự bỏ bình rồi chấp nhận hai áo với tổng mới. Mã ưu đãi, phí giao và mong muốn mua của khách gắn với bản xác nhận cũ; giỏ chỉ còn áo phải là một đề nghị mua mới được khách xác nhận và kiểm tra lại quyền hiện tại.

Phản hồi gửi lại của `PI-829` phải tiếp tục trả về cùng quyết định này. Không để một lần bấm lại tạo `O-830` âm thầm, dù hệ thống hiện có đủ áo.

### 8.3. Danh sách tác động và kết quả cần đạt

| Tác động | Sự thật đã xác minh | Nghĩa vụ hoặc hành động | Kết quả cuối cần thấy |
| :--- | :--- | :--- | :--- |
| Hồ sơ O-829 | Có mã tạm, chưa chấp nhận | Đóng theo quyết định không chấp nhận, giữ quan hệ PI-829/v7 | Không có cam kết bán hoặc công việc giao hàng phát sinh |
| H-A | Hai áo vẫn đang giữ cho PI-829 | Giải phóng hai áo đúng quyền giữ | Lượng còn hiệu lực 0, lượng giải phóng 2 |
| H-B | Một bình đã hết hạn và đã được khách khác giữ | Xác minh đã kết thúc; không giải phóng thêm | Không lấy hoặc sửa quyền giữ của khách khác |
| PR-829 | Một lượt ưu đãi đang giữ | Giải phóng một lượt giữ theo chính sách | Không còn giữ, không ghi hai lượt phục hồi |
| CHG-829 | Đã thu 750.000 | Phê duyệt nghĩa vụ hoàn CB-MONEY-829 là 750.000 | Hoàn thành công đúng 750.000 về nguồn phù hợp |
| Phí giao | Nằm trong 750.000 đã thu, chưa có giao hàng | Bao gồm trong nghĩa vụ hoàn toàn bộ | Không giữ lại 30.000 hoặc hoàn thêm phí lần hai |

Bù tiền toàn bộ ở đây khác trả một áo sau chấp nhận. Không lấy 270.000 làm tiền hoàn cho cả lần mua thất bại. Cũng không hoàn 720.000 rồi quên phí giao, vì chính sách ca đã xác định không thu bất kỳ khoản nào khi không chấp nhận.

### 8.4. Nhật ký xử lý và hai màn hình đúng

| Bản ghi | Nội dung có hiệu lực | Diễn giải |
| :--- | :--- | :--- |
| D1 | H-B hết hạn | Kết thúc quyền giữ bình của PI-829, không xóa lịch sử |
| D2 | CHG-829 thu thành công 750.000 | Xác nhận tiền đã thu, dù không còn đủ điều kiện chấp nhận |
| D3 | Không chấp nhận PI-829/v7 | Quyết định gắn đúng bản xác nhận; không đồng nghĩa chưa có tiền |
| D4 | Giải phóng H-A và PR-829 | Hai tác động bù riêng, mỗi tác động được xác nhận một lần |
| D5 | Tạo nghĩa vụ CB-MONEY-829 và lần hoàn RF-829 | RF-829 đang xử lý 750.000, giữ toàn bộ hạn mức nghĩa vụ |
| D6 | Khách gửi lại PI-829/v7 | Trả lại kết quả D3 và tình trạng D5; không phát sinh giữ hoặc hoàn mới |
| D7 | RF-829 thành công 750.000 | Nghĩa vụ tiền được đáp ứng, số còn phải hoàn bằng 0 |
| D8 | Thông báo thành công RF-829 được nhận lại | Ghi nhận lần nhận nếu cần, không cộng tiền lần thứ hai |

Ở D5, màn hình khách nên thể hiện: “Yêu cầu mua chưa được chấp nhận vì không còn đủ hàng. Đã ghi nhận khoản thu 750.000 đồng; khoản hoàn 750.000 đồng đang được xử lý.” Không viết “Chưa trừ tiền” hoặc “Đã nhận lại tiền”. Không hứa thời điểm tiền tới tài khoản nếu chưa có căn cứ của chính sách và nguồn tiền.

Màn hình vận hành ở cùng mốc phải phân biệt: hàng và lượt mã đã giải phóng; tiền còn nghĩa vụ 750.000; một lần hoàn đang xử lý; thao tác tạo hoàn độc lập bị chặn; người chịu trách nhiệm theo dõi đã xác định. Sau D7, mới có thể ghi đã hoàn thành công theo bằng chứng và vẫn cho truy về `CHG-829`.

### 8.5. Đối chiếu cuối cùng

```text
Giá hàng trước giảm     = 600.000 + 200.000 = 800.000
Giảm đã tính            = 60.000 + 20.000   =  80.000
Tổng bản xác nhận       = 800.000 - 80.000 + 30.000 = 750.000
Thu thành công          = 750.000
Hoàn thành công         = 750.000
Thu ròng                = 0
Nghĩa vụ tiền còn mở     = 0

Quyền giữ H-A: giữ gốc 2 = giải phóng 2 + còn hiệu lực 0
Quyền giữ H-B: giữ gốc 1 = hết hạn 1 + còn hiệu lực 0
PR-829: giữ gốc 1        = giải phóng 1 + còn giữ 0
Số đơn được chấp nhận cho PI-829/v7 = 0
```

Đối chiếu `H-B` không có nghĩa tồn khả dụng bình hiện tại bằng 1. Khách khác đang giữ bình, nên tồn khả dụng có thể bằng 0. Bằng chứng cần đạt là quyền giữ cũ kết thúc đúng một lần và quyền của người khác không bị ảnh hưởng.

### 8.6. Bản bàn giao quyết định và các nhánh khác

Bản bàn giao của ca chính phải có đủ sáu điểm:

- Bản xác nhận `v7` có ba đơn vị hàng và tổng 750.000 đồng.
- Không có quyết định chấp nhận hợp lệ; `H-B` hết hạn là điều kiện không đạt.
- `H-A` giải phóng hai áo; `H-B` không giải phóng thêm vì đã hết hạn.
- `PR-829` được giải phóng một lượt, không bảo đảm chương trình còn mở cho mua mới.
- `CB-MONEY-829` là một nghĩa vụ hoàn 750.000 từ `CHG-829`, các lần thử không nhân nghĩa vụ.
- Mọi lần gửi lại trả kết quả của cùng ý định; đề nghị mua mới cần sự xác nhận mới.

Bốn lựa chọn thiết kế giải thích vì sao bảng bàn giao trên bảo toàn được kết quả:

1. **Tách hồ sơ tạm khỏi chấp nhận:** `O-829` cho phép truy vết tiền và giữ hàng nhưng không tạo lời hứa giao khi `H-B` đã hết hạn; có mã đơn không được dùng thay bằng chứng chấp nhận.
2. **Bù theo từng quyền giữ thay vì lượng giỏ:** `H-A` được giải phóng hai áo, còn `H-B` đã kết thúc nên không cộng thêm bình. Cách này bảo vệ quyền giữ hợp lệ của người mua chiếc bình sau đó.
3. **Tách nghĩa vụ khỏi lần hoàn:** `CB-MONEY-829` luôn là một nghĩa vụ 750.000 đồng; `RF-829` là lần thực hiện đang dùng hạn mức đó. Mất phản hồi hoặc đổi lần thử không được nhân nghĩa vụ hay tạo hai khoản đang chờ trên cùng tiền.
4. **Giữ kết quả của bản xác nhận để phát lại:** gửi lại `PI-829/v7` trả quyết định D3 và tình trạng giải quyết mới nhất, không tự thử mua lại. Khách muốn mua giỏ khác phải xác nhận giá, hàng và ưu đãi của lần mua mới.

Các nhánh sau phải tách khỏi ca chính, không cộng tiền với nhau:

| Nhánh độc lập | Kết quả đúng |
| :--- | :--- |
| Chỉ ủy quyền 750.000, chưa thu | Xác minh và hủy/giải tỏa quyền thu phù hợp; không ghi một khoản hoàn tiền đã thu |
| Thu chưa rõ kết quả | Giữ hồ sơ xác minh; chặn chấp nhận sai và chặn khởi tạo thu/hoàn độc lập theo phỏng đoán |
| Chấp nhận hợp lệ thắng trước hết hạn, chỉ mất phản hồi | Giữ cam kết và quyền đã tiêu thụ; trả lại đơn cũ; không chạy kế hoạch bù của ca không chấp nhận |
| RF-829 báo thất bại cuối cùng đã xác minh | Nghĩa vụ 750.000 vẫn mở; chỉ lập lần thử thay thế khi xác định không còn lần tiền nào chưa rõ đang dùng cùng hạn mức |
| Bằng chứng cho thấy vẫn có cả chấp nhận và hết hạn trên cùng quyền | Mở ngoại lệ, chặn tác động nguy hiểm; không tự chọn xóa chấp nhận hoặc lấy hàng khách khác |

## 9. Xử lý kết quả chưa rõ, đến muộn và bù thất bại

### 9.1. Chưa rõ không bằng thất bại

Mất phản hồi khi yêu cầu hoàn được gửi ra ngoài không cho phép lập tức tạo mã hoàn khác. Cần truy vấn hoặc đối soát theo tham chiếu công việc hiện có; giữ hạn mức cho khoản chưa rõ. Nếu nguồn tiền xác nhận hoàn đã thành công, cập nhật nghĩa vụ đó thay vì phát sinh thêm khoản hoàn.

Tương tự, kết quả giải phóng hàng chưa rõ không cho phép cộng tồn trên màn hình. Nguồn quản lý quyền giữ phải chứng minh quyền đã kết thúc, không chỉ có một bản ghi “đã gửi lệnh giải phóng”.

### 9.2. Tiền đến sau quyết định không chấp nhận

Nếu đã chắc chắn không chấp nhận nhưng khoản thu tới muộn, việc cần làm là nối khoản thu vào đúng ý định và phát sinh hoặc cập nhật nghĩa vụ bù tương ứng. Không phục hồi đơn dựa trên thành công của tiền, vì hàng và ưu đãi có thể đã được cấp cho người khác.

Phải kiểm tra khoản thu muộn có phải chính giao dịch đã ghi nhận không. Một thông báo mới cho cùng `CHG-829` không làm tổng thu thành 1.500.000. Nếu có hai giao dịch thu thật khác nhau, đó là hai sự thật tiền cần đối soát và xử lý quyền hoàn; không gộp chỉ vì số tiền trùng nhau.

### 9.3. Một phần bù đã xong, phần khác chưa xong

Không “rút lại” việc trả tồn chỉ vì hoàn tiền thất bại. Hàng được trả lại vì không còn cam kết, trong khi tiền là nghĩa vụ riêng còn phải xử lý. Nếu chính sách có quan hệ phụ thuộc cụ thể, ghi rõ lý do và điều kiện; không áp dụng liên đới tùy tiện giữa mọi bước.

Cũng không giải phóng cùng lượt mã thêm lần nữa khi bắt đầu lại công việc bù tiền. Hồ sơ kế hoạch phải đánh dấu từng nghĩa vụ và tái sử dụng kết quả đã xác nhận, không chạy lại toàn bộ chuỗi một cách mù quáng.

### 9.4. Can thiệp thủ công vẫn phải tôn trọng hạn mức

Nhân viên cần thấy tác động gốc, nghĩa vụ, các lần thử và bằng chứng. Quyền can thiệp có thể cho phép yêu cầu kiểm tra hoặc lập lần thử thay thế, không có nghĩa được sửa trực tiếp số đã hoàn hoặc xóa lịch sử thất bại. Khi một người đang xử lý và người khác cùng bấm thao tác, phải có một quyết định hiệu lực trên phần hạn mức đó.

Nếu chuyển sang phương án trả tiền khác theo chính sách được phép và sự đồng ý cần thiết, hồ sơ phải giữ liên kết với cùng nghĩa vụ, chỉ rõ người nhận và loại trừ nguy cơ khoản hoàn nguồn cũ vẫn chạy. Không đề xuất tiền mặt như cách vượt qua trạng thái chưa rõ của một khoản hoàn đang xử lý.

## 10. Phân tích ưu đãi, phí và phạm vi một phần

### 10.1. Không chấp nhận toàn bộ khác chấp nhận một phần

Nếu cửa hàng chỉ có thể đáp ứng một phần giỏ, có ít nhất hai chính sách khả dĩ: không chấp nhận toàn bộ, hoặc đề nghị khách xác nhận lại một phần với giá và quyền lợi tương ứng. Không âm thầm chuyển từ chính sách thứ nhất sang thứ hai sau khi thu tiền.

Khi có cơ chế chấp nhận một phần được khách đồng ý trước và được mô tả rõ, kế hoạch bù phải tách phần đã thành cam kết khỏi phần không được chấp nhận. Các khoản giảm cấp đơn, phí giao và thuế có thể có quy tắc xử lý riêng. Chỉ dùng phân bổ theo tỷ lệ nếu đó là quy tắc đã được xác định; không lấy số đơn vị thiếu chia tổng đơn vị để suy tiền hoàn.

### 10.2. Phí và nguồn ưu đãi không phải cùng một loại tiền

Một mã giảm giá 80.000 đồng trong ca chính làm giảm nghĩa vụ thanh toán, không phải 80.000 đồng tiền khách đã trả. Không hoàn 750.000 rồi cộng thêm 80.000 thành 830.000 chỉ để “trả lại cả mã”. Giải phóng lượt mã là tác động quyền lợi riêng; hoàn tiền dựa trên số thực thu và nghĩa vụ được phép.

Điểm đã có sẵn mà khách dùng như phương tiện thanh toán, điểm khuyến mại và mã giảm giá có thể khác bản chất theo chính sách. Phải phân loại trước khi lập kế hoạch. Nếu một giỏ được trả bằng 500.000 từ thẻ và 200.000 số dư đã nạp theo giả định, bù tiền phải có liên kết hai nguồn; không mặc định hoàn toàn bộ về thẻ chỉ vì đó là nguồn dễ thao tác.

### 10.3. Các lượng không được nhập làm một

“Lượng giỏ 3”, “lượng giữ 2”, “lượng giải phóng 2” và “lượng khách khác đang giữ 1” là các số khác phạm vi. Không dùng tổng giỏ để bù quyền giữ còn hiệu lực. Nếu thiếu một quyền giữ, nhiệm vụ là xác minh tác động có tồn tại không, chứ không tự tạo một quyền giữ mới để sau đó giải phóng cho đủ bảng.

Với một quyền giữ đã được tiêu thụ cho đơn được chấp nhận, việc hủy sau đó có thể phải giải phóng hoặc điều chỉnh nguồn thực hiện khác. Không tái dùng hành động “hủy giữ trước chấp nhận” khi thực tế hàng đã chuyển bước. Bản đặc tả phải chỉ rõ đối tượng nghiệp vụ đang được điều chỉnh.

## 11. Tiêu chí nghiệm thu phải kiểm tra từng sổ

Các tiêu chí dưới đây dùng dữ kiện của ca chính nếu không ghi nhánh khác. Có thể diễn đạt Given–When–Then trong bộ kiểm thử; trọng tâm là kết quả chứng minh được.

| Mã | Cho trước | Khi | Kết quả cần kiểm chứng |
| :--- | :--- | :--- | :--- |
| AC01 | PI-829 chưa có chấp nhận; H-B đã hết hạn | Nhận kết quả thu CHG-829 | Không chấp nhận trên quyền cũ; tạo nghĩa vụ xử lý khoản đã thu |
| AC02 | H-A còn giữ hai áo | Bù do không chấp nhận | Giải phóng đúng hai áo theo H-A, không lấy lượng giỏ ba |
| AC03 | H-B đã hết hạn và bình đang thuộc giữ khác | Xử lý kế hoạch bù | Không giải phóng thêm bình, không thay quyền khách khác |
| AC04 | PR-829 đang giữ một lượt | Yêu cầu giải phóng được gửi lại | Tổng giải phóng vẫn một lượt; không nhân hạn mức |
| AC05 | Thu đã xác nhận 750.000 | Xác định nghĩa vụ hoàn toàn bộ | Hoàn được duyệt 750.000, gồm phí giao 30.000; không cộng thêm giảm giá |
| AC06 | RF-829 đang xử lý 750.000 | Nhân viên bấm tiếp tục hoàn | Trả lại công việc hiện có hoặc kết quả chờ, không tạo hoàn mới |
| AC07 | RF-829 thành công | Nhận lặp kết quả thành công | Tổng hoàn vẫn 750.000, thu ròng vẫn 0 |
| AC08 | Lần mua không được chấp nhận, đang hoàn | Khách gửi lại cùng xác nhận | Trả quyết định cũ và tình trạng hoàn, không tạo đơn/giữ/mã/thu mới |
| AC09 | Cùng mã ý định nhưng đổi số lượng | Nhận lần gửi mới | Trả xung đột; không sửa kế hoạch bù theo giỏ mới |
| AC10 | Chỉ có ủy quyền, chưa thu | Không thể chấp nhận | Hành động tiền đúng loại; không ghi đã hoàn tiền chưa từng thu |
| AC11 | Kết quả thu hoặc hoàn chưa rõ | Hết thời gian chờ phản hồi | Giữ trạng thái xác minh và hạn mức liên quan, không mặc định thất bại |
| AC12 | Chấp nhận hợp lệ đã thắng trước hết hạn | Phản hồi khách bị mất | Không bù; trả lại cùng đơn, giữ quyền đã tiêu thụ |
| AC13 | Hàng và mã đã bù xong, tiền hoàn thất bại cuối cùng | Chạy tiếp kế hoạch | Không bù lại hàng/mã; nghĩa vụ tiền vẫn mở và có bước xử lý rõ |
| AC14 | Hai nhân viên cùng thao tác cùng hạn mức | Chốt một lần thử bù | Tổng tác động không vượt nghĩa vụ, mỗi quyết định có bằng chứng |
| AC15 | Tất cả nghĩa vụ đã có kết quả thành công | Kết thúc kế hoạch | Đối chiếu đủ sổ đơn, hàng, ưu đãi, tiền và lịch sử, không chỉ nhìn thu ròng |
| AC16 | Một nghĩa vụ chuyển cho hỗ trợ | Đóng tác vụ tự động | Vẫn nhìn thấy nghĩa vụ chưa xong và chủ trách nhiệm, không báo khách đã hoàn |

Một kiểm tra “có đúng một đơn” không phát hiện hai lần giữ tồn hoặc hai lượt mã bị tiêu thụ. Một kiểm tra “thu ròng bằng không” cũng không chứng minh hoàn đúng người hoặc không giải phóng tồn hai lần. Các sổ phải đối chiếu riêng rồi mới tổng hợp.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hậu quả thực tế | Cách sửa yêu cầu |
| :--- | :--- | :--- |
| Mỗi khi bước báo lỗi thì chạy hành động ngược | Tác động chưa xảy ra vẫn bị “trả”, hạn mức tăng giả | Xác minh kết quả tác động gốc trước khi bù |
| Dùng số lượng giỏ để cộng lại tồn | Giải phóng cả phần chưa giữ hoặc đã hết hạn | Dùng mã giữ và phần lượng còn hiệu lực |
| Xóa đơn tạm sau thất bại | Mất dấu tiền; gửi lại dễ tạo lần mua khác | Giữ kết quả cùng mã ý định và quan hệ nghĩa vụ |
| Nhận lỗi kết nối như thất bại cuối cùng | Thu hoặc hoàn thêm trong khi giao dịch trước đã chạy | Phân biệt chưa rõ, thất bại xác minh và thành công |
| Dùng một cờ `compensated` cho toàn bộ | Hàng xong che tiền chưa xong | Tách trạng thái và số dư từng nghĩa vụ |
| Đánh dấu hoàn xong ngay khi gửi lệnh | Khách được báo đã nhận tiền chưa có bằng chứng | Chỉ ghi thành công theo nguồn kết quả được xác minh |
| Giải phóng lại mọi bước khi tiếp tục tiền | Tồn và lượt mã tăng thêm qua mỗi lần thử | Tái sử dụng kết quả con đã chốt, chỉ xử lý phần còn mở |
| Hoàn cả tiền mã giảm giá | Hoàn vượt số khách đã trả | Tách quyền dùng ưu đãi khỏi nguồn thanh toán |
| Thu thành công muộn thì tự khôi phục đơn | Bán vượt tồn hoặc lấy quyền giữ người khác | Giữ quyết định không chấp nhận; xử lý khoản tiền tới muộn |
| Lỗi gửi thư thì hủy đơn tự động | Phá cam kết vốn đã hợp lệ | Tách thành công tạo đơn khỏi truyền thông kết quả |
| Cho nhân viên tăng tiền hoàn trực tiếp | Vượt nghĩa vụ hoặc trùng công việc đang chờ | Điều chỉnh có phê duyệt, giới hạn và liên kết nguồn |
| Đóng kế hoạch khi chuyển hỗ trợ | Nghĩa vụ bị rơi khỏi báo cáo | Giữ chủ trách nhiệm, số dư và kết quả còn chờ |

## Bài thực hành

Các bài sau là các tình huống riêng, không cộng dồn số tiền hoặc kết quả với `PI-829`. Hãy tự lập bảng tác động trước khi mở phần đối chiếu.

### Bài 1. Giữ hàng đã xong nhưng không giữ được ưu đãi

Một lần mua `PI-A` có bốn quyển sách, đã giữ đủ bốn bằng `HA`. Mã được yêu cầu giảm 40.000 đồng là điều kiện khách xác nhận. Kết quả đã được xác minh: không tạo được lượt giữ mã nào do hết hạn mức. Chưa khởi tạo tiền và chưa chấp nhận. Chính sách không tự đổi sang mua không mã.

Yêu cầu: xác định kết quả lần mua, lượng hàng cần bù, hành động với ưu đãi và tiền; nêu đầu ra khi cùng yêu cầu được gửi lại; viết hai tiêu chí chống tác động lặp.

<details>
<summary>Gợi ý tự đối chiếu bài 1</summary>

Lần mua không được chấp nhận theo bản xác nhận hiện có. Giải phóng đúng quyền `HA` bốn quyển, không ghi một lượt “trả lại mã” vì đã xác minh không có tác động giữ mã. Không phát sinh hoàn tiền khi chưa có tiền. Cùng yêu cầu gửi lại trả lại kết quả không chấp nhận và tình trạng giải phóng hiện tại.

Hai tiêu chí phù hợp: cùng yêu cầu giải phóng `HA` không làm tổng giải phóng vượt bốn; gửi lại lần mua không tạo thêm quyền giữ hay lượt mã để thử lại ngầm. Nếu khách muốn mua không mã, phải có một lần xác nhận mới với giá được khách đồng ý.

</details>

### Bài 2. Chỉ một phần quyền giữ còn hiệu lực

`PI-B` đã giữ ba túi bằng `HB` và hai bình bằng `HC`. Trước chấp nhận, cả hai bình trong `HC` đã hết hạn, một khách khác giữ một bình. `HB` còn hiệu lực. Một lượt mã vẫn đang giữ. Chỉ có quyền ủy quyền thu 900.000 đồng, đã xác minh chưa thu. Chính sách là không chấp nhận toàn bộ khi thiếu hàng.

Yêu cầu: lập bảng bốn hành động xử lý chính; giải thích vì sao không được cộng lại năm sản phẩm hoặc hoàn 900.000 tiền đã thu; nêu trạng thái thông tin cho khách khi hủy ủy quyền đang chờ xác nhận.

<details>
<summary>Gợi ý tự đối chiếu bài 2</summary>

Các hành động là: giải phóng `HB` ba túi; ghi nhận `HC` đã hết hạn nên không giải phóng thêm; giải phóng đúng một lượt mã đang giữ; hủy/giải tỏa quyền thu 900.000 theo khả năng và bằng chứng nguồn tiền. Đồng thời đóng hồ sơ theo quyết định không chấp nhận, giữ mã theo dõi.

Năm là lượng giỏ, không phải lượng giữ còn hiệu lực. Cộng năm làm lặp tác động của `HC` và có thể ảnh hưởng quyền người khác. Vì chưa có thu thành công nên hành động tiền không phải hoàn khoản thu. Màn hình cần nói đơn chưa được chấp nhận và yêu cầu hủy/giải tỏa quyền thu đang xử lý; không nói đã trả lại 900.000 tiền đã thu hoặc đã chắc chắn giải tỏa khi chưa có xác nhận.

</details>

### Bài 3. Còn phải hoàn không phải dư địa tạo hoàn mới

`PI-C` không được chấp nhận, đã thu 640.000 đồng và được duyệt hoàn toàn bộ. Một lần hoàn `RC1` đã thành công 140.000; lần `RC2` đang xử lý 500.000. Hàng và mã đã giải phóng xong. Nhân viên thấy “còn phải hoàn 500.000” và muốn tạo `RC3` 500.000. Sau đó cùng thông báo thành công của `RC1` được nhận lại.

Yêu cầu: tính nghĩa vụ chưa đáp ứng, dư địa tạo hoàn mới và thu ròng hiện tại; quyết định có tạo `RC3` không; nêu kết quả sau thông báo `RC1` lặp và việc cần làm nếu `RC2` thất bại cuối cùng đã xác minh.

<details>
<summary>Gợi ý tự đối chiếu bài 3</summary>

Nghĩa vụ chưa đáp ứng bằng 640.000 − 140.000 = 500.000. Toàn bộ 500.000 đó đã dành cho `RC2` đang xử lý, nên dư địa tạo thêm bằng 0. Thu ròng thực tế hiện tại là 640.000 − 140.000 = 500.000; không trừ khoản đang chờ khỏi tiền đã hoàn thực tế.

Không tạo `RC3`. Nhận lại thông báo của cùng `RC1` không tăng số đã hoàn, vì một giao dịch thật chỉ được tính một lần. Nếu `RC2` thất bại cuối cùng được xác minh và không còn lần chưa rõ liên quan, nghĩa vụ 500.000 vẫn mở; có thể lập lần thử thay thế đúng hạn mức, giữ liên kết nghĩa vụ gốc. Không giải phóng lại hàng hoặc mã đã xong.

</details>

### Bài 4. Chọn đúng giữa tiếp tục và bù

Xét ba ca độc lập:

- `PI-D1`: đơn đã được chấp nhận hợp lệ, giữ hàng đã tiêu thụ, thu 420.000 thành công; chỉ phản hồi tới điện thoại bị mất.
- `PI-D2`: không được chấp nhận vì quyền giữ hàng đã hết; khoản thu 420.000 đến muộn, đã xác minh cùng một giao dịch; hàng đã thuộc giữ khác.
- `PI-D3`: có bản ghi chấp nhận nhưng cũng có bằng chứng cùng phần giữ đã bị giải phóng trước đó; chưa xác định quyết định nào hợp lệ. Đã thu 420.000.

Yêu cầu: cho mỗi ca, quyết định tiếp tục, bù hay mở ngoại lệ; xác định điều không được tự động làm; nêu đầu ra cho khách và chủ trách nhiệm. Viết ba tiêu chí nghiệm thu, mỗi ca một tiêu chí.

<details>
<summary>Gợi ý tự đối chiếu bài 4</summary>

| Ca | Quyết định phù hợp | Điều cấm suy diễn | Đầu ra và trách nhiệm |
| :--- | :--- | :--- | :--- |
| D1 | Trả lại cùng đơn và tiếp tục phần thông báo | Không bù tiền/tồn vì mất phản hồi | Khách thấy đơn đã chấp nhận; công việc gửi do luồng thông báo phụ trách |
| D2 | Giữ quyết định không chấp nhận, tạo/cập nhật nghĩa vụ hoàn 420.000 | Không lấy lại quyền khách khác hoặc phục hồi đơn vì tiền tới | Khách thấy tiền đã thu và trạng thái hoàn thực tế; người theo dõi bù tiền rõ |
| D3 | Mở ngoại lệ xác minh cam kết và quyền hàng | Không tự xóa chấp nhận, thu thêm hay bù tùy ý | Cho biết đang xác minh, không hứa giao hoặc đã hoàn; có người chịu trách nhiệm và bước tiếp theo |

Ba tiêu chí: gửi lại D1 chỉ trả cùng đơn, không đổi sổ tiền/tồn; nhận lại giao dịch thu D2 không tạo lần hoàn độc lập thứ hai; D3 không cho phát sinh tác động nguy hiểm khi chưa có quyết định có căn cứ và mọi điều chỉnh sau đó phải giữ lịch sử.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao có mã đơn tạm và thu tiền thành công vẫn chưa đủ để kết luận phải tiếp tục giao hàng?
2. Bù trừ khác việc đưa mọi số dư về đúng trạng thái trước lần mua ở điểm nào khi tài nguyên đã được khách khác giữ?
3. Vì sao “còn phải hoàn” lớn hơn 0 chưa chứng minh được phép tạo một lần hoàn mới?
4. Tại sao một quyền giữ đã hết hạn không cần thêm lần giải phóng dù giỏ vẫn chứa sản phẩm đó?
5. Mất phản hồi của khoản hoàn khác thất bại cuối cùng đã xác minh như thế nào đối với lần thử thay thế?
6. Khi tác vụ tự động chuyển cho hỗ trợ, cần giữ gì để không nhầm đã chuyển trách nhiệm với đã đáp ứng nghĩa vụ?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Cần bằng chứng chấp nhận hợp lệ theo bản xác nhận và chính sách. Mã tạm phục vụ truy vết, còn tiền chỉ xác nhận một tác động; nếu điều kiện giữ hàng đã mất thì tiếp tục giao có thể lấy quyền khách khác hoặc bán vượt tồn. Khoản thu phải được giải quyết theo quyết định có căn cứ.
2. Bù xử lý tác động của chính lần mua theo quyền và chính sách hiện tại, không ghi đè thay đổi hợp lệ của bên khác. Có thể giải phóng quyền giữ cũ hoặc hoàn tiền, nhưng không lấy lại chiếc bình đã được người khác giữ để tái tạo toàn bộ trạng thái cũ.
3. Số còn phải hoàn chỉ trừ khoản đã hoàn thành công, nên có thể bao gồm tiền đã dành cho lần đang xử lý hoặc chưa rõ. Dư địa tạo mới phải trừ cả phần này ở cấp nghĩa vụ và nguồn thu; nếu toàn bộ số còn lại đang được xử lý thì dư địa bằng 0.
4. Hết hạn đã là một căn cứ kết thúc quyền giữ. Giải phóng lại cùng phần lượng có thể làm tồn tăng giả hoặc ảnh hưởng quyền khác; chỉ xác minh và ghi nhận kết quả hết hạn, không dùng lượng giỏ để tạo thêm tác động ngược.
5. Mất phản hồi chưa chứng minh giao dịch không xảy ra, nên phải giữ hạn mức và xác minh theo tham chiếu cũ. Chỉ khi thất bại cuối cùng đã rõ và không còn công việc chưa rõ cùng hạn mức mới xét lần thử thay thế gắn cùng nghĩa vụ; không tự tạo nghĩa vụ hoàn khác.
6. Giữ mã nghĩa vụ và tác động nguồn, số lượng hoặc tiền còn mở, kết quả từng lần thử, người nhận trách nhiệm và bước tiếp theo. Trạng thái khách nhìn thấy vẫn phản ánh phần chưa giải quyết; đóng tác vụ gửi hoặc tự động không được báo đã hoàn tiền.

</details>

## Checklist nghiệm thu

- [ ] Chỉ ra ranh giới chấp nhận và bằng chứng để phân biệt chưa chấp nhận với cam kết hợp lệ chỉ thiếu thông báo.
- [ ] Mỗi quyết định gắn đúng mã ý định, chủ thể và phiên bản bản xác nhận; giỏ đổi không sửa ngầm kết quả cũ.
- [ ] Kiểm kê riêng tác động chưa xảy ra, đã thành công, hết hạn, đã bù và chưa rõ; không bù theo tên bước bị lỗi.
- [ ] Nghĩa vụ giải phóng ghi đúng mã giữ và lượng còn hiệu lực; không dùng lượng giỏ hoặc ảnh hưởng quyền giữ khách khác.
- [ ] Giải phóng ưu đãi bảo toàn cả hạn mức chương trình và khách theo chính sách; gửi lại không phục hồi hai lượt.
- [ ] Phân biệt hủy ủy quyền chưa thu với hoàn khoản đã thu; không ghi giao dịch hoàn cho tiền chưa từng thu.
- [ ] Tính và đối chiếu riêng tiền đã hoàn, đang xử lý hoặc chưa rõ, còn phải hoàn và dư địa tạo mới theo cả nghĩa vụ lẫn nguồn thu.
- [ ] Một nghĩa vụ có thể có lần thử thay thế nhưng không có hai tác động đang dùng trùng hạn mức; thông báo lặp không cộng tiền hoặc lượng lần hai.
- [ ] Có đúng một kết quả hiệu lực giữa chấp nhận và hết hạn; bằng chứng mâu thuẫn có luồng ngoại lệ cùng chủ trách nhiệm.
- [ ] Ca `PI-829` giải phóng hai áo và một lượt mã, không giải phóng thêm bình; thu và hoàn cùng 750.000, thu ròng 0.
- [ ] Khi bù tiền thất bại hoặc chuyển hỗ trợ, phần hàng/mã đã xong không chạy lại và nghĩa vụ tiền còn mở vẫn được theo dõi.
- [ ] Thông tin khách và vận hành phân biệt đã yêu cầu với đã thành công; kết thúc kế hoạch dựa trên từng sổ chứ không chỉ một cờ tổng.

## 12. Bản bàn giao phân tích cần chốt được điều gì?

Một bản thiết kế bù trừ dùng được không kết thúc ở hình vẽ “lỗi thì quay lại”. Nó phải chỉ rõ ranh giới chấp nhận, danh sách tác động bắt buộc, nguồn chứng minh kết quả và danh tính các nghĩa vụ ngược. Người đọc cần tìm được điều kiện bù, lượng/tiền tối đa, cách nhận diện gửi lại, thứ tự phụ thuộc và điều kiện hoàn tất của từng công việc.

Đối với ca chính, bản bàn giao phải giúp trả lời từ hai phía. Từ `PI-829`, có thể thấy vì sao không hình thành cam kết và tác động nào đã xử lý. Từ khoản hoàn 750.000 đồng, có thể lần về `CHG-829`, bản xác nhận `v7`, quyết định không chấp nhận và trạng thái các lần thử. Từ một quyền giữ, có thể chứng minh nó kết thúc theo hết hạn hay giải phóng mà không tác động lần hai.

Khi tổng kết, không chỉ hỏi “đã trả tiền chưa?”. Hãy đối chiếu riêng: có cam kết nào còn tồn tại; quyền hàng và ưu đãi nào còn giữ; tiền thực thu, thực hoàn và đang chờ bao nhiêu; có kết quả chưa rõ nào còn cần người xử lý; khách đang được thông báo đúng sự thật nào. Bù trừ tốt bảo toàn cả hàng, tiền, quyền lợi và lời hứa, đồng thời giữ nguyên bằng chứng về điều đã xảy ra.

## Tài liệu tham khảo

1. [Microsoft Azure Architecture Center — Compensating Transaction pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/compensating-transaction): Tra cách ghi nhận tiến độ bù, phụ thuộc nghiệp vụ, cạnh tranh và nhu cầu tiếp tục sau thất bại; không coi bù là ghi đè mọi thay đổi về trạng thái cũ.
2. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds): Tra khác biệt giữa hủy khoản chưa hoàn tất và hoàn khoản đã thu, các trạng thái hoàn cùng giới hạn theo khoản thu gốc. Chính sách hoàn phí của `PI-829` vẫn là giả định riêng của bài.
3. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tra nhận diện cùng yêu cầu và kiểm tra nội dung khi gửi lại; không dùng thời hạn chống lặp của nhà cung cấp thay cho lịch sử nghĩa vụ và tác động bù của cửa hàng.
