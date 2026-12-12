# Phân biệt gia hạn chứng chỉ với thay cặp khóa

Trong vòng đời xác thực bằng chứng chỉ số, chứng chỉ có thể sắp hết hạn, cần cập nhật thông tin hoặc phải thay thế sau khi khóa riêng bị lộ hay thuật toán không còn phù hợp. Hai thao tác thường được nhắc đến là **gia hạn chứng chỉ** (certificate renewal) và **thay cặp khóa** (key rotation hoặc rekeying). Chúng có liên quan nhưng không đồng nghĩa.

Gia hạn tập trung vào việc cấp một chứng chỉ mới để tiếp tục xác nhận danh tính hoặc thuộc tính của chủ thể trong một khoảng thời gian mới. Việc gia hạn có thể dùng lại cặp khóa hiện tại hoặc đi cùng một cặp khóa mới, tùy chính sách. Thay cặp khóa tạo ra khóa công khai và khóa riêng mới; chứng chỉ mới phải chứa khóa công khai mới đó. Khi khóa cũ bị xâm phạm hoặc không còn đáp ứng yêu cầu an toàn, chỉ gia hạn chứng chỉ bằng chính khóa cũ là không đủ.

Hiểu đúng hai thao tác giúp tổ chức lập kế hoạch hết hạn, tránh gián đoạn dịch vụ, giảm thời gian sử dụng khóa cũ và bảo đảm các bên tin cậy nhận đúng chứng chỉ trong giai đoạn chuyển đổi.

## 1. Chứng chỉ và cặp khóa có vòng đời liên quan nhưng khác nhau

Một cặp khóa bất đối xứng gồm khóa công khai và khóa riêng. Khóa công khai có thể được đưa vào chứng chỉ; khóa riêng phải được chủ thể bảo vệ và dùng để chứng minh quyền kiểm soát khóa hoặc tạo chữ ký theo giao thức. Chứng chỉ X.509 gắn khóa công khai với danh tính hoặc thuộc tính của chủ thể theo chính sách phát hành của CA.

Chứng chỉ có khoảng hiệu lực riêng, thường được thể hiện qua `notBefore` và `notAfter`. Cặp khóa cũng có vòng đời quản trị riêng: thời điểm tạo, thời gian được phép sử dụng, thời điểm ngừng sử dụng, thời điểm lưu trữ hoặc hủy. Thời hạn của chứng chỉ không tự động quyết định mọi khía cạnh vòng đời của khóa riêng.

Ví dụ, một chứng chỉ có thể hết hạn vào cuối tháng trong khi khóa riêng vẫn còn được lưu trữ. Điều đó không có nghĩa chủ thể được tiếp tục dùng chứng chỉ đã hết hạn để xác thực. Ngược lại, nếu khóa riêng bị lộ trước ngày hết hạn, chứng chỉ cần được xử lý ngay theo quy trình thu hồi và thay khóa; không chờ đến kỳ gia hạn định kỳ.

| Đối tượng | Điều được quản lý | Sự kiện kết thúc hoặc thay đổi thường gặp |
|---|---|---|
| Chứng chỉ | Danh tính/thuộc tính, khóa công khai, CA phát hành, mục đích và khoảng hiệu lực | Hết hạn, bị thu hồi, thay đổi danh tính hoặc chính sách |
| Cặp khóa | Khả năng tạo chữ ký hoặc thực hiện thao tác mật mã bằng khóa riêng tương ứng | Khóa bị lộ, thuật toán yếu, khóa quá cũ, thay đổi chính sách hoặc kết thúc nhu cầu sử dụng |
| Trust anchor và CA | Điểm tin cậy và thẩm quyền phát hành chứng chỉ | Thay đổi chính sách tin cậy, sự cố khóa CA, thay CA hoặc loại bỏ CA khỏi kho tin cậy |

## 2. Gia hạn chứng chỉ là gì?

Gia hạn chứng chỉ là quy trình yêu cầu và nhận chứng chỉ mới để tiếp tục sử dụng một danh tính hoặc dịch vụ. Trong nhiều hệ thống, gia hạn tạo ra một chứng chỉ mới có số sê-ri, thời hạn và chữ ký phát hành mới. CA có thể giữ nguyên chủ thể, các định danh và mục đích sử dụng, nhưng phải xác minh rằng yêu cầu vẫn phù hợp với chính sách cấp phát hiện hành.

Gia hạn không nhất thiết có nghĩa là sửa trường `notAfter` trong chứng chỉ cũ. Chứng chỉ X.509 đã được CA ký; thay đổi thời hạn hoặc bất kỳ trường được ký nào sẽ làm chữ ký cũ không còn hợp lệ. Thông thường, CA phát hành một chứng chỉ mới, được ký bằng khóa riêng của CA.

Quy trình gia hạn có thể gồm:

1. Theo dõi thời hạn và xác định thời điểm cần yêu cầu chứng chỉ mới.
2. Xác định danh tính, mục đích sử dụng và các định danh cần duy trì.
3. Quyết định giữ cặp khóa hiện tại hay tạo cặp khóa mới theo chính sách và đánh giá rủi ro.
4. Gửi yêu cầu cấp phát, kèm khóa công khai và bằng chứng cần thiết theo quy trình của CA.
5. CA xác minh thông tin, quyền kiểm soát định danh và các điều kiện phát hành.
6. Nhận chứng chỉ mới, kiểm tra nội dung và đường dẫn tin cậy.
7. Cài đặt hoặc phân phối chứng chỉ mới, xác minh hoạt động và quản lý thời điểm ngừng dùng chứng chỉ cũ.

Nếu dùng lại khóa cũ, gia hạn giúp tiếp tục sử dụng cặp khóa đó với chứng chỉ mới, nhưng không làm thay đổi khóa riêng. Nếu khóa cũ đã yếu hoặc bị xâm phạm, việc gia hạn theo cách này duy trì rủi ro cũ.

## 3. Thay cặp khóa là gì?

Thay cặp khóa là tạo một cặp khóa mới và chuyển hoạt động sang khóa mới. Khóa công khai mới được đưa vào yêu cầu cấp chứng chỉ; CA phát hành chứng chỉ mới chứa khóa công khai đó sau khi hoàn tất các bước xác minh. Khóa riêng mới được bảo vệ tại chủ thể hoặc trong nơi lưu trữ khóa được ủy quyền.

Thay khóa có thể diễn ra cùng lúc gia hạn chứng chỉ, nhưng hai việc vẫn có mục tiêu khác nhau:

- Gia hạn chứng chỉ cập nhật sự xác nhận của CA và khoảng hiệu lực của chứng chỉ.
- Thay cặp khóa thay đổi bí mật mật mã mà chủ thể dùng để chứng minh quyền kiểm soát.

Khi thay khóa, cần xác minh khóa công khai trong chứng chỉ mới thực sự tương ứng với khóa riêng mới. Không gửi khóa riêng cho CA hoặc bên xác thực trong quy trình cấp chứng chỉ thông thường; yêu cầu cấp phát thường chứa khóa công khai và có thể có chữ ký của yêu cầu để chứng minh quyền kiểm soát khóa riêng.

Thay khóa thường cần được ưu tiên trong các trường hợp:

- Có bằng chứng hoặc nghi ngờ hợp lý rằng khóa riêng đã bị lộ, sao chép trái phép hoặc sử dụng ngoài quyền hạn.
- Thuật toán, độ dài khóa hoặc tham số không còn đáp ứng chính sách mật mã.
- Khóa đã vượt quá thời gian sử dụng được tổ chức quy định.
- Chủ thể chuyển sang thiết bị, vùng lưu trữ hoặc cơ chế bảo vệ khóa mới.
- Tổ chức cần tách biệt khóa giữa các môi trường, dịch vụ hoặc mục đích sử dụng.
- Có thay đổi lớn về kiến trúc hoặc chính sách yêu cầu khóa mới.

## 4. So sánh gia hạn và thay cặp khóa

| Tiêu chí | Gia hạn dùng lại khóa | Gia hạn kèm thay khóa | Thay khóa ngoài kỳ gia hạn |
|---|---|---|---|
| Chứng chỉ | Cấp chứng chỉ mới | Cấp chứng chỉ mới | Thường cần chứng chỉ mới để chứa khóa công khai mới |
| Khóa công khai | Giữ nguyên | Thay đổi | Thay đổi |
| Khóa riêng | Giữ nguyên | Thay đổi | Thay đổi |
| Mục tiêu chính | Tiếp tục chứng nhận danh tính trong thời hạn mới | Tiếp tục chứng nhận và thay vật liệu khóa | Loại bỏ hoặc giảm phụ thuộc vào khóa cũ |
| Phù hợp khi | Khóa còn an toàn và chính sách cho phép tái sử dụng | Đến kỳ gia hạn và cần đổi khóa theo chính sách | Khóa bị lộ, yếu, cần ứng phó sự cố hoặc có yêu cầu thay khóa khẩn cấp |
| Rủi ro còn lại | Rủi ro liên quan khóa cũ tiếp tục tồn tại | Cần triển khai và chuyển đổi an toàn sang khóa mới | Có thể gây gián đoạn nếu không phối hợp cập nhật các bên liên quan |

Một yêu cầu gia hạn có thể tự động tạo khóa mới theo chính sách của tổ chức hoặc CA. Vì vậy, không nên suy luận chỉ từ nhãn “renewal” trên quy trình rằng khóa được giữ nguyên. Hãy kiểm tra khóa công khai trong chứng chỉ mới có giống khóa cũ hay không, và xác nhận chính sách có yêu cầu rekey hay không.

## 5. Khi nào có thể giữ lại cặp khóa?

Giữ lại cặp khóa trong một lần gia hạn có thể được cân nhắc khi khóa vẫn nằm trong thời gian sử dụng được phép, được bảo vệ tốt, thuật toán và tham số còn được chấp nhận, không có dấu hiệu xâm phạm và chính sách cho phép tái sử dụng.

Tuy vậy, tái sử dụng khóa kéo dài thời gian một khóa riêng duy nhất có thể bị khai thác nếu nó từng bị sao chép mà chưa bị phát hiện. Việc giữ khóa cũng có thể làm giảm khả năng phân biệt sự kiện trước và sau lần gia hạn trong hệ thống giám sát, hoặc khiến nhiều chứng chỉ có thời hạn khác nhau cùng phụ thuộc vào một khóa riêng.

Trước khi giữ khóa, cần xem xét:

- Khóa được tạo và bảo vệ ở đâu; có được xuất ra tệp hoặc sao chép qua nhiều hệ thống không?
- Có sự kiện bất thường, mất thiết bị, lộ thông tin xác thực hoặc truy cập trái phép nào không?
- Thuật toán và độ dài khóa có còn phù hợp với chính sách hiện hành và thời hạn dự kiến của chứng chỉ mới không?
- Khóa có được dùng chung cho nhiều dịch vụ hoặc môi trường có mức độ tin cậy khác nhau không?
- Tổ chức có giới hạn số lần gia hạn hoặc tổng thời gian sử dụng một cặp khóa không?
- Việc giữ khóa có làm khó quá trình thu hồi, kiểm toán hoặc xử lý sự cố không?

Nếu không thể xác định rõ tình trạng bảo vệ khóa, việc tạo cặp khóa mới thường giúp thiết lập một điểm bắt đầu sạch hơn. Quyết định cần theo chính sách và mức độ rủi ro của khóa, không chỉ theo sự thuận tiện của thao tác gia hạn.

## 6. Khi nào phải thay cặp khóa?

Nếu khóa riêng bị lộ hoặc nghi ngờ bị lộ, cần xem đó là sự cố bảo mật. Việc cấp một chứng chỉ mới với cùng khóa riêng không loại bỏ khả năng kẻ tấn công tiếp tục tạo chữ ký hoặc chứng minh quyền kiểm soát khóa. Trong tình huống này, cần tạo khóa mới, phát hành chứng chỉ mới và thu hồi chứng chỉ gắn với khóa bị xâm phạm theo quy trình thích hợp.

Một quy trình ứng phó điển hình gồm:

1. Xác định khóa và các chứng chỉ đang tham chiếu tới khóa đó.
2. Hạn chế hoặc ngừng sử dụng khóa bị ảnh hưởng; bảo toàn thông tin cần thiết để điều tra theo quy trình sự cố.
3. Thông báo cho CA hoặc đơn vị có thẩm quyền để yêu cầu thu hồi chứng chỉ bị ảnh hưởng.
4. Tạo cặp khóa mới bằng cơ chế sinh khóa an toàn và lưu khóa riêng trong môi trường được bảo vệ.
5. Gửi yêu cầu cấp chứng chỉ mới với khóa công khai mới và hoàn tất xác minh danh tính.
6. Cập nhật dịch vụ, thiết bị, đối tác và các bên tin cậy cần biết chứng chỉ mới.
7. Kiểm tra trạng thái thu hồi và ngừng sử dụng khóa cũ; xử lý bản sao lưu hoặc bản xuất theo quy trình.
8. Theo dõi để phát hiện việc tiếp tục dùng chứng chỉ hoặc khóa đã bị thu hồi.

Khi thay khóa do thuật toán hoặc chính sách, có thể lập kế hoạch chuyển đổi trước ngày hết hạn. Khi thay khóa do xâm phạm, ưu tiên là giảm ngay khả năng sử dụng khóa cũ; lịch chuyển đổi phải phản ánh mức độ khẩn cấp và nguy cơ gián đoạn.

## 7. Quy trình gia hạn dùng lại khóa

Trong trường hợp khóa được đánh giá là còn an toàn và chính sách cho phép tái sử dụng, quy trình có thể diễn ra như sau:

```text
Chứng chỉ sắp hết hạn
        │
        ▼
Đánh giá khóa riêng hiện tại
        │
        ├─ Không còn an toàn ──> Chuyển sang quy trình thay khóa
        │
        └─ Còn an toàn và được phép giữ
                    │
                    ▼
          Gửi yêu cầu gia hạn
                    │
                    ▼
          CA xác minh và phát hành
                    │
                    ▼
       Kiểm tra chứng chỉ mới
                    │
                    ▼
       Triển khai và xác minh hoạt động
                    │
                    ▼
       Ngừng chứng chỉ cũ đúng thời điểm
```

Trong quy trình này, khóa công khai trong chứng chỉ mới phải khớp với khóa công khai cũ nếu thực sự tái sử dụng cặp khóa. Số sê-ri và thời hạn chứng chỉ mới có thể khác; chữ ký CA cũng là chữ ký phát hành mới. Việc giữ khóa không có nghĩa chứng chỉ cũ được kéo dài hoặc chữ ký cũ được tái sử dụng.

## 8. Quy trình gia hạn kèm thay cặp khóa

Đây là lựa chọn thường phù hợp khi tổ chức muốn vừa tiếp tục danh tính vừa làm mới vật liệu khóa theo chu kỳ:

```text
Chứng chỉ sắp hết hạn
        │
        ▼
Đánh giá chính sách và rủi ro
        │
        ▼
Sinh cặp khóa mới
        │
        ▼
Tạo yêu cầu với khóa công khai mới
        │
        ▼
CA xác minh và phát hành chứng chỉ mới
        │
        ▼
Kiểm tra chứng chỉ và đường dẫn tin cậy
        │
        ▼
Cài đặt, thử nghiệm và chuyển lưu lượng
        │
        ▼
Ngừng chứng chỉ và khóa cũ theo kế hoạch
```

Trước khi phát hành, cần kiểm tra yêu cầu có đúng chủ thể, SAN, mục đích sử dụng và các thuộc tính được phép hay không. Sau khi nhận chứng chỉ, cần xác minh khóa công khai trong chứng chỉ khớp với cặp khóa mới, chuỗi chứng chỉ nối tới trust anchor phù hợp và các bên tin cậy có thể xác thực danh tính.

Nếu chứng chỉ mới được triển khai trên nhiều thiết bị hoặc dịch vụ, cần lập danh sách tất cả nơi sử dụng khóa cũ. Chỉ thay ở một điểm có thể để lại các bản sao cũ vẫn hoạt động và tiếp tục tạo ra rủi ro.

## 9. Chuyển đổi không gián đoạn và thời gian chồng lấp

Một thay đổi chứng chỉ hoặc khóa có thể ảnh hưởng đến kết nối đang hoạt động, đối tác tích hợp, thiết bị và các quy trình xác thực. Để giảm gián đoạn, tổ chức thường cần một giai đoạn chuyển tiếp có kiểm soát:

- Phát hành và phân phối chứng chỉ mới trước thời điểm chứng chỉ cũ hết hạn, nếu chính sách cho phép.
- Cài đặt khóa riêng mới và chứng chỉ tương ứng vào nơi lưu trữ được bảo vệ.
- Kiểm tra các bên tin cậy có chấp nhận chuỗi, thuật toán, SAN và mục đích của chứng chỉ mới không.
- Cập nhật cấu hình hoặc kho chứng chỉ của các bên liên quan nếu cần.
- Chuyển dần lưu lượng hoặc phiên xác thực sang chứng chỉ mới.
- Theo dõi lỗi xác thực, lỗi lựa chọn chứng chỉ và các kết nối vẫn sử dụng chứng chỉ cũ.
- Ngừng chứng chỉ cũ và xóa hoặc vô hiệu hóa khóa cũ khi đã đáp ứng điều kiện chuyển đổi.

Thời gian chồng lấp không có nghĩa hai khóa được sử dụng vô thời hạn. Nó là khoảng thời gian có giới hạn để triển khai và xác minh. Nếu khóa cũ bị xâm phạm, việc duy trì song song có thể không an toàn; khi đó cần ưu tiên thu hồi, chặn sử dụng khóa cũ và chấp nhận phương án chuyển đổi khẩn cấp theo kế hoạch ứng phó.

Một số giao thức hoặc hệ thống cho phép một chủ thể cung cấp nhiều chứng chỉ hoặc lựa chọn chứng chỉ theo thuật toán, danh tính và khả năng của bên đối tác. Điều này có thể hỗ trợ chuyển đổi, nhưng cần kiểm tra rõ chứng chỉ nào thực sự được chọn trong từng phiên. Không nên cho rằng chỉ cài chứng chỉ mới là mọi bên đã tự động chuyển sang sử dụng nó.

## 10. Ảnh hưởng đến các bên tin cậy và dữ liệu phụ thuộc

Khi thay cặp khóa, các bên tin cậy có thể cần nhận chứng chỉ mới và xác minh lại đường dẫn. Những hệ thống lưu dấu vân tay chứng chỉ (certificate fingerprint), ghim khóa công khai (public key pinning) hoặc ánh xạ danh tính với khóa cụ thể có thể cần cập nhật. Nếu không cập nhật, một chứng chỉ mới hợp lệ theo PKI vẫn có thể bị ứng dụng từ chối do chính sách ghim cũ.

Các điểm cần rà soát:

- Kho chứng chỉ và cấu hình lựa chọn chứng chỉ trên máy chủ, thiết bị hoặc dịch vụ.
- Đối tác kết nối, hệ thống tích hợp và các bên xác thực hai chiều.
- Cấu hình ghim chứng chỉ hoặc ghim khóa công khai, nếu có.
- Cơ chế sao lưu, phục hồi và phân phối chứng chỉ.
- Quy tắc giám sát ngày hết hạn, cảnh báo và kiểm tra trạng thái thu hồi.
- Các quy trình nghiệp vụ dựa trên chữ ký số được tạo bởi khóa cũ.

Nếu khóa cũ đã ký dữ liệu trong quá khứ, việc thay khóa không tự động làm mất giá trị của chữ ký đã tạo. Tuy nhiên, việc xác minh chữ ký dài hạn có thể cần dữ liệu chứng cứ về thời điểm ký, trạng thái chứng chỉ và chính sách lưu trữ. Không được dùng chứng chỉ mới để suy luận rằng mọi chữ ký cũ đều hợp lệ hoặc không hợp lệ.

## 11. Rủi ro khi gia hạn mà không thay khóa

Giữ nguyên khóa có thể đơn giản hóa triển khai, nhưng có những rủi ro cần đánh giá:

- **Kéo dài thời gian phơi lộ:** nếu khóa riêng từng bị sao chép mà chưa phát hiện, chứng chỉ mới vẫn gắn với khóa đó.
- **Dùng chung khóa quá rộng:** một khóa được sử dụng cho nhiều dịch vụ hoặc môi trường có thể khiến một sự cố ảnh hưởng đến nhiều phạm vi.
- **Không đáp ứng chính sách:** tổ chức có thể yêu cầu thay khóa định kỳ hoặc khi đổi thuật toán, dù chứng chỉ chưa hết hạn.
- **Khó điều tra sự cố:** nhiều chứng chỉ liên tiếp cùng dùng một khóa có thể làm việc phân biệt giai đoạn sử dụng phức tạp hơn.
- **Tích lũy nợ kỹ thuật:** khóa cũ có thể bị ràng buộc với thiết bị, bản sao lưu hoặc cấu hình mà tổ chức không còn kiểm soát đầy đủ.

Ngược lại, thay khóa quá thường xuyên mà không có kế hoạch có thể làm tăng nguy cơ lỗi thao tác, mất khóa, gián đoạn kết nối hoặc cập nhật thiếu đồng bộ. Mục tiêu là chọn chu kỳ phù hợp với mức độ nhạy cảm, thời gian sử dụng khóa, khả năng bảo vệ và năng lực vận hành.

## 12. Lập kế hoạch và kiểm soát vòng đời

Quản lý gia hạn và thay khóa cần được tích hợp vào quy trình quản lý tài sản và ứng phó sự cố. Một kế hoạch hiệu quả thường có:

1. **Danh mục chứng chỉ:** ghi nhận chủ thể, CA phát hành, số sê-ri, SAN, mục đích, nơi triển khai và ngày hết hạn.
2. **Liên kết với khóa:** nhận diện khóa đang dùng, nơi lưu trữ, chủ sở hữu, thuật toán và thời điểm tạo; không lưu khóa riêng vào danh mục.
3. **Chính sách gia hạn:** quy định thời điểm bắt đầu, người chịu trách nhiệm, bước xác minh và thời gian dự phòng trước khi hết hạn.
4. **Chính sách thay khóa:** xác định chu kỳ, điều kiện bắt buộc thay khóa, thuật toán được chấp nhận và yêu cầu bảo vệ khóa.
5. **Quy trình chuyển tiếp:** quy định triển khai, kiểm thử, chồng lấp, cập nhật bên tin cậy và ngừng chứng chỉ cũ.
6. **Ứng phó sự cố:** xác định đầu mối thu hồi, thay khóa khẩn cấp, thông báo đối tác và kiểm tra việc ngừng sử dụng khóa bị lộ.
7. **Kiểm toán:** lưu dấu vết phát hành, phê duyệt, thay khóa, thu hồi và xác minh triển khai; không ghi bí mật mật mã vào log.

Việc tự động hóa cảnh báo hoặc quy trình gia hạn có thể giảm lỗi do quên thời hạn. Tuy nhiên, tự động hóa không nên bỏ qua đánh giá khóa: một hệ thống chỉ tự động cấp chứng chỉ mới với cùng khóa cũ có thể duy trì một khóa đã yếu hoặc bị xâm phạm.

## 13. Các tình huống minh họa

| Tình huống | Hành động phù hợp | Lý do |
|---|---|---|
| Chứng chỉ sắp hết hạn, khóa được bảo vệ tốt, thuật toán còn phù hợp, chính sách cho phép giữ khóa | Có thể gia hạn với cùng cặp khóa hoặc thay khóa theo chu kỳ | Quyết định dựa trên đánh giá rủi ro và chính sách, không chỉ dựa vào hạn chứng chỉ |
| Chứng chỉ sắp hết hạn và tổ chức yêu cầu làm mới khóa mỗi chu kỳ | Gia hạn kèm thay cặp khóa | Vừa có chứng chỉ mới vừa đáp ứng chính sách thay khóa |
| Khóa riêng bị lộ dù chứng chỉ còn thời hạn dài | Thu hồi chứng chỉ bị ảnh hưởng, thay cặp khóa và cấp chứng chỉ mới | Gia hạn bằng khóa cũ không loại bỏ quyền sử dụng trái phép của kẻ tấn công |
| Thuật toán hoặc độ dài khóa không còn được chấp nhận | Tạo cặp khóa với thuật toán/tham số được phê duyệt và xin chứng chỉ mới | Thay đổi chứng chỉ mà vẫn giữ khóa cũ không giải quyết điểm yếu mật mã |
| Chứng chỉ mới đã được cấp nhưng một đối tác vẫn ghim khóa cũ | Cập nhật và xác minh chính sách ghim theo quy trình được phê duyệt | PKI hợp lệ không tự thay đổi cấu hình riêng của bên tin cậy |
| Dịch vụ có nhiều bản sao triển khai ở các địa điểm khác nhau | Lập kế hoạch phân phối và chuyển đổi có theo dõi | Tránh một số điểm tiếp tục dùng chứng chỉ hoặc khóa cũ ngoài dự kiến |

## 14. Danh sách rà soát trước khi gia hạn hoặc thay khóa

Trước khi bắt đầu, hãy xác nhận:

- Chứng chỉ nào sắp hết hạn hoặc cần thay thế? Có bao nhiêu dịch vụ và thiết bị đang sử dụng nó?
- Khóa riêng hiện tại có dấu hiệu bị lộ, sao chép trái phép hoặc dùng sai mục đích không?
- Thuật toán, độ dài khóa và thời gian sử dụng có còn phù hợp với chính sách không?
- Lần gia hạn này được phép giữ khóa hay phải tạo khóa mới?
- Nếu thay khóa, nơi tạo và lưu khóa mới có được bảo vệ và phân quyền phù hợp không?
- Chứng chỉ mới có đúng danh tính, SAN, mục đích, thời hạn và CA phát hành không?
- Khóa công khai trong chứng chỉ mới có khớp với khóa riêng mới không?
- Đường dẫn chứng chỉ có thể được xây dựng và xác thực bởi các bên tin cậy không?
- Các đối tác, thiết bị, cấu hình ghim và hệ thống tích hợp đã sẵn sàng chuyển đổi chưa?
- Thời gian chồng lấp và thời điểm ngừng khóa cũ đã được xác định rõ chưa?
- Nếu khóa cũ bị lộ, chứng chỉ cũ đã được thu hồi và việc sử dụng khóa cũ đã bị chặn chưa?
- Có kế hoạch kiểm thử, giám sát, phục hồi và ghi nhận sau chuyển đổi không?

Gia hạn chứng chỉ duy trì sự xác nhận của CA trong một thời hạn mới; thay cặp khóa làm mới vật liệu mật mã mà chủ thể kiểm soát. Có thể thực hiện cả hai cùng lúc, nhưng không nên đánh đồng chúng. Khi khóa còn an toàn, việc giữ khóa cần được cho phép rõ ràng theo chính sách. Khi khóa bị lộ, yếu hoặc không còn đáp ứng yêu cầu, cần thay khóa và xử lý chứng chỉ cũ tương ứng. Quy trình tốt kết hợp theo dõi vòng đời, xác minh chứng chỉ mới, chuyển đổi có kiểm soát và ngừng sử dụng khóa cũ đúng thời điểm.
