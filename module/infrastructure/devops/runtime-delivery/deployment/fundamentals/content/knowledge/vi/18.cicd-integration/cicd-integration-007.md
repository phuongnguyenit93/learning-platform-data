# Xử lý nhiều thay đổi đến liên tiếp và bản triển khai đã lỗi thời

Trong một nhóm phát triển liên tục, nhiều commit có thể được đẩy lên trong vài phút. Pipeline của commit trước có thể mất nhiều thời gian build hoặc kiểm thử, trong khi pipeline của commit sau hoàn tất nhanh hơn. Nếu cả hai đều được phép triển khai theo thứ tự hoàn thành, một phiên bản cũ có thể được đưa lên môi trường sau phiên bản mới và ghi đè kết quả vừa phát hành.

Đây là vấn đề điều phối đồng thời trong CI/CD. Pipeline cần biết thay đổi nào còn được phép triển khai, thay đổi nào đã bị thay thế, và nhiều job cùng nhắm đến một môi trường phải được tuần tự hóa ra sao. Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, kiểm soát thứ tự và tính mới của release giúp bảo đảm production hội tụ về đúng phiên bản được chọn, thay vì phiên bản tình cờ hoàn tất pipeline cuối cùng.

## 1. Vì sao nhiều pipeline có thể tạo ra bản triển khai lỗi thời?

Giả sử nhánh main nhận hai commit liên tiếp:

- Commit A chứa phiên bản 2.8.0 và bắt đầu pipeline lúc 10:00.
- Commit B được tạo sau A, chứa phiên bản 2.8.1 và bắt đầu pipeline lúc 10:03.
- Pipeline B hoàn tất build và test lúc 10:08 rồi triển khai 2.8.1.
- Pipeline A bị chậm do test hoặc tải artifact, hoàn tất lúc 10:12 rồi triển khai 2.8.0.

Production lúc 10:12 quay lại chạy phiên bản cũ dù pipeline A báo thành công. Đây là một **stale deployment**: bản triển khai không còn đại diện cho trạng thái mới nhất được phép phát hành tại thời điểm nó thực thi.

Tình huống có thể xuất hiện khi:

- Các pipeline chạy song song và hoàn tất không theo thứ tự commit.
- Build job có thời gian chạy khác nhau do cache, runner hoặc dependency.
- Một job được retry sau khi commit mới hơn đã triển khai.
- Một người vận hành chạy lại workflow cũ từ giao diện CI.
- Nhiều nhánh hoặc nhiều workflow cùng triển khai một môi trường.
- Pipeline triển khai artifact theo tag có thể bị ghi đè thay vì digest bất biến.
- Job deploy cũ tiếp tục chạy ở hệ thống đích dù runner đã bị hủy.

Vì vậy, thứ tự bắt đầu pipeline không bảo đảm thứ tự triển khai; thứ tự hoàn tất pipeline cũng không phải thứ tự phát hành mong muốn.

## 2. Phân biệt commit mới nhất, artifact mới nhất và release được phê duyệt

Không phải lúc nào commit có timestamp mới nhất cũng là bản cần triển khai. Một nhánh có thể nhận commit thử nghiệm, một release có thể được chọn từ tag đã ký, hoặc một bản rollback có chủ ý phải đưa artifact cũ trở lại production.

Cần phân biệt ba khái niệm:

- **Source revision:** commit hoặc phiên bản mã nguồn dùng để tạo artifact.
- **Artifact identity:** digest bất biến của image, package hoặc bundle đã build.
- **Release intent:** quyết định có chủ đích đưa artifact cụ thể đến môi trường cụ thể.

CI có thể build nhiều revision song song. CD phải triển khai theo release intent hợp lệ. Với môi trường tự động theo nhánh main, release intent thường gắn với revision mới nhất còn hợp lệ của nhánh. Với production có phê duyệt, release intent có thể là một tag hoặc artifact được chọn rõ ràng, không nhất thiết là HEAD mới nhất.

Không nên chỉ so sánh tên tag như latest hoặc stable nếu tag có thể bị di chuyển. Dùng commit SHA và artifact digest giúp pipeline xác định chính xác nội dung đã được build và phê duyệt.

## 3. Race condition giữa các lần triển khai

Race condition xảy ra khi kết quả cuối phụ thuộc vào thứ tự xen kẽ của các thao tác đồng thời. Trong CD, hai job có thể cùng đọc trạng thái môi trường, rồi cập nhật nó theo các giả định đã cũ.

Ví dụ:

1. Job A đọc production đang chạy version 2.7.0.
2. Job B cũng đọc production đang chạy version 2.7.0.
3. Job B triển khai 2.8.1 và xác minh thành công.
4. Job A tiếp tục triển khai 2.8.0 vì nó không kiểm tra lại trạng thái.
5. Production kết thúc ở 2.8.0.

Ngay cả khi cả hai thao tác đều riêng lẻ hợp lệ, kết quả tổng thể vẫn sai với ý định phát hành. Đây không phải lỗi build hay lỗi ứng dụng; đó là lỗi điều phối giữa các writer cùng sửa một môi trường.

Một môi trường production nên có một luồng thay đổi được kiểm soát. Các thao tác deploy cần được serialize hoặc dùng cơ chế optimistic concurrency để từ chối cập nhật dựa trên trạng thái đã lỗi thời.

## 4. Tuần tự hóa triển khai theo môi trường

Tuần tự hóa (serialization) bảo đảm chỉ một thay đổi triển khai được thực thi tại một thời điểm trên cùng phạm vi tài nguyên. Pipeline có thể vẫn build và test song song; chỉ phần ghi vào môi trường cần được xếp hàng hoặc khóa.

Ví dụ, có thể dùng concurrency group riêng:

~~~yaml
concurrency:
  group: deploy-production-order-api
  cancel-in-progress: false
~~~

Đây là cấu hình minh họa theo cú pháp của một số hệ thống CI. Tên nhóm cần đại diện cho phạm vi tài nguyên thực sự bị sửa. Nếu hai service độc lập dùng database hoặc gateway chung, chỉ khóa theo service có thể chưa đủ; nếu hai môi trường hoàn toàn tách biệt, khóa toàn bộ pipeline có thể làm giảm throughput không cần thiết.

Khi thiết kế concurrency group, xác định:

- Môi trường: development, staging, production hoặc một tenant cụ thể.
- Phạm vi tài nguyên: service, cluster, namespace, database hay nhóm hạ tầng.
- Loại thao tác: deploy, migration, traffic shift hoặc apply IaC.
- Chính sách xếp hàng: chạy lần lượt, chỉ giữ lần mới nhất, hay từ chối job mới.
- Hành vi khi job đang chạy bị hủy hoặc mất lease.

Concurrency group chỉ điều phối các job biết dùng cùng nhóm. Nó không tự ngăn thao tác thủ công hoặc workflow khác không tuân theo quy ước. Các hệ thống đích quan trọng vẫn cần kiểm tra version, lock hoặc quyền ghi.

## 5. Chọn chính sách xếp hàng: FIFO, latest-wins hay từ chối

Không có một chính sách hàng đợi phù hợp cho mọi môi trường. Lựa chọn phụ thuộc vào việc mỗi thay đổi có giá trị độc lập hay chỉ trạng thái cuối mới quan trọng.

| Chính sách | Cách hoạt động | Phù hợp khi |
|---|---|---|
| FIFO | Thực hiện mọi release theo thứ tự xếp hàng | Mỗi thay đổi cần được phát hành hoặc có migration/tác động riêng |
| Latest-wins | Giữ hoặc ưu tiên thay đổi mới nhất; các thay đổi cũ chưa chạy có thể bị bỏ | Môi trường preview hoặc deploy nhánh phát triển, nơi trạng thái mới thay thế trạng thái cũ |
| Serialize, không hủy | Chờ job hiện tại kết thúc rồi chạy job tiếp theo | Production cần hoàn tất từng release đã được phê duyệt |
| Reject concurrent | Từ chối lần chạy mới khi môi trường đang bận | Thao tác cần người vận hành xử lý xung đột hoặc phê duyệt lại |
| Coalesce | Gộp nhiều thay đổi thành một trạng thái mong muốn mới | IaC hoặc cấu hình khai báo có thể hội tụ về snapshot cuối |

Latest-wins không có nghĩa luôn được bỏ qua commit trung gian. Một commit có thể chứa migration, cập nhật dữ liệu hoặc thay đổi bắt buộc phải thực hiện. Trước khi hủy hoặc gộp pipeline, cần biết những bước nào chỉ kiểm tra trạng thái và những bước nào tạo tác động không thể bỏ qua.

Với production, FIFO hoặc serialize không hủy thường dễ kiểm soát hơn nếu release đã được phê duyệt và có ý nghĩa độc lập. Với preview environment theo pull request, latest-wins thường phù hợp vì mỗi commit mới thay thế trạng thái preview trước đó.

## 6. Hủy pipeline cũ có thể giảm lãng phí nhưng không đủ bảo vệ môi trường

Hủy pipeline cũ (cancel-in-progress) giúp tiết kiệm runner và tránh một job rõ ràng đã lỗi thời tiếp tục đến bước deploy. Tuy nhiên, hủy workflow không bảo đảm thao tác từ xa cũng dừng.

Ví dụ, runner đã gửi lệnh cập nhật Kubernetes Deployment rồi bị hủy. API server có thể đã chấp nhận manifest và controller vẫn tiếp tục tạo Pod. Tương tự, một lệnh cloud API hoặc migration đã gửi có thể tiếp tục chạy sau khi CI runner dừng.

Do đó:

- Hủy job trước bước có side effect thường ít rủi ro hơn.
- Nếu hủy trong lúc deploy, cần đọc lại trạng thái môi trường trước khi chạy job khác.
- Các thao tác từ xa nên có operation ID, timeout và cơ chế theo dõi.
- Job cleanup cần idempotent và không xóa tài nguyên thuộc release mới.
- Không giả định process bị hủy đồng nghĩa trạng thái đích đã được hoàn tác.

Một chính sách tốt thường cho phép hủy build/test cũ nhưng kiểm soát riêng giai đoạn deployment. Có thể dùng một concurrency group khác cho deploy và chỉ cho phép release intent hợp lệ đi vào khu vực này.

## 7. Kiểm tra độ mới ngay trước khi triển khai

Một pipeline có thể hợp lệ khi bắt đầu nhưng trở nên lỗi thời trong lúc build hoặc test. Vì vậy, cần kiểm tra độ mới gần thời điểm thực hiện thay đổi, không chỉ ở đầu workflow.

Với deploy tự động từ main, pre-deploy gate có thể:

1. Đọc revision hiện tại của nhánh được triển khai.
2. So sánh với source revision gắn với artifact.
3. Xác minh artifact digest đúng với revision đã build.
4. Kiểm tra release intent chưa bị thay thế hoặc thu hồi.
5. Đọc trạng thái môi trường hiện tại và revision đang phục vụ.
6. Chỉ tiếp tục nếu policy cho phép revision đó được phát hành.

Nếu có commit mới hơn, pipeline cũ có thể được đánh dấu superseded và dừng trước khi ghi vào môi trường. Job mới sẽ chịu trách nhiệm đưa trạng thái mới nhất vào môi trường.

Tuy nhiên, so sánh HEAD không phải lúc nào cũng đúng cho production. Một release đã được phê duyệt từ tag có thể vẫn hợp lệ dù nhánh main đã tiến thêm commit. Gate phải kiểm tra release intent và policy của môi trường, không áp dụng máy móc quy tắc “chỉ HEAD mới nhất được deploy”.

## 8. Dùng generation hoặc sequence để chặn bản cập nhật cũ

Một cách mạnh hơn là gắn số thứ tự đơn điệu (monotonic sequence) hoặc generation với mỗi release intent. Hệ thống đích lưu generation hiện tại và chỉ chấp nhận cập nhật có generation mới hơn, hoặc đúng generation được phê duyệt.

Ví dụ:

| Release | Generation | Trạng thái |
|---|---:|---|
| Build A | 104 | Superseded |
| Build B | 105 | Được phép triển khai |
| Build C | 106 | Mới hơn, đang chờ policy/approval |

Nếu job A đến muộn với generation 104 trong khi môi trường đã chấp nhận 105, hệ thống từ chối cập nhật cũ. Có thể triển khai cơ chế này bằng compare-and-swap, ETag/version check, lock có fencing token hoặc một release controller quản lý desired state.

Không nên dùng timestamp đơn lẻ làm thứ tự tuyệt đối nếu đồng hồ giữa runner hoặc hệ thống không đồng bộ. Sequence cần được cấp từ nguồn tin cậy và duy nhất trong phạm vi môi trường hoặc luồng phát hành.

Rollback có chủ ý là ngoại lệ cần được biểu diễn rõ. Ví dụ, rollback về artifact cũ có thể dùng một release intent mới với generation mới hơn, dù artifact digest cũ hơn. Nhờ vậy, hệ thống phân biệt được “job cũ đến muộn” với “quyết định rollback mới được phê duyệt”.

## 9. Artifact bất biến giúp ngăn deploy nhầm nội dung

Nếu pipeline build nhiều lần và ghi đè cùng một tag, hai job có thể tham chiếu cùng tên nhưng nội dung khác nhau. Một job cũ có thể vô tình kéo image đã bị ghi đè bởi build mới, khiến kết quả khó truy vết.

Nên:

- Tạo artifact từ một source revision xác định.
- Gắn commit SHA, build ID và provenance phù hợp.
- Dùng digest bất biến khi tham chiếu container image.
- Không tái sử dụng tag mutable như latest làm định danh duy nhất cho production.
- Lưu release manifest ánh xạ source revision, artifact digest, cấu hình và môi trường.
- Promote cùng một artifact đã xác minh giữa staging và production thay vì build lại khác nội dung.

Artifact bất biến không tự ngăn stale deployment, nhưng giúp pipeline xác định chính xác nội dung mà nó định triển khai và kiểm tra xem nội dung đó còn được phép phát hành hay không.

## 10. Phân biệt pipeline CI và pipeline CD

CI có thể chạy cho mọi commit và thường có lợi khi chạy song song: lint, unit test, build, scan và contract test. Những bước này chủ yếu tạo bằng chứng cho một revision.

CD thay đổi trạng thái môi trường. Nó cần điều phối chặt hơn:

- Xác định release intent.
- Chọn artifact digest đã được xác minh.
- Chờ concurrency gate hoặc lock.
- Kiểm tra target và độ mới.
- Chạy migration hoặc pre-deploy action theo thứ tự.
- Cập nhật workload và chờ rollout.
- Chuyển traffic hoặc bật feature theo policy.
- Xác minh và ghi nhận kết quả.

Không nhất thiết phải tuần tự hóa toàn bộ CI chỉ vì CD cần tuần tự hóa. Tách build/test khỏi deploy giúp tận dụng runner mà vẫn bảo vệ môi trường dùng chung.

## 11. Nhiều nhánh và nhiều pull request cùng triển khai

Preview environment thường được tạo cho từng pull request. Mỗi môi trường có phạm vi riêng nên có thể triển khai song song nếu tài nguyên và quota cho phép. Tuy nhiên, khi pull request được merge hoặc đóng, pipeline cần xử lý preview tương ứng.

Các quy tắc thường hữu ích:

- Dùng định danh môi trường theo pull request hoặc branch, tránh mọi nhánh cùng ghi một preview.
- Mỗi preview chỉ nhận artifact từ revision hiện tại của pull request.
- Commit mới trên cùng pull request có thể thay thế preview trước đó theo latest-wins.
- Khi pull request đóng, cleanup chỉ xóa tài nguyên thuộc preview đó.
- Khi merge vào main, release production phải dùng artifact được build và xác minh theo chính sách main.
- Không để job preview cũ ghi vào môi trường staging hoặc production dùng chung.

Nếu nhiều pull request cùng cập nhật một staging chung, cần một hàng đợi hoặc quy tắc ownership rõ ràng. Một pipeline có thể thành công trên staging nhưng bị pipeline khác ghi đè ngay sau đó; release manifest và trạng thái môi trường cần cho biết revision nào đang thực sự được triển khai.

## 12. Kiểm soát concurrency cho database migration

Migration thường không thể được xử lý giống build/test. Hai pipeline cùng chạy migration có thể tranh lock, áp dụng thứ tự sai hoặc thay đổi schema trong lúc một deployment đang giả định schema khác.

Các biện pháp:

- Dùng một migration runner hoặc workflow chuyên biệt cho mỗi database/schema.
- Serialize migration bằng lock hoặc cơ chế version table.
- Kiểm tra migration history và schema thực tế trước khi chạy.
- Dùng migration version và checksum ổn định.
- Thiết kế expand–migrate–contract để mã cũ và mới cùng hoạt động trong cửa sổ chuyển tiếp.
- Không để một pipeline cũ chạy contract migration sau khi release mới đã tiến xa hơn.
- Nếu migration đã bắt đầu, reconcile trạng thái trước khi hủy hoặc chạy lại.

Một lock trong CI chỉ ngăn các job cùng tuân thủ lock đó. Database vẫn cần cơ chế bảo vệ ở phía server hoặc migration tool để ngăn thao tác thủ công hay runner khác không cùng nhóm concurrency.

## 13. GitOps và nhiều controller cùng quản lý desired state

Trong mô hình GitOps, repository chứa trạng thái mong muốn và controller liên tục reconcile cluster về trạng thái đó. Nếu nhiều pipeline cập nhật cùng manifest hoặc cùng branch, controller có thể liên tục áp dụng commit khác nhau.

Để tránh xung đột:

- Xác định một nguồn chuẩn cho mỗi môi trường.
- Dùng pull request hoặc commit riêng để thay đổi desired state.
- Tránh nhiều bot ghi đè cùng file cấu hình mà không có kiểm soát.
- Gắn commit SHA hoặc release ID vào trạng thái triển khai.
- Kiểm tra controller đang reconcile revision nào.
- Không để pipeline trực tiếp sửa cluster trái với nguồn GitOps nếu cluster được quản lý theo GitOps.

Nếu commit cũ được merge hoặc revert sau commit mới, controller có thể đưa cluster về trạng thái cũ theo đúng nội dung Git. Vì vậy, cần bảo vệ thứ tự cập nhật repository và policy review giống như bảo vệ thứ tự deploy trực tiếp.

## 14. Tránh pipeline cũ thực hiện cleanup lên release mới

Một race condition tinh vi xảy ra ở bước cleanup. Job A triển khai preview hoặc release tạm thời, job B thay thế bằng phiên bản mới, rồi job A chạy cleanup muộn và xóa tài nguyên mà B đang sử dụng.

Cleanup phải xác định ownership và generation:

- Gắn release ID hoặc run ID vào tài nguyên được tạo.
- Chỉ xóa tài nguyên thuộc đúng run hoặc preview đã kết thúc.
- Trước khi xóa, kiểm tra tài nguyên không còn được release hiện tại tham chiếu.
- Dùng điều kiện version hoặc ownership token để tránh xóa tài nguyên đã được nhận nuôi bởi run mới.
- Thiết kế cleanup có thể chạy lại an toàn.

Không nên cleanup theo tên chung như order-api-temp nếu nhiều job có thể dùng cùng tên. Tên tài nguyên tạm nên chứa định danh ổn định của preview hoặc release, và quy trình cleanup phải kiểm tra trạng thái hiện tại.

## 15. Chính sách cho job thủ công và retry

Một người vận hành có thể chạy lại workflow từ một commit cũ để điều tra hoặc phục hồi. Hệ thống cần phân biệt:

- Retry cùng release intent vì lần chạy trước gặp lỗi tạm thời.
- Chạy lại một commit cũ chỉ để kiểm thử, không được phép deploy production.
- Phát hành một tag cũ đã được phê duyệt.
- Rollback có chủ ý về artifact cũ.
- Chạy lại pipeline sau khi cấu hình hoặc môi trường đã thay đổi.

Job thủ công cần yêu cầu chọn target, release ID và lý do nếu nó vượt qua quy tắc latest-wins. Production deployment nên kiểm tra approval, artifact digest và quyền người gọi. Không nên cho phép một lần rerun cũ tự động ghi đè release mới chỉ vì người dùng nhấn nút rerun.

Retry một release intent đã được chấp thuận có thể tiếp tục nếu artifact và target vẫn đúng. Nếu release intent đã bị supersede, cần tạo hoặc chọn release intent hợp lệ mới thay vì chỉ bỏ qua freshness check.

## 16. Ví dụ pipeline với kiểm tra freshness trước deploy

Đoạn mã giả sau mô tả một pipeline triển khai tự động từ nhánh main:

~~~text
on commit to main:
    source_revision = event.commit_sha
    artifact = build_and_test(source_revision)
    publish_immutable_artifact(artifact.digest)

    acquire_environment_lock("production/order-api")
    try:
        current_revision = read_branch_head("main")
        current_release = read_release_intent("production/order-api")

        if source_revision != current_revision:
            mark_run("superseded")
            stop_before_deploy()

        if not release_policy_allows(source_revision, artifact.digest):
            mark_run("not-authorized")
            stop_before_deploy()

        reconcile_environment(artifact.digest)
        verify_rollout()
    finally:
        release_environment_lock()
~~~

Đây là mã giả, không phải cú pháp của một CI provider cụ thể. Trong hệ thống thực tế, cần bảo đảm lock được giải phóng khi runner mất kết nối, kiểm tra freshness diễn ra sát bước ghi và thao tác cập nhật có optimistic concurrency hoặc generation guard ở hệ thống đích nếu có thể.

Nếu có commit mới đến sau bước kiểm tra nhưng trước khi deploy hoàn tất, lock và guard ở hệ thống đích giúp ngăn một job khác ghi xen kẽ. Sau khi release kết thúc, pipeline tiếp theo có thể triển khai revision mới hơn theo policy.

## 17. Quan sát trạng thái pipeline và release đang thực sự chạy

Để phát hiện stale deployment, cần gắn thông tin nguồn vào cả pipeline lẫn môi trường:

- Source commit SHA.
- Artifact digest và build ID.
- Release intent ID hoặc generation.
- Target environment, cluster, namespace và service.
- Workflow run ID, attempt number và actor.
- Thời điểm bắt đầu, được phê duyệt, deploy và hoàn tất.
- Trạng thái superseded, queued, deploying, completed hoặc rolled back.

Dashboard nên cho biết revision mong muốn và revision đang phục vụ. Nếu chúng khác nhau, cần thể hiện rõ có release đang chờ, job cũ bị chặn hay môi trường đang lệch trạng thái.

Metrics có thể theo dõi số job bị supersede, thời gian chờ lock, số lần concurrency conflict, số lần deploy bị từ chối vì stale revision và thời gian từ merge đến release. Các chỉ số này giúp điều chỉnh queue policy mà không làm giảm an toàn.

## 18. Checklist xử lý nhiều thay đổi đến liên tiếp

Trước khi tự động triển khai nhiều commit vào cùng môi trường, nhóm có thể rà soát:

- [ ] CI build và test có thể chạy song song; chỉ các thao tác ghi vào môi trường dùng chung được điều phối.
- [ ] Chính sách FIFO, latest-wins, serialize hoặc reject đã được chọn theo mục đích môi trường.
- [ ] Concurrency key bao phủ đúng cluster, namespace, service, database hoặc tài nguyên dùng chung.
- [ ] Pipeline kiểm tra release intent và freshness ngay trước bước deploy.
- [ ] Artifact có source revision và digest bất biến.
- [ ] Job cũ bị supersede dừng trước side effect hoặc reconcile trạng thái nếu đã bắt đầu.
- [ ] Hủy workflow không bị xem là bằng chứng thao tác từ xa đã dừng.
- [ ] Migration và IaC apply có serialization riêng khi cần.
- [ ] Cleanup chỉ tác động đến tài nguyên thuộc đúng run hoặc generation.
- [ ] Retry và job thủ công không thể vô tình ghi đè release mới.
- [ ] Rollback được biểu diễn thành release intent mới có phê duyệt, không bị nhầm với job cũ.
- [ ] Dashboard hiển thị revision mong muốn, revision đang chạy và trạng thái queue.
- [ ] Đã thử nghiệm tình huống job cũ hoàn tất sau job mới và tình huống runner bị hủy giữa deploy.

Nhiều thay đổi đến liên tiếp là trạng thái bình thường của CI/CD. Rủi ro xuất hiện khi pipeline cũ vẫn có quyền ghi vào môi trường sau khi đã bị thay thế. Tách CI khỏi CD, chọn queue policy phù hợp, serialize các thao tác ghi, kiểm tra freshness sát thời điểm deploy và dùng generation hoặc compare-and-swap giúp ngăn bản cũ đến muộn ghi đè bản mới. Khi trạng thái môi trường luôn được đối chiếu với release intent và artifact digest, nhóm có thể triển khai nhanh mà vẫn giữ đúng thứ tự phát hành.
