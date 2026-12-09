# Khai báo trạng thái mong muốn thay vì chuỗi lệnh cập nhật

Trong hệ thống cần duy trì lâu dài, việc mô tả từng lệnh để tạo ra một trạng thái thường không đủ. Một dịch vụ có thể khởi động thành công hôm nay nhưng ngày mai một máy bị lỗi, một cấu hình bị sửa thủ công hoặc một thành phần phụ thuộc chưa sẵn sàng. Nếu chương trình chỉ chạy một chuỗi lệnh một lần, trạng thái mong muốn có thể nhanh chóng lệch khỏi trạng thái thực tế.

Mô hình desired state giải quyết vấn đề bằng cách khai báo **hệ thống cần ở trạng thái nào**. Một controller hoặc engine quan sát trạng thái thực tế, so sánh với trạng thái đích rồi thực hiện các thay đổi cần thiết. Khi có sự cố hoặc thay đổi bên ngoài, quá trình đối soát tiếp tục diễn ra để đưa hệ thống trở lại trạng thái mong muốn.

Đây là một dạng lập trình khai báo: người dùng nêu kết quả và các ràng buộc, còn controller quyết định các thao tác cụ thể để đạt tới kết quả đó. Controller vẫn thực hiện các hành động mệnh lệnh ở bên trong; điểm khác biệt là hành động được chọn dựa trên chênh lệch giữa trạng thái thực tế và trạng thái đích.

## 1. Từ chuỗi lệnh sang mô tả trạng thái đích

Giả sử cần vận hành dịch vụ `checkout` với ba bản sao, dùng phiên bản ứng dụng `v4` và chỉ nhận lưu lượng khi bản sao đã sẵn sàng.

Một quy trình mệnh lệnh có thể mô tả các bước:

```text
1. Tạo ba instance của checkout.
2. Cài phiên bản v4 lên từng instance.
3. Cấu hình cổng dịch vụ.
4. Khởi động ứng dụng.
5. Chờ kiểm tra sức khỏe thành công.
6. Đưa instance sẵn sàng vào bộ cân bằng tải.
```

Chuỗi lệnh này nói cách thực hiện một lần. Nếu một instance bị xóa sau bước 6, chuỗi lệnh không tự chạy lại để tạo instance thay thế. Nếu chạy lại toàn bộ quy trình mà không thiết kế thao tác lặp an toàn, nó có thể tạo tài nguyên trùng hoặc gây gián đoạn.

Với desired state, người dùng mô tả trạng thái đích:

```yaml
service: checkout
spec:
  replicas: 3
  image: registry.example/checkout:v4
  port: 8080
  readiness:
    path: /health/ready
    initialDelaySeconds: 5
```

Đây là YAML minh họa cho một DSL giả định, không phải schema của một nền tảng cụ thể. Cấu hình nói rằng dịch vụ cần có ba bản sao chạy phiên bản `v4`, lắng nghe cổng 8080 và phải vượt qua kiểm tra sẵn sàng. Người khai báo không cần chỉ định instance nào được tạo trước hoặc phải gọi bao nhiêu lệnh khởi động.

Nếu một bản sao bị mất, controller nhận biết số bản sao thực tế thấp hơn ba và tạo bản thay thế. Nếu phiên bản mong muốn đổi từ `v4` sang `v5`, controller lập kế hoạch cập nhật để hệ thống tiến đến phiên bản mới theo chính sách triển khai.

## 2. Phân biệt desired state, actual state và status

Một hệ thống desired state thường cần phân biệt ba khái niệm:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Desired state | Trạng thái người dùng yêu cầu | Có 3 bản sao, dùng image `v4` |
| Actual state | Trạng thái đang quan sát được trong môi trường | Hiện có 2 bản sao khỏe mạnh, cả hai đang dùng `v4` |
| Status | Báo cáo tiến độ và kết quả đối soát | Đã quan sát phiên bản cấu hình mới; còn thiếu 1 bản sao |

`spec` thường chứa mong muốn của người dùng. `status` thường do controller cập nhật để báo điều nó đã quan sát và thực hiện được. Người dùng nên thay đổi `spec` qua giao diện được hỗ trợ; không nên tự ghi vào `status` nếu đó là phần controller sở hữu.

Ví dụ một trạng thái báo cáo có thể có dạng:

```yaml
status:
  observedGeneration: 12
  readyReplicas: 2
  availableReplicas: 2
  conditions:
    - type: Ready
      status: "False"
      reason: ReplicasNotReady
      message: "2 of 3 replicas are ready"
```

Các trường trên là ví dụ theo kiểu thiết kế API thường gặp. Không phải nền tảng nào cũng dùng đúng tên hoặc cấu trúc này. Ý nghĩa chung là status phải cho biết controller đã quan sát phiên bản spec nào và trạng thái thực tế hiện tại ra sao.

## 3. Controller hoạt động bằng vòng lặp reconciliation

Thành phần trung tâm của desired state thường là controller. Nó liên tục đối soát trạng thái đích với trạng thái quan sát được.

```text
       Người dùng khai báo spec
                 |
                 v
        Lưu trạng thái mong muốn
                 |
                 v
        Controller nhận sự kiện
                 |
                 v
       Đọc desired state và actual state
                 |
                 v
       Tính chênh lệch / lập kế hoạch
                 |
                 v
       Thực hiện thay đổi cần thiết
                 |
                 v
       Quan sát lại trạng thái thực tế
                 |
                 +------> Cập nhật status
                 |
                 v
       Đã đạt trạng thái mong muốn?
             /          \
           Chưa          Rồi
            |              |
            v              v
       Thử lại / chờ     Tiếp tục quan sát
       sự kiện mới       và đối soát định kỳ
```

Vòng lặp khái quát gồm các bước:

1. **Đọc mong muốn:** lấy spec mới nhất cùng metadata và phiên bản của nó.
2. **Quan sát thực tế:** truy vấn các tài nguyên, tiến trình hoặc dịch vụ liên quan.
3. **So sánh:** xác định thuộc tính nào đã đúng, thiếu, sai hoặc đang chuyển trạng thái.
4. **Lập kế hoạch:** chọn các hành động cần thiết, có xét phụ thuộc và chính sách an toàn.
5. **Thực thi:** tạo, cập nhật, khởi động, dừng hoặc xóa tài nguyên phù hợp.
6. **Quan sát lại:** xác nhận thay đổi đã có hiệu lực và cập nhật status.

Controller có thể được kích hoạt bởi sự kiện như spec thay đổi, tài nguyên được tạo hoặc một thao tác thất bại. Nó cũng có thể chạy đối soát định kỳ để phát hiện drift mà sự kiện không báo được. Một lần reconcile thường chỉ thực hiện một phần công việc; controller có thể cần nhiều vòng lặp mới đạt trạng thái ổn định.

## 4. Reconciliation không phải là chạy lại nguyên chuỗi lệnh

Một controller tốt không giả định lần chạy trước đã hoàn tất toàn bộ công việc. Mỗi lần đối soát phải đọc trạng thái hiện tại rồi quyết định việc gì còn cần làm.

Ví dụ, spec yêu cầu ba bản sao:

| Actual state | Hành động có thể cần |
|---|---|
| Chưa có bản sao nào | Tạo các bản sao theo giới hạn triển khai |
| Có 2 bản sao khỏe mạnh | Tạo thêm 1 bản sao |
| Có đúng 3 bản sao khỏe mạnh | Không cần thay đổi số lượng |
| Có 4 bản sao | Giảm về 3 theo chính sách an toàn |
| Có 3 bản sao nhưng 1 bản dùng phiên bản cũ | Cập nhật bản cũ theo chiến lược triển khai |

Hành động cụ thể còn phụ thuộc trạng thái chuyển tiếp, khả năng tài nguyên, chính sách rollout và mức độ sẵn sàng. Bảng chỉ mô tả hướng điều chỉnh, không phải quy tắc phải xóa ngay một bản sao khi đang có bốn.

Điểm quan trọng là controller ra quyết định dựa trên trạng thái hiện tại. Nếu một lệnh tạo bản sao đã thành công nhưng phản hồi bị mất, vòng lặp tiếp theo quan sát thấy bản sao đã tồn tại và không tạo thêm bản sao thứ tư ngoài ý muốn.

## 5. Idempotence giúp đối soát an toàn khi chạy lặp

Reconciliation thường được gọi nhiều lần, kể cả khi trạng thái không đổi. Vì vậy, thao tác cần được thiết kế sao cho việc lặp lại không tạo ra thay đổi ngoài ý muốn.

Một thao tác idempotent có tính chất: áp dụng cùng một yêu cầu nhiều lần cho cùng trạng thái sẽ dẫn đến cùng trạng thái cuối như áp dụng một lần.

Ví dụ, thao tác:

```text
ensure replica count = 3
```

có thể kiểm tra số bản sao hiện có rồi tạo hoặc loại bỏ phần chênh lệch. Khi đã có ba bản sao phù hợp, lần gọi tiếp theo không cần tạo thêm bản sao.

Ngược lại, thao tác:

```text
create one replica
```

mỗi lần chạy đều tạo thêm một bản sao. Nếu controller gọi lại sau timeout mà không biết lần trước đã thành công hay chưa, số bản sao có thể vượt mục tiêu.

Idempotence không có nghĩa mọi hành động đều không có tác dụng phụ. Tạo tài nguyên, gửi thông báo hoặc ghi audit vẫn là tác dụng phụ. Cần dùng định danh ổn định, kiểm tra tồn tại, khóa chống trùng hoặc cơ chế idempotency key để retry không tạo hiệu ứng lặp ngoài ý muốn.

## 6. Convergence: hệ thống tiến dần về trạng thái đích

Một controller hướng tới convergence (hội tụ): sau một số vòng đối soát và khi các điều kiện vận hành cho phép, trạng thái thực tế tiến tới trạng thái mong muốn.

Có thể mô tả trực giác bằng khoảng cách:

\[
\Delta = distance(Actual, Desired)
\]

Controller chọn hành động để giảm `Δ`. Khi các thuộc tính được quản lý đều đạt giá trị mong muốn, khoảng cách theo mô hình so sánh bằng 0 và hệ thống ở trạng thái ổn định.

Đây là mô hình khái niệm. Trong thực tế, không phải mọi thuộc tính đều có một khoảng cách số học. Engine có thể so sánh tập tài nguyên, phiên bản, điều kiện sẵn sàng hoặc các quan hệ phụ thuộc. Một số trạng thái có thể dao động hoặc không hội tụ nếu môi trường liên tục thay đổi.

Hội tụ thường cần các giả định:

- Spec hợp lệ và có thể thực hiện trong môi trường hiện tại.
- Tài nguyên cần thiết cuối cùng sẽ khả dụng.
- Controller có quyền thực hiện các thay đổi được yêu cầu.
- Các thao tác có thể retry và quan sát lại sau lỗi.
- Nhiều controller không liên tục ghi đè lẫn nhau.
- Chính sách xử lý lỗi và phụ thuộc không tạo vòng lặp vô hạn.

Nếu spec yêu cầu mười bản sao nhưng hạn mức tài nguyên chỉ cho phép sáu, controller không thể hội tụ đến đúng trạng thái đó. Nó cần báo trạng thái thiếu tài nguyên thay vì liên tục tuyên bố thành công.

## 7. Drift: trạng thái thực tế lệch khỏi cấu hình

Drift là sự khác biệt giữa trạng thái thực tế và trạng thái được quản lý trong spec. Drift có thể xuất hiện khi:

- Một người sửa cấu hình hoặc tài nguyên trực tiếp ngoài controller.
- Một tiến trình bị dừng hoặc máy chủ bị lỗi.
- Một công cụ khác thay đổi thuộc tính do controller quản lý.
- Một tài nguyên bị xóa thủ công.
- Một chính sách hoặc mặc định nền tảng thay đổi.

Ví dụ, spec yêu cầu ba bản sao nhưng người vận hành giảm thủ công xuống hai. Ở lần reconcile tiếp theo, controller có thể phát hiện drift và tạo lại bản sao thứ ba.

Không phải drift nào cũng nên tự động sửa. Với một số hệ thống, controller có thể:

1. Tự động đưa thuộc tính được quản lý về giá trị trong spec.
2. Chỉ cảnh báo để người vận hành xem xét.
3. Bỏ qua trường không thuộc quyền sở hữu của controller.
4. Từ chối ghi đè nếu phát hiện xung đột với một bên quản lý khác.

Chính sách này cần được công bố rõ. Nếu người vận hành có thể sửa trực tiếp một thuộc tính nhưng controller luôn hoàn nguyên nó, giao diện vận hành phải giúp họ hiểu nguồn sự thật nằm ở đâu và cần thay đổi spec nào.

## 8. Desired state không có nghĩa mọi thao tác chạy cùng lúc

Một cấu hình có thể khai báo nhiều tài nguyên: mạng, ổ đĩa, cơ sở dữ liệu và ứng dụng. Thứ tự các dòng trong file cấu hình không nhất thiết quy định thứ tự tạo tài nguyên.

Nếu ứng dụng cần database trước, mô hình phải biểu diễn dependency hoặc readiness condition. Chỉ biết database đã được tạo chưa đủ; ứng dụng thường cần database chấp nhận kết nối và schema đã sẵn sàng.

Ví dụ quan hệ phụ thuộc:

```text
Database provisioned
        |
        v
Database accepts connections
        |
        v
Schema migration completed
        |
        v
Application rollout
        |
        v
Traffic enabled after readiness
```

Đây thường là thứ tự một phần: các bước phụ thuộc phải theo quan hệ trước-sau, còn những tài nguyên độc lập có thể được xử lý song song. Cách mô tả dependency rõ ràng giúp controller tối ưu thời gian mà vẫn giữ các điều kiện cần thiết.

Nếu các tài nguyên tạo thành vòng phụ thuộc, hệ thống có thể không tìm được thứ tự thực hiện. Cần phát hiện chu trình và báo lỗi cấu hình, hoặc thiết kế lại để một tài nguyên có thể khởi tạo ở trạng thái chưa hoàn chỉnh rồi hội tụ sau khi thành phần còn lại xuất hiện.

## 9. Phân biệt created, ready và available

Một tài nguyên được tạo thành công không có nghĩa nó đã sẵn sàng phục vụ. Ví dụ, container có thể đã chạy nhưng ứng dụng chưa mở cổng; database có thể đã tồn tại nhưng chưa hoàn tất khôi phục dữ liệu.

Vì vậy, trạng thái mong muốn nên mô tả cả điều kiện sẵn sàng nếu nghiệp vụ cần:

- **Created:** tài nguyên đã được tạo trong hệ thống quản lý.
- **Running:** tiến trình hoặc workload đang chạy.
- **Ready:** kiểm tra sẵn sàng của ứng dụng đã thành công.
- **Available:** tài nguyên đáp ứng chính sách khả dụng, có thể bao gồm số lượng bản sao khỏe mạnh tối thiểu.

Các tên và định nghĩa cụ thể phụ thuộc nền tảng. Khi thiết kế controller, cần nêu rõ điều kiện nào làm cho tài nguyên được coi là sẵn sàng và thời điểm nào lưu lượng được chuyển đến nó.

## 10. Spec và status cần có phiên bản quan sát

Controller có thể đang xử lý một spec cũ trong khi người dùng đã gửi spec mới. Nếu status chỉ nói “đã thành công” mà không chỉ ra nó tương ứng với phiên bản nào, người đọc có thể hiểu nhầm trạng thái cũ là kết quả của yêu cầu mới.

Một API có thể gắn số generation tăng lên mỗi lần spec thay đổi. Controller ghi nhận generation đã quan sát trong status. Khi `observedGeneration` nhỏ hơn `metadata.generation`, điều đó cho biết status chưa phản ánh đầy đủ spec mới nhất.

Ví dụ khái niệm:

```yaml
metadata:
  generation: 13
spec:
  replicas: 4
status:
  observedGeneration: 12
  readyReplicas: 3
```

Controller mới quan sát spec generation 12, trong khi mong muốn hiện tại là generation 13. Ứng dụng không nên báo trạng thái đã hội tụ theo spec mới chỉ dựa vào `readyReplicas: 3`.

`observedGeneration` là một mẫu thiết kế phổ biến, không phải trường bắt buộc của mọi API. Ý tưởng quan trọng là status cần chỉ rõ mức độ cập nhật của quá trình reconcile.

## 11. Trường bị bỏ qua, null và collection rỗng có thể khác nhau

Trong cấu hình desired state, một trường không xuất hiện không nhất thiết có nghĩa là giá trị rỗng. Tùy API, các trường hợp sau có thể khác nhau:

| Cách biểu diễn | Ý nghĩa có thể có |
|---|---|
| Bỏ trường `members` | Dùng mặc định, giữ giá trị hiện tại hoặc không quản lý trường này |
| `members: null` | Xóa giá trị, đặt về null hoặc bị schema từ chối |
| `members: []` | Khai báo rõ collection không có phần tử |
| `replicas: 0` | Yêu cầu không chạy bản sao nào |
| Bỏ trường `replicas` | Dùng số bản sao mặc định hoặc hành vi của API |

Không có quy tắc chung áp dụng cho mọi YAML/JSON API. Cần đọc schema và hợp đồng cập nhật để biết trường bị bỏ qua có được default, giữ nguyên hay xem là không thuộc quyền quản lý. Khi dùng patch, `null` còn có thể mang ý nghĩa xóa trường tùy loại patch và API.

Đây là lý do không nên tự động chuyển mọi trường thiếu thành `0`, `false`, `null` hoặc collection rỗng. Việc chuẩn hóa dữ liệu phải giữ được ý nghĩa mà người khai báo muốn thể hiện.

## 12. Nhiều controller hoặc người dùng cùng quản lý một tài nguyên

Một tài nguyên có thể bị nhiều thành phần muốn thay đổi cùng lúc. Ví dụ, controller triển khai quản lý số bản sao và image, trong khi autoscaler điều chỉnh số bản sao theo tải. Nếu cả hai cùng ghi đè `replicas`, chúng có thể liên tục kéo trạng thái theo hai hướng.

Để tránh xung đột, hệ thống cần quy định quyền sở hữu trường hoặc phân chia trách nhiệm:

- Một nguồn quản lý số bản sao tĩnh; autoscaler không được ghi trường đó.
- Autoscaler sở hữu số bản sao trong phạm vi min/max, còn cấu hình ứng dụng chỉ khai báo giới hạn.
- Controller khác quản lý image hoặc policy riêng mà không sửa các trường của nhau.
- Khi có hai lần cập nhật đồng thời, API có thể dùng optimistic concurrency/version để phát hiện xung đột.

Một số nền tảng hỗ trợ field ownership hoặc server-side apply để theo dõi bên quản lý từng trường. Cơ chế cụ thể khác nhau, nhưng nguyên tắc chung là phải có một nguồn có thẩm quyền cho mỗi thuộc tính được điều khiển, hoặc một quy tắc phối hợp rõ ràng.

## 13. Lỗi một phần, retry và backoff

Reconciliation thường gồm nhiều thao tác bên ngoài, mỗi thao tác có thể thành công hoặc thất bại độc lập. Ví dụ, controller tạo được hai bản sao nhưng bản sao thứ ba thất bại vì hết tài nguyên.

Trong trường hợp đó, controller không nên đánh dấu toàn bộ dịch vụ là Ready. Nó cần ghi nhận trạng thái một phần, lý do thất bại và tiếp tục thử lại khi có điều kiện phù hợp.

Retry cần được thiết kế cẩn thận:

- Trước khi tạo lại tài nguyên, quan sát xem lần trước có thực sự thành công không.
- Dùng định danh ổn định để thao tác lặp không tạo bản sao trùng.
- Với lỗi tạm thời, có thể dùng exponential backoff và jitter để tránh nhiều controller retry cùng lúc.
- Với lỗi cấu hình vĩnh viễn, báo condition rõ ràng thay vì retry liên tục không có ích.
- Giới hạn số thao tác đồng thời và tốc độ thay đổi để tránh làm quá tải hệ thống.

Không nên xem mọi lỗi là tạm thời. Lỗi thiếu quyền, schema sai hoặc cấu hình bất khả thi cần được xử lý bằng cách sửa spec hoặc quyền, không phải chỉ chờ retry.

## 14. Thay đổi spec, rollout và rollback

Khi spec đổi từ phiên bản ứng dụng `v4` sang `v5`, controller cần đưa hệ thống từ trạng thái cũ sang trạng thái mới. Một chiến lược rolling update có thể thay từng bản sao, giữ số lượng tối thiểu sẵn sàng và chờ readiness trước khi tiếp tục.

Desired state thường thiên về **roll forward**: người vận hành khai báo phiên bản đích mới, controller hội tụ về phiên bản đó. Nếu cần rollback, cách phổ biến là khai báo lại một phiên bản trước đó đã biết là tốt, rồi để controller thực hiện quá trình chuyển trạng thái ngược.

Rollback không phải lúc nào cũng đơn giản. Database migration có thể không tương thích ngược; thay đổi schema hoặc dữ liệu có thể không thể đảo ngược an toàn. Trước khi cập nhật, cần xác định:

- Trường nào có thể thay đổi tại chỗ và trường nào cần tạo lại tài nguyên?
- Có yêu cầu giữ số bản sao khả dụng tối thiểu không?
- Phiên bản mới có tương thích với dữ liệu và API cũ không?
- Có thể quay lại phiên bản trước mà không mất dữ liệu không?
- Nếu rollout dừng giữa chừng, controller sẽ tiếp tục, tạm dừng hay tự động rollback?

Các quy tắc này thuộc chính sách triển khai và vòng đời tài nguyên, không thể suy ra chỉ từ việc một trường image thay đổi.

## 15. Xóa tài nguyên cũng là một phần của desired state

Nếu một tài nguyên không còn xuất hiện trong spec, hành vi của controller phụ thuộc hợp đồng quản lý. Nó có thể xóa tài nguyên do mình sở hữu, giữ lại tài nguyên vì được đánh dấu retain, hoặc yêu cầu một bước dọn dẹp trước khi xóa.

Một số tài nguyên cần cleanup: tháo lưu lượng, sao lưu dữ liệu, thu hồi địa chỉ, xóa bản ghi DNS hoặc giải phóng khóa. Hệ thống có thể dùng finalizer hoặc deletion hook để trì hoãn xóa cho đến khi các bước dọn dẹp hoàn tất.

Phải phân biệt:

- **Tài nguyên do controller quản lý:** có thể được xóa khi không còn thuộc trạng thái đích, theo chính sách vòng đời.
- **Tài nguyên bên ngoài hoặc dùng chung:** không nên xóa chỉ vì nó không xuất hiện trong một spec cục bộ.
- **Tài nguyên có dữ liệu cần giữ:** cần chính sách retention hoặc backup rõ ràng.

Một cấu hình desired state thiếu trường hoặc thiếu đối tượng có thể dẫn đến xóa nếu API dùng semantics replace. Vì vậy, cần hiểu rõ thao tác apply/update/replace và phạm vi sở hữu trước khi gửi thay đổi.

## 16. So sánh desired state với các cách lập trình khai báo khác

Desired state chia sẻ tư tưởng khai báo với SQL, Java Stream, logic và constraint, nhưng có vòng đời khác nhau:

| Hình thức | Điều được mô tả | Cách engine xử lý |
|---|---|---|
| SQL | Các dòng cần truy vấn và điều kiện kết quả | Query planner chọn kế hoạch, database thực thi và trả kết quả |
| Java Stream | Pipeline lọc và biến đổi phần tử | Runtime xử lý pipeline khi có terminal operation |
| Logic rules | Quan hệ và điều kiện để suy ra kết quả | Engine hợp nhất, suy luận và tìm phép gán |
| Constraint solving | Miền biến và các ràng buộc/mục tiêu | Solver lan truyền, phân nhánh và tìm nghiệm |
| Desired state | Trạng thái đích cần duy trì | Controller liên tục quan sát, đối soát và điều chỉnh |

SQL thường trả lời một truy vấn tại một thời điểm. Java Stream xử lý một nguồn dữ liệu trong một pipeline. Logic và constraint tìm nghiệm theo mô hình. Desired state thường quản lý một hệ thống đang sống: sau khi đạt trạng thái đích, controller vẫn tiếp tục quan sát để phát hiện drift và xử lý thay đổi.

## 17. Kiểm thử controller theo trạng thái và vòng lặp

Kiểm thử một controller không chỉ xác nhận một lệnh đã được gọi. Cần kiểm tra trạng thái cuối và hành vi qua nhiều lần reconcile.

| Loại kiểm thử | Nội dung cần xác nhận |
|---|---|
| Validation | Spec sai kiểu, thiếu trường bắt buộc hoặc vi phạm giới hạn bị từ chối |
| Reconcile cơ bản | Actual state thiếu tài nguyên thì controller tạo phần còn thiếu |
| Idempotence | Reconcile lặp khi đã hội tụ không tạo thay đổi ngoài ý muốn |
| Drift correction | Thay đổi ngoài luồng được phát hiện và xử lý theo chính sách |
| Partial failure | Một số thao tác thất bại không làm status báo Ready sai |
| Retry | Lỗi tạm thời được thử lại có kiểm soát, không tạo tài nguyên trùng |
| Dependency | Tác vụ chỉ chạy khi điều kiện phụ thuộc đã đạt |
| Concurrent update | Spec đổi trong lúc reconcile không khiến controller áp dụng nhầm phiên bản cũ như mới nhất |
| Deletion | Cleanup, retention và xóa tài nguyên tuân theo chính sách |
| Convergence | Khi môi trường đáp ứng yêu cầu, nhiều vòng reconcile đưa hệ thống đến trạng thái đích |

Một bài kiểm thử quan trọng là chạy reconcile nhiều lần với cùng desired state và cùng actual state đã hội tụ. Lần sau không nên tiếp tục tạo thay đổi. Một bài khác mô phỏng actual state bị thay đổi thủ công rồi xác nhận controller phản ứng đúng chính sách drift.

## 18. Quan sát và vận hành hệ thống desired state

Người vận hành cần nhìn thấy không chỉ spec mà cả tiến trình hội tụ. Một giao diện hoặc API hữu ích nên cho biết:

- Spec generation hiện tại và generation controller đã quan sát.
- Trạng thái tổng quát như Reconciling, Ready, Degraded hoặc Failed.
- Condition cụ thể, reason và thông điệp dễ hiểu.
- Số tài nguyên mong muốn, hiện có, khỏe mạnh và sẵn sàng.
- Lần reconcile gần nhất, lỗi gần nhất và thời điểm thử lại.
- Tài nguyên nào đang được controller sở hữu hoặc bị xung đột quyền ghi.

Metrics và event giúp phát hiện controller bị kẹt, retry quá nhiều hoặc liên tục tạo/xóa tài nguyên. Log cần có định danh đối tượng và phiên bản spec để liên kết các vòng reconcile.

## 19. Những nguyên tắc khi thiết kế desired state

- Mô tả trạng thái đích bằng các trường có ý nghĩa nghiệp vụ; tránh bắt người dùng liệt kê mọi lệnh nội bộ.
- Tách `spec` do người dùng quản lý khỏi `status` do controller báo cáo.
- Xây dựng reconcile dựa trên trạng thái quan sát được, không dựa vào giả định lần chạy trước đã hoàn tất.
- Thiết kế thao tác lặp an toàn và có định danh ổn định.
- Xác định điều kiện Ready và dependency thực sự, không suy ra readiness chỉ từ việc tài nguyên đã được tạo.
- Quy định rõ drift nào được tự sửa, drift nào cần cảnh báo và trường nào không thuộc quyền quản lý.
- Phân chia quyền sở hữu khi nhiều controller cùng tác động lên một tài nguyên.
- Phân biệt trường bị bỏ qua, null, giá trị mặc định và collection rỗng.
- Xử lý lỗi một phần, retry, backoff và status minh bạch.
- Đặt chính sách rõ cho rollout, rollback, retention và deletion.
- Kiểm thử hội tụ qua nhiều vòng lặp, bao gồm sự cố và thay đổi ngoài luồng.

## 20. Câu hỏi để đọc một cấu hình desired state

Khi nhận một tài liệu khai báo trạng thái, hãy hỏi:

1. Trạng thái đích chính xác là gì và những trường nào được quản lý?
2. Thành phần nào là controller có trách nhiệm đối soát?
3. Actual state được quan sát từ đâu và có thể bị trễ bao lâu?
4. Điều kiện nào được coi là Ready hoặc Available?
5. Khi actual state lệch spec, controller tự sửa, cảnh báo hay từ chối?
6. Các dependency và điều kiện trước-sau được khai báo ở đâu?
7. Thao tác có an toàn khi retry sau timeout hoặc lỗi một phần không?
8. Nếu nhiều controller cùng quản lý một trường, ai có quyền quyết định?
9. Khi trường bị bỏ qua hoặc tài nguyên bị xóa khỏi spec, API hiểu thế nào?
10. Có thể rollback về trạng thái trước mà không làm mất dữ liệu không?

Khai báo trạng thái mong muốn giúp chuyển trọng tâm từ việc chỉ đạo từng thao tác sang việc xác định kết quả cần duy trì. Controller đảm nhận vòng lặp quan sát, so sánh, hành động và xác minh để hệ thống tiến về trạng thái đích, kể cả sau lỗi hoặc drift. Muốn mô hình này đáng tin cậy, spec phải rõ ràng, quyền sở hữu phải nhất quán, thao tác phải an toàn khi lặp và status phải phản ánh trung thực tiến trình hội tụ.
