# Sử dụng blame để truy vết thay đổi theo dòng

## 1. Mục tiêu bài học

Trong Bitbucket Cloud, nhóm phát triển cộng tác qua repository Git, branch, pull request (PR), code review và Bitbucket Pipelines. Khi một dòng mã gây lỗi, thay đổi hành vi bất ngờ hoặc cần được giải thích, chỉ nhìn phiên bản hiện tại thường chưa đủ. **Blame** giúp xác định commit gần nhất đã đưa từng dòng vào trạng thái đang xem, từ đó tìm bối cảnh thay đổi và trao đổi với nhóm.

Sau bài học thuộc chương **Duyệt và sửa mã**, bạn có thể:

- Giải thích cách **Git blame** gán commit, tác giả và thời điểm cho từng dòng trong một phiên bản tệp.
- Mở **Annotate/Blame** ngay trên giao diện Bitbucket Cloud để tìm commit liên quan.
- Dùng các lệnh `git blame`, `git show`, `git log` và tùy chọn phù hợp để điều tra theo dòng.
- Phân biệt blame với **History**, **Diff**, tìm kiếm lịch sử và code review.
- Nhận biết trường hợp blame dễ gây hiểu lầm: định dạng lại, đổi tên, chuyển mã giữa các tệp, squash/merge, dòng bị xóa và lịch sử Git chưa đầy đủ.
- Ghi lại bằng chứng và đặt câu hỏi kỹ thuật với người phụ trách một cách tôn trọng, thay vì quy lỗi cá nhân.

> **Phạm vi:** Ví dụ dùng **Bitbucket Cloud** tại https://bitbucket.org và Git CLI. Tên nút giao diện có thể thay đổi. Bitbucket Data Center có cách bố trí khác. Các tên người, commit và repository trong bài chỉ là minh họa.

## 2. Blame là gì? Trả lời được và không trả lời được điều gì?

`git blame` (còn gọi là **Annotate** trong một số giao diện) hiển thị **commit cuối cùng sửa đổi từng dòng** của tệp ở một phiên bản nhất định. Kết quả thường gồm mã commit, tên tác giả, thời gian, số dòng và nội dung dòng đó.

Ví dụ minh họa, khi điều tra hàm kiểm tra quyền truy cập:

```text
9a31ef0 (An    2026-09-12 10:25:00 +0700 28) if (!user.active) {
9a31ef0 (An    2026-09-12 10:25:00 +0700 29)   return false;
71b2c43 (Binh  2026-11-03 14:10:00 +0700 30) }
4d5e6f7 (Chi   2026-12-01 09:15:00 +0700 31) return user.role === 'admin';
```

Mỗi dòng chỉ đến **một commit được Git quy thuộc tại thời điểm truy vết**, không phải danh sách đầy đủ tất cả lần chỉnh sửa dòng đó. Dòng 31 được quy cho commit `4d5e6f7`; điều này không khẳng định Chi là người thiết kế toàn bộ hàm, là người đã gây lỗi, hay là người cuối cùng review/merge commit.

| Công cụ | Câu hỏi chính | Giới hạn |
| --- | --- | --- |
| **Blame / Annotate** | Dòng này xuất hiện trong phiên bản đang xem từ commit nào? | Chỉ thể hiện lần sửa được quy thuộc cho dòng hiện có; không hiện lịch sử dòng đã xóa. |
| **File History** | Những commit nào ảnh hưởng đến lịch sử của tệp? | Muốn thấy thay đổi cụ thể vẫn phải mở diff; lịch sử rút gọn có thể bỏ qua một số commit khi merge. |
| **Commit diff / Show** | Commit đó đã thêm, sửa, xóa những gì? | Chỉ mô tả thay đổi của commit được chọn. |
| **PR / Code review** | Vì sao thay đổi được đề xuất, thảo luận và chấp nhận? | Không phải mọi commit đều có PR hoặc bình luận đầy đủ. |
| **`git log -S` / `git log -G`** | Chuỗi mã hoặc mẫu nội dung được thêm/xóa qua những commit nào? | Kết quả là lịch sử thay đổi thỏa điều kiện tìm kiếm, không phải annotation từng dòng hiện tại. |

**Nguyên tắc thực hành:** Blame là **điểm bắt đầu điều tra**. Luôn mở commit diff, mô tả commit, PR hoặc ticket liên quan để hiểu **lý do** thay đổi.

## 3. Chuẩn bị trước khi truy vết

Để phân tích chính xác, xác định đầy đủ bốn thông tin:

1. **Repository:** ví dụ repository private `nhom-san-pham/api-service` mà bạn có quyền **Read**.
2. **Nhánh hoặc commit:** ví dụ `main`, `release/2.0` hoặc mã commit của bản phát hành đang gặp lỗi.
3. **Đường dẫn tệp:** ví dụ `src/services/access-control.ts`; Git phân biệt chữ hoa/thường trong tên tệp.
4. **Dòng hoặc đoạn mã:** ví dụ dòng 28–35, tên hàm `canAccess` hoặc biểu thức gây nghi vấn.

Nếu người dùng báo lỗi trên bản phát hành cũ, **không mặc định xem nhánh main mới nhất**. Hãy dùng commit hoặc tag tương ứng với bản đang chạy. Nhìn blame của hai phiên bản khác nhau có thể quy dòng cho hai commit khác nhau.

**Quyền cần thiết:** Quyền **Read** với repository private thường đủ để xem Source, commit và blame trên giao diện hoặc đọc lịch sử Git sau khi clone. Không cần quyền Write/Admin, không cần push thử, tạo PR hoặc chỉnh pipeline để sử dụng blame.

## 4. Sử dụng Annotate/Blame trên Bitbucket Cloud

### Bước 1 — Chọn đúng phiên bản tệp

1. Đăng nhập Bitbucket Cloud bằng Atlassian account có quyền vào repository.
2. Mở đúng **workspace → repository**.
3. Trong menu repository, chọn **Source**.
4. Chọn nhánh, tag hoặc commit cần điều tra ở bộ chọn phiên bản (ví dụ `main` hoặc `release/2.0`).
5. Duyệt cây thư mục hoặc tìm tệp qua ô lọc, rồi mở tệp nguồn.

Nếu bạn chỉ xem PR **Files changed**, đó là diff của đề xuất thay đổi. Bitbucket Cloud có chức năng Annotate/Blame ở **Source của tệp**; đừng giả định nút tương tự luôn có ngay trong màn hình PR diff.

### Bước 2 — Bật chế độ Annotate/Blame

Trong trang xem **Source** của tệp, tìm menu thao tác **…** ở vùng phía trên nội dung tệp. Chọn **Annotate/Blame** (tên cũ trong một số giao diện là **Annotate** hoặc **Blame**).

Bitbucket hiển thị chú thích theo từng dòng hoặc từng nhóm dòng, thường với thông tin commit đã sửa dòng, tác giả, thời gian và liên kết commit. Bạn có thể chọn mã commit để mở chi tiết, xem diff và lần ngược về PR nếu có liên kết.

> Atlassian đã đổi nhãn **Annotate** thành **Annotate/Blame** để chức năng này dễ nhận biết hơn. Nếu không thấy, hãy chắc rằng bạn đang mở **một tệp** ở Source, không phải thư mục hoặc trang PR diff. Vị trí menu và cách bố trí có thể thay đổi theo giao diện.

### Bước 3 — Truy vết ngược từ dòng đến ngữ cảnh

Ví dụ: dòng kiểm tra quyền trong `src/services/access-control.ts` có annotation trỏ đến commit `4d5e6f7`. Thực hiện:

1. Ghi lại **mã commit**, đường dẫn, số dòng và **nhánh/commit gốc đang xem**.
2. Mở commit từ annotation, đọc **commit message** và **diff**.
3. Xem những tệp khác được sửa cùng commit; nhiều thay đổi chỉ có ý nghĩa khi xét cùng nhau.
4. Nếu có PR liên quan, đọc mô tả, bình luận review, kết quả Bitbucket Pipelines và merge checks ở thời điểm thay đổi.
5. Đối chiếu yêu cầu nghiệp vụ hoặc ticket trước khi kết luận dòng mã đúng/sai.

### Bước 4 — So sánh giữa hai phiên bản

Nếu ở `main` dòng 31 thuộc commit A nhưng ở `release/2.0` thuộc commit B, hãy kiểm tra khác biệt giữa hai nhánh. Blame phản ánh lịch sử **của phiên bản đang chọn**, không đại diện cho toàn bộ repository.

**Giao diện không tải được blame?** Trong một số trường hợp Bitbucket Cloud có thể báo “Something went wrong” khi mở Annotate/Blame. Bạn vẫn có thể dùng Git CLI trong bản clone đầy đủ để đối chiếu; chưa nên suy ra repository bị hỏng hoặc người dùng mất quyền.

## 5. Truy vết bằng Git CLI

Git CLI hữu ích khi cần tập trung vào một khoảng dòng, muốn bỏ qua thay đổi chỉ liên quan đến khoảng trắng hoặc muốn tìm nguồn gốc của mã được chuyển từ tệp khác.

### 5.1. Lấy lịch sử cần thiết

Với repository đã clone và người dùng có quyền truy cập:

```bash
# Chạy trong thư mục repository Git đã clone.
git status
git fetch origin
git branch -r
```

`git fetch origin` tải commit và cập nhật remote-tracking refs cục bộ, **không push lên Bitbucket**. Lệnh này cần kết nối mạng và quyền đọc. Nếu muốn giữ bối cảnh điều tra cố định, ghi lại mã commit thay vì chỉ dùng tên nhánh vốn có thể thay đổi theo thời gian.

### 5.2. Blame toàn tệp hoặc đoạn dòng

```bash
# Blame theo phiên bản HEAD của repository local:
git blame -- src/services/access-control.ts

# Blame phiên bản nhánh main trên origin đã được fetch:
git blame origin/main -- src/services/access-control.ts

# Chỉ xem các dòng 28 đến 35 (tính cả hai đầu):
git blame -L 28,35 origin/main -- src/services/access-control.ts

# Cùng khoảng trên, tính từ dòng 28 lấy 8 dòng:
git blame -L 28,+8 origin/main -- src/services/access-control.ts
```

Theo cú pháp trên, `origin/main` phải tồn tại ở bản clone và đường dẫn phải đúng trong **cây tệp của phiên bản đang xem**. Nếu repository chưa fetch hoặc chỉ clone một phần lịch sử, kết quả có thể thiếu bối cảnh quá khứ.

> Không nhầm `-L 28,35` của blame với `git log -L`: cả hai đều hỗ trợ điều tra đoạn mã nhưng có ý nghĩa và định dạng đầu ra khác nhau.

### 5.3. Đọc kết quả blame

Với dòng như:

```text
4d5e6f7 (Chi 2026-12-01 09:15:00 +0700 31) return user.role === 'admin';
```

| Phần | Ý nghĩa |
| --- | --- |
| `4d5e6f7` | Hash rút gọn của commit được quy cho dòng. |
| `Chi` | Tên **author** ghi trong metadata commit; có thể khác người merge hoặc reviewer. |
| `2026-12-01 09:15...` | Thời gian của author trong commit; không nhất thiết là thời gian triển khai production. |
| `31` | Số dòng trong phiên bản tệp được hiển thị. |
| `return user.role...` | Nội dung dòng ở phiên bản đang xem. |

Bạn có thể mở commit đầy đủ:

```bash
# Thay hash minh họa bằng hash thật lấy từ blame.
git show --stat 4d5e6f7
git show 4d5e6f7 -- src/services/access-control.ts
```

`git show` cho biết commit đã sửa những gì. Nếu commit chỉ đổi tên biến hoặc định dạng mã, cần truy tiếp lịch sử trước đó thay vì quy toàn bộ quyết định nghiệp vụ cho author của commit này.

## 6. Các tùy chọn blame hữu ích khi điều tra

| Tùy chọn | Cách dùng | Khi nên dùng |
| --- | --- | --- |
| `-L 28,35` | Giới hạn dòng 28–35 | Chỉ cần truy một vùng cụ thể, giảm đầu ra. |
| `-w` | Bỏ qua khác biệt whitespace khi quy nguồn gốc | Tệp vừa thay đổi indent, khoảng trắng hoặc được format hàng loạt. |
| `-M` | Phát hiện dòng/khối mã di chuyển **trong cùng tệp** | Hàm hoặc khối mã được sắp xếp lại. |
| `-C` | Tìm mã được di chuyển/sao chép **giữa các tệp** | Refactor tách module, chuyển hàm sang tệp khác. |
| `-C -C` hoặc `-C -C -C` | Mở rộng cách dò mã được sao chép trong lịch sử | Khi `-C` một lần vẫn dừng ở commit tạo/tách tệp. |
| `--ignore-revs-file=<file>` | Bỏ qua các commit được liệt kê khi quy blame | Nhóm có một lần chạy formatter trên toàn repo. |
| `-e` | Hiện email author thay cho tên | Chỉ dùng khi cần kiểm tra metadata và phù hợp chính sách quyền riêng tư. |
| `--line-porcelain` | Đầu ra cấu trúc theo dòng cho script | Phân tích dữ liệu blame tự động, cần định dạng ổn định hơn bảng mặc định. |

### Bỏ qua thay đổi định dạng

```bash
# Bỏ qua whitespace:
git blame -w -L 28,35 origin/main -- src/services/access-control.ts

# Tìm nguồn gốc khi các khối mã di chuyển:
git blame -w -M -C origin/main -- src/services/access-control.ts
```

`-w` chỉ bỏ qua sự khác biệt whitespace khi so sánh dòng, **không** tự khôi phục nội dung đã bị chỉnh sửa. `-M` và `-C` tăng công việc phân tích, có thể chậm hơn trên lịch sử/tệp lớn và không bảo đảm tìm được mọi trường hợp mã được viết lại sâu.

### Bỏ qua commit formatter đã được nhóm xác nhận

Nếu repository đã có tệp danh sách các commit formatter được đồng thuận bỏ qua, ví dụ `.git-blame-ignore-revs`:

```bash
# File .git-blame-ignore-revs chứa mỗi dòng một hash commit đầy đủ.
git blame --ignore-revs-file=.git-blame-ignore-revs \
  origin/main -- src/services/access-control.ts
```

Tham số chỉ hữu ích **khi tệp danh sách đã tồn tại** và các hash đúng. Đừng tự bỏ qua commit nghi gây lỗi để có một kết luận “dễ chịu” hơn; cần thống nhất với nhóm. Đôi khi một dòng không thể quy chắc chắn về commit trước sau khi bỏ qua revision và Git sẽ đánh dấu theo cấu hình blame.

### Theo dõi khi đổi tên hoặc chuyển tệp

Git blame **tự theo dấu trường hợp đổi tên toàn bộ tệp** trong lịch sử khi thông tin đủ để nhận diện. Nếu mã chỉ **được sao chép/chuyển một phần** sang tệp khác, hãy dùng `-M`, `-C` và đối chiếu `git log`:

```bash
# Xem lịch sử tệp, kể cả khi có đổi tên:
git log --follow --oneline -- src/services/access-control.ts

# Tìm nguyên nhân một chuỗi mã được thêm hoặc xóa:
git log --oneline -S'canAccess' -- src/services/access-control.ts

# Tìm commit thay đổi những dòng khớp regex:
git log --oneline -G'user\.role' -- src/services/access-control.ts
```

`--follow` có tác dụng với lịch sử **một đường dẫn tệp** trong `git log`, không phải tham số bắt buộc của `git blame`. `-S` tìm thay đổi số lần xuất hiện của chuỗi trong diff; `-G` tìm các dòng được thêm/xóa khớp biểu thức chính quy. Hai cách tìm có thể trả về những tập commit khác nhau.

## 7. Ví dụ: điều tra lỗi sau refactor

**Bối cảnh:** API từ chối người dùng hợp lệ sau khi nhóm đưa thay đổi mới lên `main`. Trong `src/services/access-control.ts`, hàm `canAccess` có đoạn:

```typescript
export function canAccess(user: User): boolean {
  if (!user.active) {
    return false;
  }
  return user.role === 'admin';
}
```

Bạn muốn biết **vì sao điều kiện role hiện tại chỉ nhận admin**, thay vì hỏi ngay “ai viết dòng này?”.

### Quy trình truy vết

1. Xác định **commit hoặc tag của phiên bản đang lỗi**, đường dẫn tệp và số dòng có điều kiện `role`.
2. Trên Bitbucket Cloud, mở **Source → tệp → … → Annotate/Blame**; chọn annotation của dòng `return user.role === 'admin';`.
3. Lưu hash commit được hiển thị, rồi mở **commit diff** và PR liên quan (nếu có). Kiểm tra mô tả nghiệp vụ, reviewer và kết quả build.
4. Nếu commit gần nhất chỉ format lại toàn bộ tệp, thử `git blame -w`. Nếu hàm vừa chuyển từ một module khác, thử `git blame -M -C`.
5. Dùng `git log -S` hoặc `git log -G` tìm các commit thêm/xóa điều kiện role. So sánh với test hiện có để hiểu hành vi dự kiến.
6. Ghi một bản tóm tắt khách quan gồm phiên bản phát hành, tệp/dòng, các commit liên quan, lý do nghi vấn và một ví dụ tái hiện. Trao đổi trong PR hoặc issue với người phụ trách module.

**Ví dụ kết luận phù hợp:**

> “Trên phiên bản phát hành X, điều kiện kiểm tra quyền của `canAccess` ở `src/services/access-control.ts` chỉ nhận `admin`. Blame dẫn đến commit A; diff cho thấy commit A đưa điều kiện này vào sau khi refactor. PR liên quan ghi mục tiêu chặn quyền với nhóm khách. Cần đối chiếu lại yêu cầu dành cho người dùng `editor` trước khi sửa logic.”

Điều **chưa được kết luận** từ blame: “Tác giả commit A gây lỗi”, “đã chạy trên production từ ngày của commit”, “mọi thay đổi trước A không liên quan” hoặc “merge checks/Pipelines đã kiểm tra đầy đủ trường hợp nghiệp vụ này”.

### Mở rộng: dòng bị xóa có truy vết bằng blame được không?

Blame trên phiên bản hiện tại **không hiển thị các dòng đã bị xóa**. Nếu bạn nghi một điều kiện cũ bị bỏ, dùng:

```bash
# Tìm các commit thay đổi số lần xuất hiện của chuỗi cụ thể:
git log --oneline -S'user.active' -- src/services/access-control.ts

# Xem diff của commit nghi vấn sau khi tìm được hash:
git show <commit-hash> -- src/services/access-control.ts
```

Trong lệnh cuối, thay `<commit-hash>` bằng hash thực; dấu ngoặc nhọn là ký hiệu hướng dẫn chứ không phải tham số giữ nguyên để chạy. Nếu mã bị xóa từ phiên bản rất cũ, có thể cần truy tệp theo tên cũ hoặc chạy trên lịch sử đầy đủ.

## 8. Giới hạn của blame và những hiểu lầm thường gặp

1. **Commit cuối cùng không phải người chịu trách nhiệm duy nhất.** Author metadata có thể được đặt khác nhau, commit có thể được squash/rebase/cherry-pick, và người review/merge cũng tham gia quyết định.
2. **Formatter che nguồn gốc.** Một commit đổi dấu cách hoặc xuống dòng có thể xuất hiện trên nhiều dòng dù logic được viết từ lâu. So sánh `-w` hoặc ignore-revs đã được nhóm phê duyệt.
3. **Chuyển mã giữa tệp.** Khi mã được chuyển hoặc chép, blame thông thường có thể chỉ tới commit refactor. Thử `-M -C` và `git log --follow` theo đường dẫn liên quan.
4. **Dòng đã xóa không còn xuất hiện.** Dùng `git log -S/-G`, `git show` và diff giữa các commit để tìm những lần xóa/thay thế.
5. **Nhầm phiên bản.** Blame trên `main` mới không giải thích chắc chắn lỗi của build/tag cũ. Ghi chính xác hash/tag phát hành.
6. **Lịch sử clone không đầy đủ.** Shallow clone thiếu commit tổ tiên có thể làm blame dừng ở ranh giới lịch sử; cần tải thêm lịch sử nếu có quyền và được phép.
7. **Không suy ý định từ tên tác giả.** Blame không cho biết bối cảnh ticket, yêu cầu nghiệp vụ, quyết định code review hay ảnh hưởng runtime.
8. **Blame không thay thế kiểm thử.** Khi sửa một dòng, vẫn cần test, PR review, merge checks và Pipelines phù hợp với quy trình nhóm.

Trong trao đổi nhóm, nên hỏi **“Thay đổi này được đưa vào để xử lý yêu cầu nào?”** thay vì hỏi **“Ai đã làm hỏng mã?”**. Mục tiêu là khôi phục bối cảnh và sửa lỗi nhanh, chính xác.

## 9. Xử lý sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Không thấy **Annotate/Blame** trong PR | Chức năng nằm ở trang Source của **một tệp**, không nhất thiết có trên PR diff | Mở tệp trong Source tại nhánh/commit tương ứng, rồi dùng menu `…`. |
| Bitbucket báo **Something went wrong** khi mở blame | Lỗi tạm thời phía giao diện/dịch vụ | Thử lại sau, kiểm tra quyền đọc và dùng `git blame` trong bản clone làm cách đối chiếu. |
| `fatal: no such path ... in HEAD` | Sai đường dẫn, sai chữ hoa/thường, tệp không tồn tại ở commit đang xem hoặc chưa tracked | Xem `git ls-tree -r --name-only <revision>`, chọn đúng revision và đường dẫn. |
| `fatal: not a git repository` | Terminal đang ở ngoài thư mục Git | Mở terminal trong bản clone hợp lệ, xác nhận `git status` chạy được. |
| Blame chỉ hiện commit gần đây sau khi format | Whitespace hoặc sắp xếp mã làm thay attribution | Thử `-w`, `-M` và ignore-revs khi phù hợp. |
| Blame quy toàn bộ tệp cho commit tạo tệp mới | Refactor tách tệp hoặc lịch sử commit không đầy đủ | Thử `-C` nhiều lần, kiểm tra `git log --follow` và trạng thái shallow. |
| `origin/main` không tồn tại | Remote/branch khác tên hoặc chưa fetch | Kiểm tra `git branch -r`, `git remote -v` rồi dùng ref đúng. |
| Không xem được repo private hoặc clone bị từ chối | Thiếu quyền Read, xác thực SSH/HTTPS sai | Xác nhận tài khoản, URL, quyền repository và credential với quản trị viên. |
| Kết quả khác giữa Bitbucket và máy local | Đang xem hai commit khác nhau, local chưa fetch, có nội dung chưa commit | Ghi rõ hash đang xem, fetch nếu phù hợp và dùng `git blame <revision> -- <path>` để đối chiếu. |
| Không tìm thấy dòng đã xóa | Blame chỉ xét dòng còn tồn tại trong phiên bản đích | Dùng `git log -S/-G`, commit diff và các revision cũ. |

Nếu repository dùng Git LFS hoặc có tệp nhị phân, blame ở mức dòng có thể không phù hợp: cần chọn tệp văn bản nguồn hoặc công cụ phân tích chuyên biệt. Không đẩy commit hay chỉnh nhánh bảo vệ chỉ để “sửa” giao diện blame.

## 10. Bài thực hành có hướng dẫn

**Tình huống:** Trong repository thử nghiệm hoặc repo được phép đọc, tệp `src/services/access-control.ts` có hàm `canAccess`. Bạn muốn biết commit nào gần nhất sửa điều kiện kiểm tra quyền trên nhánh `main`.

### Nhiệm vụ

1. Trên Bitbucket Cloud, mở **Source**, chọn đúng `main` và tệp cần kiểm tra.
2. Mở **Annotate/Blame**, tìm dòng điều kiện `role` và ghi **hash commit + author + thời gian + số dòng**.
3. Mở commit diff; ghi lại những tệp liên quan và PR có liên kết (nếu có).
4. Trong bản clone local, chạy các lệnh tương đương dưới đây bằng đường dẫn/dòng thực tế:

   ```bash
   git fetch origin
   git blame -L 20,35 origin/main -- src/services/access-control.ts
   git blame -w -M -C -L 20,35 origin/main -- src/services/access-control.ts
   git log --oneline -S'canAccess' -- src/services/access-control.ts
   ```

5. So sánh hash xuất hiện ở chế độ mặc định với kết quả dùng `-w -M -C`. Nếu khác, giải thích khả năng commit định dạng hoặc chuyển mã; nếu giống, ghi nhận không thấy khác biệt trong đoạn đã kiểm tra.
6. Ghi kết luận 4–6 câu, phân biệt **sự thật từ Git** với **giả thuyết nguyên nhân lỗi**. Đề xuất bước tiếp theo như đọc PR, kiểm tra test hoặc trao đổi với người phụ trách.

**Mẫu biên bản điều tra**

| Trường | Nội dung cần điền |
| --- | --- |
| Repository / phiên bản | Workspace, tên repo, hash/tag/branch đang xem |
| Tệp / dòng | Đường dẫn chính xác, dòng hoặc hàm |
| Commit từ blame | Hash, author, thời điểm |
| Commit diff | Nội dung thay đổi liên quan |
| PR / issue / CI | Liên kết bối cảnh nếu có |
| Bằng chứng xác minh | Kết quả UI và CLI, nếu khác nhau nêu lý do khả dĩ |
| Kết luận / bước tiếp | Điều đã biết, điều chưa chắc, người/nhóm cần trao đổi |

### Tự kiểm tra

1. `git blame` khác `git log --follow` ở điểm nào?
2. Vì sao một commit format lại tệp có thể xuất hiện như tác giả của nhiều dòng?
3. Khi chuyển hàm từ `auth.ts` sang `access-control.ts`, cần thử những tùy chọn nào?
4. Vì sao phải chọn đúng hash/tag của bản đang lỗi trước khi blame?
5. Nếu dòng mã cũ đã bị xóa, tại sao blame phiên bản hiện tại không đủ?
6. Blame có chứng minh người được ghi ở cột author là người gây ra lỗi production không?

## 11. Checklist hoàn thành

- [ ] Tôi biết mục đích và giới hạn của blame.
- [ ] Tôi xác định được repository, nhánh/commit, tệp và dòng cần phân tích.
- [ ] Tôi biết mở **Source → tệp → Annotate/Blame** trên Bitbucket Cloud.
- [ ] Tôi đọc được hash, author, thời gian và nội dung dòng trong kết quả.
- [ ] Tôi dùng được `git blame -L` và `git show` để đối chiếu thay đổi.
- [ ] Tôi biết khi nào nên thử `-w`, `-M`, `-C` và ignore-revs.
- [ ] Tôi biết tìm lịch sử dòng bị xóa bằng `git log -S/-G`.
- [ ] Tôi không nhầm blame với PR review, quyền tác giả thực tế hoặc nguyên nhân sự cố.
- [ ] Tôi đưa được kết luận có bằng chứng, đúng phiên bản, kèm việc cần kiểm tra tiếp.

Blame phát huy giá trị lớn nhất khi được dùng như một **công cụ tìm bối cảnh**. Kết hợp annotation theo dòng với commit diff, PR, code review và trạng thái Bitbucket Pipelines giúp nhóm điều tra chính xác mà vẫn giữ quy trình cộng tác và bảo vệ nhánh phù hợp.

## Tài liệu tham khảo chính thức

- [Git blame — Tài liệu Git](https://git-scm.com/docs/git-blame)
- [Git log — Tài liệu Git](https://git-scm.com/docs/git-log)
- [Git show — Tài liệu Git](https://git-scm.com/docs/git-show)
- [Improving discoverability of the git blame functionality on Bitbucket Cloud UI — Atlassian](https://www.atlassian.com/blog/bitbucket/improving-discoverability-of-the-git-blame-functionality-on-bitbucket-cloud-ui)
- [Add, edit, and commit to source files — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/add-edit-and-commit-to-source-files/)
- [Commits missing from file's history dropdown on Bitbucket Cloud UI — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/commits-missing-from-files-history-dropdown-on-bitbucket-cloud-ui/)
