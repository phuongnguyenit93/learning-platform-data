# Confounding, selection bias và reverse causality

Nhóm sản phẩm nhận thấy người dùng **xem nhiều tin đăng tài sản** thường có tỷ lệ tạo yêu cầu thuê cao hơn. Có thể kết luận rằng “thúc đẩy lượt xem sẽ làm tăng chuyển đổi” không? Chưa thể. Người có nhu cầu thuê rõ ràng có thể **vừa xem nhiều vừa dễ chuyển đổi** (*confounding*); log phân tích có thể chỉ ghi nhận đầy đủ những phiên đã hoàn tất (*selection bias*); hoặc người dùng **đã quyết định thuê rồi mới xem lại nhiều chi tiết** (*reverse causality*).

Bài học thuộc chương **Cơ sở suy luận nhân quả** của module **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó khuyến nghị dựa trên bằng chứng. Trọng tâm ở đây là **phân biệt ba cơ chế khiến liên hệ quan sát không tương đương tác động nhân quả**, biểu diễn chúng bằng sơ đồ nhân quả (DAG), định lượng bằng ví dụ và chọn bước kiểm chứng phù hợp.

**Một tương quan có thể có ích cho dự báo mà vẫn không trả lời được câu hỏi “nếu can thiệp, kết quả sẽ thay đổi bao nhiêu?”.** Đồng thời, việc dùng một mô hình hồi quy, kiểm định p-value thấp hoặc có một tập dữ liệu rất lớn không tự xóa được những sai lệch này.

## Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **association**, **prediction** và **causal effect**; xác định kết quả phản thực (*counterfactual*) cần ước lượng.
2. Nhận diện confounder, mediator và collider trong DAG; hiểu vì sao **điều chỉnh nhầm biến có thể tạo bias**.
3. Tính ví dụ số học về confounding và nghịch lý Simpson: quan hệ gộp có dấu trái với quan hệ trong từng tầng.
4. Giải thích selection bias do mẫu được quan sát khác quần thể đích, đặc biệt khi điều kiện chọn mẫu là **collider**.
5. Phân biệt reverse causality với confounding, đồng thời phát hiện vòng phản hồi và rò rỉ thông tin tương lai.
6. Chọn phương pháp kiểm chứng phù hợp: ngẫu nhiên hóa, phân tầng/standardization, regression, propensity scores, inverse probability weighting, phân tích panel hay các thiết kế quasi-experiment.
7. Nêu rõ **assumptions** và giới hạn; không khẳng định quan hệ nhân quả chỉ từ một phép điều chỉnh thống kê.
8. Dùng Python/R tái tạo những ví dụ giả định và viết báo cáo trung thực về điều quan sát được và điều chưa thể suy ra.

## 1. Ba câu hỏi thường bị nhầm lẫn

Xét \(A\): một người dùng có tiếp xúc với gợi ý tìm kiếm mới (1) hay không (0); \(Y\): có tạo yêu cầu thuê hợp lệ trong 7 ngày (1) hay không (0).

| Câu hỏi | Đại lượng muốn biết | Phân tích giúp gì? |
| --- | --- | --- |
| **Mô tả**: tỷ lệ chuyển đổi giữa A=1 và A=0 chênh bao nhiêu? | \(P(Y=1\mid A=1)-P(Y=1\mid A=0)\) | Thống kê mô tả các nhóm đã quan sát |
| **Dự báo**: biết A cùng các biến khác, ai có khả năng chuyển đổi cao? | \(P(Y=1\mid A,X)\) trên tập đích | Mô hình dự báo với đánh giá ngoài mẫu |
| **Nhân quả**: nếu cùng một quần thể được gán A=1 thay vì A=0, chuyển đổi sẽ thay đổi bao nhiêu? | \(E[Y(1)-Y(0)]\) hoặc một estimand khác | Thiết kế nhận diện nhân quả và giả định bổ sung |

Hai xác suất có điều kiện trên **nhóm tự chọn A** có thể khác nhau vì bản thân nhóm có nhu cầu, ngân sách, khu vực hoặc hành vi khác nhau **trước khi thấy tính năng**. Hiệu gộp không tự bằng tác động của việc gán tính năng.

### 1.1. Prediction tốt không đảm bảo khuyến nghị can thiệp đúng

Giả sử mô hình dự báo thấy khách có nhiều lần liên hệ hỗ trợ sẽ dễ hủy giao dịch. Điều đó có thể giúp **cảnh báo rủi ro**, nhưng không suy ra rằng **giảm số lần hỗ trợ** sẽ làm khách ít hủy hơn: khách sắp hủy có thể là người chủ động liên hệ nhiều. Chặn hỗ trợ còn có thể gây hại.

**Quy tắc:** Trước khi phân tích, viết rõ câu hỏi là **“ai sẽ xảy ra Y?”** hay **“nếu thay A thì Y sẽ thay đổi ra sao?”**. Chỉ câu thứ hai cần nhận diện causal effect; nó không được giải quyết bằng việc có điểm dự báo cao.

## 2. Potential outcomes và estimand: tác động của điều gì lên ai?

Với mỗi đơn vị \(i\) (ví dụ một người dùng đủ điều kiện), định nghĩa hai kết quả tiềm năng:

- \(Y_i(1)\): kết quả nếu người đó **được gán** phiên bản tính năng mới.
- \(Y_i(0)\): kết quả nếu cùng người đó **được gán** phiên bản đối chứng.

Tác động nhân quả cá nhân:

\[
\tau_i=Y_i(1)-Y_i(0).
\]

Trong một thời điểm và cùng một định nghĩa can thiệp, ta thường **chỉ quan sát một kết quả** cho mỗi người: \(Y_i=Y_i(A_i)\) theo giả định **consistency**. Kết quả còn lại là **phản thực**, không thể tra trực tiếp từ một bảng log. Đây là vấn đề cơ bản của suy luận nhân quả.

Một estimand phổ biến là **Average Treatment Effect (ATE)**:

\[
\boxed{\mathrm{ATE}=E[Y(1)-Y(0)]}.
\]

Nếu \(Y\) là 0/1, ATE trên thang hiệu nguy cơ là **điểm xác suất chuyển đổi**, thường báo bằng **điểm phần trăm**. ATE = +0,05 nghĩa là tăng kỳ vọng **5 điểm phần trăm**, không phải tăng 5% tương đối.

Ngoài ra có:

- **ATT** (*Average Treatment Effect on the Treated*): \(E[Y(1)-Y(0)\mid A=1]\), tác động trung bình trong nhóm thực sự được điều trị.
- **CATE** (*Conditional Average Treatment Effect*): \(E[Y(1)-Y(0)\mid X=x]\), tác động theo đặc trưng **được xác định trước can thiệp**.
- **ITT** (*Intention-to-Treat*): tác động của **được phân bổ** vào treatment, bất kể có dùng đầy đủ tính năng hay không, theo thiết kế thử nghiệm. ITT thường khác tác động thực sự **sử dụng** tính năng nếu có noncompliance.

Không được tráo đổi ATE/ATT/ITT vì chúng có thể khác nhau, nhất là khi việc tiếp nhận treatment phụ thuộc vào động lực sử dụng.

### 2.1. Những điều kiện nền tảng của nhận diện

Tùy thiết kế, để dùng phân tích quan sát điều chỉnh biến nền \(C\) cho ATE, thường cần:

1. **Consistency / treatment được định nghĩa rõ:** \(Y=Y(A)\), không gộp các phiên bản “treatment” có cơ chế rất khác nhau mà không giải thích.
2. **Conditional exchangeability:** \((Y(1),Y(0))\perp A\mid C\). Sau khi xét \(C\), nhóm A=1 và A=0 có thể được xem so sánh được về kết quả phản thực. Đây là **giả định không có confounding chưa đo đủ**, thường khó xác minh hoàn toàn.
3. **Positivity / overlap:** \(0<P(A=a\mid C=c)<1\) đối với các giá trị c có trong quần thể cần suy luận. Phải có khả năng so sánh cả hai treatment ở những tầng liên quan.
4. **No interference / cấu trúc tác động xác định:** Kết quả của người này không bị ảnh hưởng bởi treatment của người khác theo giả định mô hình, hoặc phải sử dụng estimand/thiết kế có xét lan truyền.

Các điều kiện trên không được **chứng minh** bằng cách hồi quy có R² cao hay p-value nhỏ. Với thử nghiệm randomize hợp lệ, exchangeability theo phân bổ thường được hỗ trợ bởi thiết kế, nhưng còn phải xét mất dữ liệu, lỗi phân bổ, can thiệp chéo và đơn vị randomization.

## 3. DAG: bản đồ giả thuyết về cơ chế tạo dữ liệu

**Directed Acyclic Graph (DAG)** là đồ thị có nút là biến và mũi tên biểu thị **hướng ảnh hưởng nhân quả giả định**, không có chu trình có hướng trong biểu diễn tĩnh. DAG dùng để thảo luận những đường liên hệ có thể tạo bias và quyết định **biến nào có nên điều chỉnh**.

Ký hiệu cơ bản trong bài:

- \(A\): exposure hoặc treatment.
- \(Y\): outcome.
- \(C\): một biến nền trước treatment có thể gây confounding.
- \(M\): mediator trên đường từ A tới Y.
- \(S\): chỉ báo đơn vị có được đưa vào dữ liệu phân tích hay không.
- \(U\): yếu tố chưa đo được.

Một đường **backdoor** đi vào \(A\) bằng mũi tên hướng tới A có thể tạo liên hệ không nhân quả giữa A và Y.

~~~text
Confounding:
       C
      / \
     v   v
     A -> Y

Mediation:
     A -> M -> Y

Collider/selection:
     A -> S <- Y

Reverse causality:
     Y -> A
~~~

Đây là **bốn giả thuyết nhân quả khác nhau**. DAG không được suy ra duy nhất từ correlation hay từ một mô hình học máy; mũi tên cần được biện minh bằng **kiến thức nghiệp vụ, thời điểm đo, cơ chế phân bổ và nguồn dữ liệu**.

### 3.1. Fork, chain và collider

| Cấu trúc | Dạng | Điều xảy ra khi điều chỉnh biến giữa |
| --- | --- | --- |
| **Fork (nguồn chung)** | \(A\leftarrow C\rightarrow Y\) | Xét C có thể chặn đường backdoor, nếu C đo phù hợp và đủ điều kiện |
| **Chain (trung gian)** | \(A\rightarrow M\rightarrow Y\) | Điều chỉnh M có thể loại một phần **tác động gián tiếp**, đổi estimand từ total effect |
| **Collider (hội tụ)** | \(A\rightarrow S\leftarrow Y\) | Điều kiện hóa trên S có thể **mở ra** liên hệ giữa A và Y dù ban đầu độc lập |

Câu “đưa càng nhiều biến vào mô hình càng an toàn” là sai trong suy luận nhân quả. Một biến rất giỏi **dự báo Y** chưa chắc là biến thích hợp để **điều chỉnh** khi cần tác động tổng của A.

### 3.2. DAG và thời gian

Không đặt một biến được ghi **sau kết quả** làm “confounder trước treatment” chỉ vì nó có tên giống đặc điểm người dùng. Ví dụ, loại khách “quay lại” tính ở cuối tháng có thể đã **chịu ảnh hưởng của tính năng**; chỉ nhãn tại **thời điểm phân treatment** mới là một ứng viên biến nền.

Nếu quan hệ phản hồi diễn ra qua nhiều kỳ, DAG tĩnh không nên có chu trình \(A\rightarrow Y\rightarrow A\) tại cùng thời điểm. Cần **đánh chỉ số thời gian**, chẳng hạn \(A_t\rightarrow Y_{t+1}\rightarrow A_{t+2}\), rồi xét các yếu tố thay đổi theo thời gian.

## 4. Confounding: một nguyên nhân chung làm méo quan hệ A–Y

**Confounding** xảy ra khi một hoặc nhiều nguyên nhân liên quan đến cả **việc nhận treatment/exposure** và **outcome**, tạo đường liên hệ không nhân quả khiến so sánh A=1 và A=0 sai lệch so với tác động mong muốn.

Ví dụ trên nền tảng cho thuê:

- Người có **nhu cầu thuê cấp bách trước khi nhìn gợi ý** thường tìm kiếm nhiều hơn.
- Cùng người đó cũng có khả năng tạo yêu cầu thuê cao hơn dù giao diện không thay đổi.
- Nếu A là việc **chủ động sử dụng gợi ý**, nhóm dùng gợi ý sẽ có nhiều khách cấp bách hơn.

Giả thuyết DAG:

~~~text
C = Nhu cầu thuê trước can thiệp
         |                  |
         v                  v
A = Sử dụng gợi ý -----> Y = Chuyển đổi
~~~

Quan hệ quan sát A–Y gồm **đường tác động được hỏi** \(A\rightarrow Y\) và **đường backdoor** \(A\leftarrow C\rightarrow Y\). Khi không xử lý C, ta khó tách hai thành phần.

### 4.1. Confounder phải có cơ chế phù hợp, không chỉ tương quan

Một biến có liên hệ với A và Y **chưa đủ** để kết luận là confounder cần điều chỉnh. Cần xét:

- Nó có xảy ra **trước treatment** và không phải là hậu quả của A?
- DAG nghiệp vụ có đường gây liên hệ không nhân quả qua biến đó?
- Có phải biến được tạo vì chọn mẫu hay vì cùng chịu ảnh hưởng của A và Y (collider)?
- Nó là một **proxy** đo yếu tố nền, hay được định nghĩa dựa trên outcome?
- Điều chỉnh có làm mất overlap hoặc khiến số mẫu hiệu dụng quá nhỏ không?

Một biến chỉ liên quan mạnh đến Y, nhưng không đến A, có thể cải thiện **độ chính xác** của một ước lượng mà không nhất thiết là nguyên nhân gây confounding. Một biến chỉ liên quan đến A cũng không tự là confounder.

### 4.2. Những dấu hiệu thường gặp

Confounding có thể hiện diện khi:

- Tỷ lệ chuyển đổi giữa hai nhóm khác xa, nhưng nhóm A có nhiều khách có nhu cầu cao.
- Treatment **không được randomize**, mà do khách tự đăng ký hoặc nhân viên tự chọn.
- Khác biệt biến nền lớn trước ngày treatment.
- So sánh trong từng tầng biến nền cho kết quả khác mạnh so với so sánh gộp.
- Một thay đổi về phân khúc hoặc chiến dịch tiếp thị làm quan hệ gộp đổi chiều.

Không có dấu hiệu nào tự **chứng minh** tất cả confounding đã được xác định. Việc không thấy khác biệt ở vài biến đã đo cũng không loại trừ \(U\) chưa quan sát.


## 5. Ví dụ confounding và nghịch lý Simpson: gộp tăng, trong từng nhóm lại giảm

*Tất cả số liệu dưới đây là dữ liệu giả định để học phép tính, không phải số liệu sản phẩm thật. Mỗi dòng bảng là một người dùng, một kết quả 0/1 trong cùng cửa sổ 7 ngày.*

Giả sử A=1 là **người dùng tự chọn bật một tính năng gợi ý**, A=0 là không bật. Biến nền C được ghi **trước khi người dùng chọn**: nhu cầu thuê **cao** hoặc **thấp**.

| Nhu cầu trước treatment | A | Số người | Chuyển đổi | Tỷ lệ |
| --- | ---: | ---: | ---: | ---: |
| Cao | 1 | **80** | **48** | **60%** |
| Cao | 0 | **20** | **14** | **70%** |
| Thấp | 1 | **20** | **2** | **10%** |
| Thấp | 0 | **80** | **16** | **20%** |

### 5.1. So sánh gộp — kết quả rất dễ gây hiểu lầm

Nhóm tự bật A=1 có:

\[
\hat p_1=\frac{48+2}{80+20}
=\frac{50}{100}
=\boxed{50\%}.
\]

Nhóm không bật A=0 có:

\[
\hat p_0=\frac{14+16}{20+80}
=\frac{30}{100}
=\boxed{30\%}.
\]

Hiệu tỷ lệ gộp:

\[
\hat p_1-\hat p_0=50\%-30\%
=\boxed{+20\text{ điểm phần trăm}}.
\]

Một báo cáo vội vàng có thể nói “Bật tính năng giúp tăng chuyển đổi 20 điểm phần trăm”. Kết luận **nhân quả** ấy chưa có căn cứ, vì người bật tính năng có **80% khách nhu cầu cao**, còn người không bật chỉ **20% khách nhu cầu cao**.

### 5.2. So trong từng tầng nhu cầu

Trong khách **nhu cầu cao**:

\[
\frac{48}{80}-\frac{14}{20}
=60\%-70\%
=\boxed{-10\text{ điểm phần trăm}}.
\]

Trong khách **nhu cầu thấp**:

\[
\frac{2}{20}-\frac{16}{80}
=10\%-20\%
=\boxed{-10\text{ điểm phần trăm}}.
\]

**Trong cả hai tầng, tỷ lệ của nhóm A=1 thấp hơn A=0 10 điểm phần trăm, trong khi gộp lại cao hơn 20 điểm phần trăm.**

Đây là ví dụ minh họa **nghịch lý Simpson**: sự khác biệt tỷ trọng tầng làm quan hệ gộp đảo dấu so với quan hệ trong từng tầng. Điều đó phản ánh việc so sánh gộp các quần thể có cơ cấu nhu cầu khác nhau.

### 5.3. Standardization về cùng một quần thể tham chiếu

Tổng dữ liệu có **100 người nhu cầu cao** và **100 người nhu cầu thấp**, nên cơ cấu tham chiếu chung là 50%/50%.

Tỷ lệ A=1 nếu chuẩn hóa trên cơ cấu đó:

\[
\hat p_1^{std}
=0{,}5(0{,}60)+0{,}5(0{,}10)
=\boxed{35\%}.
\]

Tỷ lệ A=0 được chuẩn hóa cùng cơ cấu:

\[
\hat p_0^{std}
=0{,}5(0{,}70)+0{,}5(0{,}20)
=\boxed{45\%}.
\]

Hiệu chuẩn hóa:

\[
\hat p_1^{std}-\hat p_0^{std}
=\boxed{-10\text{ điểm phần trăm}}.
\]

Bảng đối chiếu:

| Cách so sánh | Tỷ lệ A=1 | Tỷ lệ A=0 | Chênh A=1 − A=0 |
| --- | ---: | ---: | ---: |
| Gộp theo cơ cấu thực của mỗi nhóm | 50% | 30% | **+20 pp** |
| So trong tầng nhu cầu cao | 60% | 70% | **−10 pp** |
| So trong tầng nhu cầu thấp | 10% | 20% | **−10 pp** |
| Chuẩn hóa cả hai về 50/50 | 35% | 45% | **−10 pp** |

**Cực kỳ quan trọng:** \(-10\) điểm phần trăm ở trên là **chênh lệch đã chuẩn hóa theo C được quan sát**. Nó **chỉ có thể được diễn giải như ATE** nếu giả định có đủ confounder được đo và điều chỉnh, consistency, positivity và các điều kiện nhận diện khác phù hợp. Bảng không chứng minh tính năng thực sự làm giảm chuyển đổi; có thể vẫn tồn tại **mức độ cấp bách chi tiết hơn, giá thuê, kênh hoặc nhu cầu chưa được đo** trong mỗi tầng.

### 5.4. Vì sao cần kiểm tra overlap?

Trong cả hai tầng, A=1 và A=0 đều có dữ liệu. Nhưng nếu **100% khách nhu cầu cao tự bật** và **0% khách nhu cầu thấp tự bật**, ta không có người đối chứng ở tầng cao và không có người treatment ở tầng thấp. Khi ấy **positivity/overlap bị vi phạm trong dữ liệu quan sát**, và việc mô hình dự đoán nhóm còn thiếu thực chất là **ngoại suy**.

Không nên ép một kết quả nhân quả toàn quần thể chỉ bằng cách bổ sung biến C vào hồi quy khi các nhóm thực tế không có vùng giá trị chung.

## 6. Biến nào nên điều chỉnh? Confounder, mediator, collider và biến dư thừa

Giả sử doanh nghiệp có các biến:

- **Nhu cầu thuê trước khi bật tính năng:** ứng viên confounder.
- **Nguồn quảng cáo đã thu hút người dùng trước khi phân nhóm:** có thể là confounder tùy DAG.
- **Số lượt xem sau khi nhận tính năng:** có thể là **mediator** \(A\rightarrow M\rightarrow Y\).
- **Có liên hệ hỗ trợ sau khi sử dụng và sau khi gặp lỗi chuyển đổi:** có thể là **collider**, nếu cả A và Y ảnh hưởng khả năng liên hệ.
- **Ngày hoàn tất giao dịch:** là biến hậu quả của Y, không phải confounder nền.

### 6.1. Mediator và total effect

Một DAG:

~~~text
A = Tính năng mới -> M = Xem thêm tài sản -> Y = Chuyển đổi
          \----------------------------------> Y
~~~

Nếu mục tiêu là **total effect** của phân phối tính năng lên chuyển đổi, điều chỉnh số lượt xem M **sau treatment** có thể chặn đường tác động gián tiếp qua M và đổi câu hỏi sang một loại hiệu ứng trực tiếp.

Không nói “hồi quy thêm lượt xem giúp ước lượng total effect chắc chắn chính xác hơn” nếu lượt xem là hậu quả của tính năng. Phân tích mediation cần estimand và giả định bổ sung, trong đó còn có thể có confounding mediator–outcome.

### 6.2. Collider gây bias khi điều chỉnh

Một biến S là collider nếu có hai mũi tên hội tụ, chẳng hạn:

~~~text
A = Nhận tính năng -> S = Có bản ghi hoàn tất <- Y = Chuyển đổi
~~~

Giả sử cả việc nhận tính năng và kết quả chuyển đổi đều ảnh hưởng việc có **bản ghi hoàn chỉnh**. Điều kiện hóa S=1 bằng cách chỉ phân tích các hàng hoàn tất có thể tạo liên hệ A–Y ngay cả nếu ban đầu A độc lập với Y.

**Collider bias** có thể xuất hiện khi thêm S vào hồi quy, khi lọc `WHERE S = 1`, hoặc khi chỉ xuất dữ liệu từ một bảng chỉ chứa người đã qua bước S. Không cần trực tiếp có cột S trong mô hình; **lọc dữ liệu từ trước** đã là điều kiện hóa trên S.

### 6.3. Một biến tốt cho dự báo không tự là biến tốt để điều chỉnh

Ví dụ một biến “số lần xác nhận thành công trong tuần” sẽ dự báo Y rất tốt, nhưng nếu được tính **sau treatment** hoặc là hậu quả của Y, điều chỉnh nó có thể làm sai causal estimand. Ngược lại, biến nền như khu vực có thể dự báo outcome không quá mạnh nhưng rất quan trọng nếu ảnh hưởng việc được cấp treatment và outcome.

Chọn adjustment set theo **DAG và thiết kế**, không chỉ theo feature importance, p-value hoặc correlation.

## 7. Selection bias: quần thể được phân tích có thể đã bị chọn lệch

**Selection bias** xảy ra khi cơ chế đưa một đơn vị vào tập dữ liệu hoặc vào phân tích khiến so sánh không đại diện cho quần thể/hiệu ứng cần biết. Các nguồn phổ biến:

- Chỉ quan sát **khách còn hoạt động** tại cuối kỳ, bỏ khách rời đi (*survivorship bias*).
- Chỉ đo **thời gian xử lý của yêu cầu hoàn tất**, bỏ yêu cầu chưa hoàn tất hoặc thất bại.
- Chỉ mời khảo sát những người **đã mở ứng dụng**, nên khách hiếm khi truy cập có xác suất xuất hiện thấp.
- Chỉ giữ các dòng có cả exposure và outcome đầy đủ, khi missingness có quan hệ với chính treatment/outcome.
- Chỉ xem các phiên đã nhấp một nút **sau treatment**, khiến nhóm được so sánh không còn là nhóm randomize ban đầu.

Selection bias không chỉ xảy ra vì mẫu có ít quan sát. Một mẫu lớn lấy từ cùng cơ chế lệch có thể có khoảng tin cậy **rất hẹp quanh tỷ lệ sai**.

### 7.1. Collider selection: vì sao một điều kiện lọc có thể tạo liên hệ giả?

Giả sử trong toàn quần thể, A và Y **độc lập**:

\[
A\ \perp\ Y.
\]

Nhưng trạng thái được ghi nhận S lại phụ thuộc vào **cả A lẫn Y**:

\[
A\rightarrow S\leftarrow Y.
\]

Khi chỉ phân tích S=1, thường:

\[
A\not\!\perp Y\mid S=1.
\]

Trực giác: trong một tập mà **A hoặc Y đều có thể là lý do khiến đơn vị được giữ lại**, việc biết một nguyên nhân có mặt thay đổi khả năng nguyên nhân kia có mặt. Cách lọc đã tạo liên hệ, dù không hề có tác động \(A\rightarrow Y\).

Không phải **mọi** điều kiện lọc hay mọi missingness đều tạo collider bias. Ta phải mô tả chính xác S được quyết định bởi biến nào, thời điểm nào, và đang muốn suy luận đến quần thể nào.

## 8. Ví dụ số: selection bias tạo một “tác động” −40 điểm phần trăm dù hiệu ứng thật bằng 0

*Bộ dữ liệu này độc lập hoàn toàn với ví dụ confounding ở phần 5.*

Xét một quần thể giả định **200 người dùng**, phân A=0/A=1 mỗi nhóm 100 người. Giả sử thật sự **không có tác động của A lên Y**, và mỗi nhóm đều có 50 người chuyển đổi, 50 người không chuyển đổi.

Nhưng pipeline chỉ giữ những bản ghi S=1. Cơ chế ghi nhận được quan sát như sau:

| A | Kết quả Y | Tổng người thật | Được giữ S=1 | Bị bỏ S=0 |
| --- | --- | ---: | ---: | ---: |
| 0 | Chuyển đổi | 50 | **45** | 5 |
| 0 | Không chuyển đổi | 50 | **5** | 45 |
| 1 | Chuyển đổi | 50 | **45** | 5 |
| 1 | Không chuyển đổi | 50 | **45** | 5 |

### 8.1. Quần thể thật

\[
P(Y=1\mid A=0)=\frac{50}{100}=50\%,
\]

\[
P(Y=1\mid A=1)=\frac{50}{100}=50\%.
\]

Hiệu quan sát trên **toàn quần thể** là **0 điểm phần trăm**, đúng với giả định bài tập không có tác động.

### 8.2. Dashboard chỉ có S=1

Trong A=0, log giữ 45 người thành công và 5 người thất bại:

\[
\hat p_{0,S=1}
=\frac{45}{45+5}
=\boxed{90\%}.
\]

Trong A=1, log giữ 45 thành công và 45 thất bại:

\[
\hat p_{1,S=1}
=\frac{45}{45+45}
=\boxed{50\%}.
\]

Hiệu dashboard:

\[
\hat p_{1,S=1}-\hat p_{0,S=1}
=50\%-90\%
=\boxed{-40\text{ điểm phần trăm}}.
\]

**Dashboard báo A=1 kém A=0 đến 40 điểm phần trăm**, dù trong toàn quần thể cả hai có tỷ lệ chuyển đổi 50%. Sai lệch ở đây đến từ **cơ chế chọn vào bảng**, không phải một kiểm định thống kê tính sai.

### 8.3. Vì sao đây là chọn mẫu phụ thuộc A và Y?

Tỷ lệ ghi nhận ở A=0:

- Thành công: \(45/50=90\%\).
- Thất bại: \(5/50=10\%\).

Tỷ lệ ghi nhận ở A=1:

- Thành công: \(45/50=90\%\).
- Thất bại: \(45/50=90\%\).

Việc có được ghi vào bảng hay không phụ thuộc vào **cả nhánh A và outcome Y**. Trong một trường hợp thực tế, lý do có thể là A và B sử dụng SDK khác nhau, một nhánh không gửi sự kiện thất bại, hoặc JOIN chỉ tạo hàng khi tìm thấy trạng thái cuối.

**Thu thêm 100.000 bản ghi theo cùng cơ chế thiếu** có thể làm SE của tỷ lệ log giảm, nhưng không khôi phục lại người bị bỏ sót. Cần xây mẫu số từ nguồn tạo đơn vị **độc lập với outcome**, đối soát log kết quả và kiểm tra coverage trước khi đánh giá A/B.

### 8.4. Selection bias có thể có trong cả thử nghiệm ngẫu nhiên

Giả sử A được randomize đúng lúc đầu. Sau đó chỉ **những người còn hoạt động sau treatment** được đưa vào phân tích, mà hoạt động bị ảnh hưởng bởi A và khả năng chuyển đổi. Randomization ban đầu **không bảo đảm exchangeability trong tập S=1**. Đây là một lý do phải ưu tiên phân tích theo phân bổ ban đầu (ITT) và kiểm soát mất theo dõi/outcome đo thiếu.

Không được nghĩ rằng “thử nghiệm randomize rồi nên mọi bảng con phát sinh sau treatment đều có thể so trực tiếp như hai nhóm ngẫu nhiên”.


## 9. Các dạng selection bias khác và cách nhận diện

Selection có thể xảy ra **trước khi dữ liệu đến notebook**, không chỉ tại bước `dropna()`. Nhà phân tích cần lần theo cơ chế tạo bảng từ quần thể gốc.

| Dạng chọn lọc | Ví dụ nghiệp vụ | Điều cần kiểm tra |
| --- | --- | --- |
| **Coverage bias** | Chỉ có log web, thiếu booking qua nhân viên | So tổng yêu cầu theo kênh với nguồn nghiệp vụ |
| **Nonresponse** | Khách không hài lòng ít trả lời khảo sát | Tỷ lệ phản hồi theo nhóm, thiết kế follow-up |
| **Survivorship** | Chỉ phân tích tài sản đang mở bán | Tài sản bị gỡ có kết quả trước đó ra sao? |
| **Complete-case selection** | Chỉ giữ người có đầy đủ cả A, Y và C | Missingness khác theo treatment/outcome không? |
| **Post-treatment conditioning** | Chỉ xem người dùng đã bấm “xem giá” sau phân treatment | A có ảnh hưởng khả năng vào subset đó không? |
| **Outcome truncation** | Chỉ có thời gian giải quyết của những yêu cầu đã xong | Những yêu cầu chưa xong bị kiểm duyệt ra sao? |
| **Platform migration** | SDK phiên bản cũ thiếu log trong một nhánh | Tỷ lệ thu nhận theo ngày, nhánh, thiết bị |
| **Eligibility sai** | Loại nhầm nhóm đủ điều kiện vì kiểm tra trạng thái cuối kỳ | Eligibility phải xác định ở thời điểm phù hợp |

### 9.1. Chọn mẫu có chủ đích không tự là bias

Nếu mục tiêu là **khách mới**, lọc đúng những khách mới trước treatment là hợp lệ. Selection bias xuất hiện khi **tập được phân tích không tương ứng với quần thể đích**, hoặc khi điều kiện chọn mẫu tạo liên hệ giả và nhà phân tích vẫn suy luận vượt ngoài tập ấy.

Cần nêu rõ:

- **Target population** là ai?
- Ai có cơ hội được đưa vào mẫu?
- Xác suất xuất hiện trong bảng có thay đổi theo A, Y hoặc yếu tố nền không?
- Có thể quan sát và xác minh những đơn vị **không vào mẫu** không?
- Muốn suy luận cho **mọi người đủ điều kiện** hay chỉ cho **những người đáp ứng một trạng thái cụ thể**?

Một nghiên cứu về “thời gian xử lý của các yêu cầu đã hoàn tất” có thể đúng cho chính nhóm hoàn tất, nhưng không được đổi nhãn thành “thời gian xử lý của mọi yêu cầu” nếu phần chưa hoàn tất bị loại.

### 9.2. Khi Y chưa quan sát vì chưa hoàn tất

Nếu kết quả là **thời gian đến xác nhận** và nhiều yêu cầu chưa hoàn tất vào cuối kỳ, không tự gán kết quả bằng 0 hoặc bỏ hết những yêu cầu đó rồi dùng trung bình nhóm hoàn tất như thể đo toàn cohort. Có thể cần **phân tích sống sót/survival analysis** với định nghĩa kiểm duyệt, cửa sổ và giả định censoring phù hợp.

Chọn phương pháp theo **estimand**: thời gian hoàn tất **có điều kiện đã hoàn tất** khác phân phối **thời gian đến hoàn tất của tất cả yêu cầu**.

### 9.3. Missingness MCAR, MAR và MNAR liên quan thế nào?

Gọi S=1 nếu outcome được quan sát.

- **MCAR**: Trong mô hình, việc thiếu không phụ thuộc biến đã quan sát hay chưa quan sát. Đây là giả định mạnh.
- **MAR**: Sau khi điều kiện trên các biến đã quan sát phù hợp, cơ chế thiếu không còn phụ thuộc outcome chưa thấy. Có thể cân nhắc weighting/imputation với các giả định và kiểm tra.
- **MNAR**: Việc thiếu vẫn phụ thuộc outcome chưa biết hoặc yếu tố chưa đo sau khi xét các biến quan sát; không thể tự khôi phục chỉ từ dữ liệu đã thấy.

Không kết luận “MAR đúng” chỉ vì có nhiều cột X, và không dùng trọng số như phép chữa chung cho mọi missingness. Nếu mất log phụ thuộc chính Y nhưng Y không xuất hiện ở những hàng mất, thường cần **nguồn xác minh, kiểm toán mẫu mất dữ liệu hoặc phân tích độ nhạy**.

## 10. Reverse causality: kết quả thúc đẩy exposure thay vì ngược lại

**Reverse causality** là tình huống hướng nhân quả thực tế **\(Y\rightarrow A\)**, trong khi nhà phân tích diễn giải quan hệ quan sát như **\(A\rightarrow Y\)**.

Ví dụ:

- Khách **đã quyết định hủy yêu cầu** thì liên hệ hỗ trợ nhiều lần. Quan sát thấy liên hệ hỗ trợ đi kèm tỷ lệ hủy cao **không chứng minh hỗ trợ làm tăng hủy**.
- Người dùng **đã có ý định thuê mạnh** mới tự bật gợi ý hoặc mở thêm nhiều tin. Hoạt động sử dụng có thể là **kết quả của nhu cầu/ý định** chứ không đơn thuần là nguyên nhân của chuyển đổi.
- Nhà cung cấp **đã nhận tín hiệu sắp giảm doanh số** mới tăng chiết khấu. Quan hệ giữa chiết khấu và doanh số thấp không có nghĩa chiết khấu gây giảm doanh số.

Một sơ đồ tối giản:

~~~text
Giả thuyết sai:  A = Liên hệ hỗ trợ -> Y = Hủy giao dịch

Giả thuyết thay thế:
Y = Có vấn đề/hủy giao dịch -> A = Liên hệ hỗ trợ
~~~

**Khó khăn:** Trong nhiều hệ thống, “hủy” còn là một chuỗi giai đoạn — ý định hủy, phát sinh lỗi, gửi yêu cầu hủy, trạng thái hủy thành công. Nếu định nghĩa Y chỉ là timestamp hủy chính thức, một vấn đề đã có **trước đó** vẫn có thể thúc đẩy A trước khi Y được ghi nhận. Chỉ kiểm tra `support_contact_at < cancelled_at` không tự chứng minh A gây ra hủy.

### 10.1. Temporal ordering là điều kiện cần cho hướng tác động đang xét, nhưng chưa đủ

Với một can thiệp A nhắm tạo ra Y sau đó, cần xác minh A xảy ra **trước Y** trong định nghĩa chính xác. Nếu Y đã xảy ra trước A thì A không thể là nguyên nhân của **sự kiện Y trước đó**.

Tuy nhiên, “A xảy ra trước Y” **không bảo đảm** causal effect A→Y, vì còn có thể:

- Một biến nền U thúc đẩy A và Y.
- A xuất hiện sau **dấu hiệu sớm của Y** (ví dụ nhu cầu đã hình thành) nhưng trước kết quả ghi nhận.
- Có shock theo thời gian tác động tới cả A và Y.
- Người dùng tự chọn thời điểm A theo diễn biến không đo được.
- Một hành động của người khác cùng mạng lưới ảnh hưởng cả hai.

Do đó, thứ tự thời gian **giúp loại một số hướng nhân quả bất khả thi**, không thay thế thiết kế nhận diện.

### 10.2. Feedback và reverse causality trong panel

Quan hệ có thể tạo vòng phản hồi **qua thời gian**:

~~~text
Y_(t-1): Khách thiếu chuyển đổi
           |
           v
A_t: Nhân viên tăng hỗ trợ
           |
           v
Y_(t+1): Chuyển đổi tương lai
           |
           v
A_(t+2): Chính sách hỗ trợ kỳ tiếp theo
~~~

Một người có kết quả kém ở kỳ trước được can thiệp nhiều ở kỳ sau. Khi so mức hỗ trợ A_t với Y_(t+1), có thể vừa có tác động thật A_t→Y_(t+1), vừa có **treatment assignment do kết quả lịch sử** và các yếu tố động. Hồi quy không xét lịch sử có thể tạo bias.

Nếu một yếu tố biến thiên theo thời gian vừa dự báo treatment kỳ sau vừa chịu ảnh hưởng treatment kỳ trước, **điều chỉnh hồi quy thông thường** có thể không nhận diện total effect mong muốn. Có thể cần mô hình nhân quả theo thời gian (như marginal structural models) với assumptions cụ thể, hoặc thiết kế thử nghiệm phù hợp.

### 10.3. Lagged variables và Granger causality chưa là causal identification

Đưa \(A_{t-1}\) vào mô hình dự báo \(Y_t\) có thể giảm một dạng đảo chiều tức thời. Nhưng các xu hướng, nguyên nhân chung thay đổi theo kỳ, phản hồi và self-selection vẫn có thể làm hệ số lệch.

**Granger causality** kiểm tra liệu quá khứ A có cải thiện dự báo Y ngoài lịch sử đã đưa vào mô hình hay không trong cấu trúc đã chọn. Nó **không tự chứng minh tác động can thiệp** của A, nhất là khi còn nguyên nhân chung chưa đo.

## 11. So sánh ba cơ chế: cùng một correlation, ba lời giải thích khác nhau

| Đặc tính | Confounding | Selection bias | Reverse causality |
| --- | --- | --- | --- |
| DAG cốt lõi | \(A\leftarrow C\rightarrow Y\) | \(A\rightarrow S\leftarrow Y\), điều kiện hóa S hoặc chọn mẫu khác cơ chế | \(Y\rightarrow A\) |
| Nguồn sai | Nguyên nhân chung tạo khác biệt trước treatment | Cơ chế quan sát/lọc làm mẫu không phù hợp hoặc mở collider | Hướng ảnh hưởng bị suy ngược |
| Ví dụ | Nhu cầu cao làm tăng sử dụng gợi ý và chuyển đổi | Log bỏ nhiều thất bại ở A=0 | Khách sắp hủy mới gọi hỗ trợ |
| Dấu hiệu | Nhóm khác mạnh về biến nền; kết quả theo tầng khác gộp | Coverage, missingness khác theo A/Y; subset hậu treatment | Timestamp, lịch sử kết quả, điều kiện triển khai ngược |
| Có thể xuất hiện trong RCT? | Randomization hợp lệ giảm confounding **ở phân bổ ban đầu** | **Có**, khi phân tích chỉ completers hoặc mất outcome khác nhánh | Treatment randomize không bị Y tương lai gây ra, nhưng adoption hậu randomize có thể có |
| Có sửa chỉ bằng thêm mẫu? | Không | Không | Không |
| Hướng khắc phục | Thiết kế randomization; điều chỉnh confounder trước treatment nếu đủ giả định | Sửa coverage/selection, phân tích theo thiết kế, weighting/bounds khi hợp lệ | Khóa thứ tự thời gian, randomization, thiết kế panel/quasi phù hợp |
| Giới hạn | Có thể còn U chưa đo | Người bị chọn ra có thể không quan sát được Y | Trình tự trước/sau chưa loại U và feedback |

**Ba cơ chế không loại trừ nhau.** Ví dụ người dùng nhu cầu cao tự bật gợi ý (confounding), pipeline chỉ giữ phiên có tracking hoàn chỉnh (selection), và người đã có quyết định thuê mới xem nhiều hơn (reverse causality). Một hệ số có thể mang **cả ba sai lệch**.

## 12. Biến nền, mediator và dữ liệu hậu treatment: xác định thời điểm trước khi điều chỉnh

Một quy tắc thực hành an toàn là lập bảng thời gian của mọi biến dự kiến dùng:

| Biến | Thời điểm phát sinh | Có phù hợp làm biến nền điều chỉnh? |
| --- | --- | --- |
| Quốc gia/khu vực lúc đăng ký | Trước treatment | Có thể, tùy DAG |
| Nhu cầu thuê tự khai trước khi nhận tính năng | Trước treatment | Ứng viên confounder |
| Lịch sử giao dịch hoàn tất trước treatment | Trước treatment | Có thể, nếu không gây collider qua cơ chế chọn mẫu |
| Số lần xem tin sau treatment | Sau treatment | Có thể là mediator; **không tự điều chỉnh cho total effect** |
| Số lần liên hệ hỗ trợ sau khi khách gặp lỗi | Sau treatment/outcome một phần | Có thể là hậu quả hoặc collider |
| Trạng thái “đã hoàn tất” tại cuối kỳ | Sau treatment | Lọc theo trạng thái có thể tạo selection bias |
| Người được giữ lại sau 30 ngày | Sau treatment | Có thể chịu ảnh hưởng treatment và outcome |
| Điểm churn được tính từ log cuối kỳ | Sau kết quả | Có nguy cơ leakage và post-treatment bias |

Không có quy tắc “biến sau treatment luôn cấm trong mọi bài toán nhân quả”: các estimand như **controlled direct effect**, mediation hoặc chính sách động có thể yêu cầu mô hình hóa biến sau treatment. Nhưng cần **định nghĩa câu hỏi và assumptions riêng**, không dùng cách “kiểm soát hết” cho total effect.

### 12.1. Đối chiếu DAG và kiểm tra d-separation

Khi có DAG đã được thảo luận với chuyên gia nghiệp vụ:

1. Liệt kê các đường **backdoor** từ A tới Y.
2. Chọn một tập covariate có thể **chặn các đường backdoor liên quan** mà không mở collider hoặc điều chỉnh sai biến hậu treatment.
3. Kiểm tra tập biến đó có được ghi trước treatment và có đủ dữ liệu/overlap không.
4. Nêu những đường qua \(U\) chưa đo không thể đóng bằng dữ liệu hiện có.

**D-separation** cho phép suy luận về các độc lập có điều kiện mà DAG hàm ý, nhưng việc kiểm tra một số độc lập quan sát **không chứng minh toàn bộ DAG là đúng**; nhiều DAG có thể tạo cùng các quan hệ độc lập quan sát được.

## 13. Ước lượng có điều chỉnh: standardization, outcome model và propensity weighting

Giả sử confounding được mô tả bởi covariate **trước treatment** \(C\). Nếu exchangeability có điều kiện, consistency và positivity phù hợp, một biểu thức nhận diện ATE là:

\[
E[Y(a)]=
\sum_c E[Y\mid A=a,C=c]\,P(C=c),
\]

đối với C rời rạc. Với C liên tục, dùng tích phân tương ứng.

Hiệu ATE:

\[
\boxed{
\mathrm{ATE}
=\sum_c
\left\{
E[Y\mid A=1,C=c]
-
E[Y\mid A=0,C=c]
\right\}P(C=c).
}
\]

Đây là công thức **g-formula/standardization**. Điểm then chốt là **dùng cùng phân phối C của quần thể đích** khi tính cả hai tình huống A=1 và A=0.

### 13.1. Outcome regression / g-computation

Bước thực hành:

1. Xây một mô hình \(m(a,c)=E[Y\mid A=a,C=c]\) trên dữ liệu.
2. Tạo bản sao mỗi người **giữ nguyên C**, nhưng đặt giả định A=1 và A=0.
3. Tính hai dự đoán \(m(1,C_i)\), \(m(0,C_i)\) và lấy trung bình chênh lệch trên quần thể đích.
4. Ước lượng SE/CI bằng phương pháp phù hợp thiết kế, như bootstrap theo đơn vị độc lập nếu hợp lệ.

**Ưu điểm:** Có thể tích hợp nhiều biến nền và tương tác. **Rủi ro:** Dạng hàm sai, ngoại suy khi thiếu overlap, covariate hậu treatment và confounding chưa đo. Một kết quả có vẻ rất chính xác vẫn có thể bias nếu \(m(a,c)\) hoặc giả định nhận diện sai.

### 13.2. Propensity score và inverse probability weighting (IPW)

**Propensity score** là xác suất nhận A=1 dựa trên biến nền trước treatment:

\[
e(C)=P(A=1\mid C).
\]

Với binary treatment, trọng số IPW cơ bản:

\[
w_i=
\begin{cases}
1/e(C_i),& A_i=1,\\
1/[1-e(C_i)],& A_i=0.
\end{cases}
\]

Trong một quần thể giả định đủ điều kiện, IPW tạo dữ liệu giả định được cân bằng về các biến C đã quan sát. Nhưng:

- \(e(C)\) gần 0 hoặc 1 gây **trọng số rất lớn** và variance cao.
- Cần kiểm tra **overlap và balance sau weighting**, không chỉ dự báo tốt treatment.
- Không đưa mediator, collider hoặc biến biết sau treatment vào mô hình propensity tùy tiện.
- Trọng số không sửa **U chưa đo**, lỗi exposure, data leakage hoặc thiếu coverage.
- Cắt/cap trọng số có thể giảm variance nhưng đổi bias và có thể đổi estimand; phải báo quy tắc.
- Cỡ mẫu hiệu dụng theo trọng số có thể nhỏ hơn số người thật đáng kể.

**Ví dụ chính phần 5:** Propensity được tính từ chính bảng:

\[
e(C=\text{cao})=\frac{80}{80+20}=0{,}8,
\]

\[
e(C=\text{thấp})=\frac{20}{20+80}=0{,}2.
\]

Trọng số:

| Tầng | Nhóm | Số người | Weight mỗi người | Số người theo trọng số |
| --- | --- | ---: | ---: | ---: |
| Cao | A=1 | 80 | 1/0,8 = 1,25 | 100 |
| Cao | A=0 | 20 | 1/0,2 = 5 | 100 |
| Thấp | A=1 | 20 | 1/0,2 = 5 | 100 |
| Thấp | A=0 | 80 | 1/0,8 = 1,25 | 100 |

Tỷ lệ weighted của A=1:

\[
\frac{48(1{,}25)+2(5)}
{80(1{,}25)+20(5)}
=\frac{60+10}{100+100}
=\boxed{35\%}.
\]

Tỷ lệ weighted của A=0:

\[
\frac{14(5)+16(1{,}25)}
{20(5)+80(1{,}25)}
=\frac{70+20}{100+100}
=\boxed{45\%}.
\]

Hiệu weighted \(\boxed{-10\text{ điểm phần trăm}}\), trùng kết quả standardization trong dữ liệu minh họa. **Sự trùng khớp không chứng minh causal identification**; cả hai phương pháp dựa trên cùng C và các giả định nhận diện.

### 13.3. Doubly robust không có nghĩa “chống được mọi sai lệch”

Các phương pháp như **AIPW** hoặc một số estimator doubly robust có thể nhất quán nếu **ít nhất một trong hai mô hình nuisance** (outcome hoặc propensity) được chỉ định đúng **dưới những điều kiện nhận diện và tính đều đặn phù hợp**. Nhưng chúng:

- Không xóa U chưa đo.
- Không tự xử lý positivity violation.
- Không khôi phục outcome bị mất theo MNAR nếu không thêm giả định.
- Không bảo đảm inference đúng khi một mô hình linh hoạt được overfit mà thiếu kiểm soát.
- Vẫn cần định nghĩa estimand và đơn vị lấy mẫu.

Cross-fitting, kiểm tra overlap và ước lượng variance đúng thiết kế có thể cần thiết khi dùng mô hình học máy cho nuisance, nhưng không thay thế kiến thức nghiệp vụ.


## 14. Selection bias: xử lý từ nguồn, thiết kế và phân tích độ nhạy

Nếu dữ liệu bị chọn theo trạng thái S, câu hỏi không chỉ là **có khác biệt thống kê không** mà là **những ai vắng mặt khỏi dữ liệu, vì sao và cần suy luận cho ai**.

### 14.1. Ưu tiên khôi phục khung quần thể

Trong ví dụ phần 8, nguồn reference có 100 người ở mỗi nhánh, trong khi bảng phân tích chỉ có 50 người A=0 và 90 người A=1. Bước đầu nên:

1. Lấy danh sách **đơn vị đủ điều kiện** từ nguồn tạo user/request, không từ bảng outcome.
2. Đối soát `user_id` / `request_id` với bảng sự kiện.
3. Phân biệt **chưa biết Y** và **Y=0 đã xác minh**.
4. Đếm số lượng thiếu theo A, biến nền, ngày, thiết bị, trạng thái và lý do.
5. Xác minh một mẫu đơn vị bị thiếu bằng nguồn độc lập nếu được phép.
6. Sửa tracking/pipeline nếu lỗi đến từ thu nhận, JOIN, filter hoặc cửa sổ quan sát.

Nếu có thể sửa được nguồn, hãy **tính lại estimand trên cohort đúng** trước khi áp dụng kỹ thuật thống kê phức tạp.

### 14.2. Bounds khi có mẫu số nguồn nhưng còn thiếu outcome

Giả sử biết **chính xác 100 người đủ điều kiện mỗi nhánh**, nhưng chỉ biết kết quả của những người S=1 trong bảng phân tích:

- A=0: **45 thành công đã biết**, **5 thất bại đã biết**, **50 outcome chưa biết**.
- A=1: **45 thành công đã biết**, **45 thất bại đã biết**, **10 outcome chưa biết**.

Nếu không giả định điều gì về Y ở người thiếu:

\[
P(Y=1\mid A=0)\in
\left[\frac{45}{100},\frac{45+50}{100}\right]
=\boxed{[45\%,95\%]}.
\]

\[
P(Y=1\mid A=1)\in
\left[\frac{45}{100},\frac{45+10}{100}\right]
=\boxed{[45\%,55\%]}.
\]

Hiệu **quan sát theo nhánh trong toàn cohort**, nếu chưa biết outcome thiếu, có thể nằm trong:

\[
[45\%-95\%;\,55\%-45\%]
=\boxed{[-50,+10]\text{ điểm phần trăm}}.
\]

Đây là **bounds logic** từ thông tin sẵn có, **không phải confidence interval 95%** và **chưa phải bounds cho tác động nhân quả** khi còn confounding. Ví dụ giả định “không có tác động, cả hai nhóm thật có 50%” hoàn toàn nằm trong khoảng này.

Nếu kết luận triển khai thay đổi từ âm sang dương trong bounds, dữ liệu hiện tại **không đủ để khẳng định chiều**. Kiểm toán một phần người thiếu có thể thu hẹp bounds khi thiết kế xác minh đáng tin.

### 14.3. Selection weights khi nào có thể dùng?

Nếu xác suất được quan sát \(P(S=1\mid A,C)\) có thể **ước lượng phù hợp từ một nguồn bao phủ cả S=0**, và outcome thiếu là **có thể bỏ qua có điều kiện** trên các biến A,C cùng các giả định cần thiết, có thể cân nhắc **inverse probability of observation/selection weighting**.

Nhưng:

- Không thể tính xác suất được chọn cho **người không hề xuất hiện trong bất kỳ nguồn nào** nếu không có khung dữ liệu khác.
- Nếu cơ chế chọn phụ thuộc trực tiếp **vào Y chưa quan sát**, weights chỉ dựa trên A,C có thể vẫn bias.
- Mức xác suất được chọn gần 0 khiến trọng số rất lớn và inference không ổn định.
- Các giả định MAR/positivity và cấu trúc cụm, thiết kế nguồn phải được công bố.
- Nếu thiếu do **sự kiện không bao giờ được sinh** cho người thất bại, mô hình từ log còn lại không tự “khôi phục” được trạng thái thất bại chưa ghi.

Khi missingness không thể nhận diện đầy đủ, dùng **kịch bản độ nhạy và kiểm toán** thay cho tuyên bố “đã khử hoàn toàn selection bias”.

## 15. Reverse causality: thiết kế phương pháp để kiểm tra hướng tác động

Phân tích causal cần ưu tiên thiết kế trước khi nâng độ phức tạp mô hình.

### 15.1. Randomization khi có thể

Nếu muốn biết **gợi ý mới có làm tăng xác suất tạo yêu cầu** hay không, thử nghiệm A/B phân bổ gợi ý theo user_id **trước khi outcome xảy ra** thường cung cấp bằng chứng nhân quả mạnh hơn so sánh người **tự chọn dùng gợi ý**.

Trong thử nghiệm, nên:

- Chốt eligibility và phân bổ **trước** khi đo outcome.
- Dùng **đơn vị ngẫu nhiên hóa nhất quán** và theo dõi phân bổ ban đầu.
- Báo **ITT** trước khi suy từ những người thực tế tương tác với tính năng.
- Đối soát outcome giữa nhánh và kiểm tra sample ratio mismatch.
- Theo dõi interference, thay đổi hành vi, adoption và mất dữ liệu.
- Định nghĩa KPI, ngưỡng tối thiểu có ý nghĩa kinh doanh và thời điểm dừng trước.

Nếu thay ITT bằng so sánh người **thật sự sử dụng** trong A/B, tính ngẫu nhiên có thể bị phá vì adoption phụ thuộc nhu cầu. Khi cần hiệu ứng sử dụng, phải định nghĩa estimand và giả định/thiết kế cho noncompliance riêng.

### 15.2. Quan sát dọc và lag theo thời gian

Nếu chưa thử nghiệm được, có thể:

1. Dựng timeline event thực tế: thời điểm đủ điều kiện, treatment, dấu hiệu sớm của kết quả, outcome.
2. Chỉ đưa biến nền được xác định **trước treatment** vào tập adjustment cho total effect, theo DAG.
3. Kiểm tra **lịch sử outcome trước A**; nhiều người được chọn điều trị vì kết quả kỳ trước kém.
4. Phân tích đơn vị theo panel và suy nghĩ về các cú sốc đồng thời, mùa vụ, cơ cấu khách.
5. Tránh coi một hệ số lag hoặc fixed effects là nhận diện nhân quả **mặc định**.
6. Đặt các giả thuyết thay thế: confounding, feedback, reverse direction và chọn mẫu.

Một quan hệ A xảy ra trước Y là điều kiện hợp lý cho diễn giải A gây Y, nhưng **không đủ** nếu sự chọn A theo dự báo hoặc dấu hiệu sớm của Y chưa đo.

### 15.3. Quasi-experiment chỉ hợp lệ khi assumptions được biện minh

| Thiết kế | Cơ hội nhận diện | Giả định/rủi ro cốt lõi |
| --- | --- | --- |
| **Difference-in-Differences (DiD)** | So thay đổi kết quả theo thời gian giữa nhóm tiếp xúc và đối chứng | **Parallel trends** trong kết quả phản thực, không có cú sốc khác biệt đồng thời hoặc anticipation không được xử lý |
| **Regression Discontinuity (RD)** | Đánh giá chênh gần ngưỡng gán treatment | Tính liên tục phù hợp gần ngưỡng, không thao túng running variable và giới hạn tác động **cục bộ** |
| **Instrumental Variables (IV)** | Dùng biến công cụ tạo biến thiên treatment gần ngoại sinh | Relevance, exclusion, independence; với một số estimand cần monotonicity |
| **Random rollout / encouragement** | Tạo biến thiên gán treatment ngay cả khi adoption không hoàn toàn | Assignment hợp lệ, không interference đáng kể và estimand ITT/IV được phân biệt |
| **Panel fixed effects** | Loại một số yếu tố không đổi theo thời gian ở đơn vị | Không sửa confounder **thay đổi theo thời gian**, feedback hoặc measurement error |
| **Interrupted time series** | Xem thay đổi tại thời điểm can thiệp | Cần xử lý trend/seasonality, autocorrelation, shock và yếu tố đồng thời |

**Không chọn phương pháp theo tên “cao cấp” nhất.** Một thiết kế DiD với xu hướng song song không đáng tin có thể gây hiểu lầm hơn một mô tả thận trọng. Một biến IV không thỏa exclusion restriction không phải công cụ nhận diện chỉ vì có tương quan mạnh với A.

### 15.4. Negative controls và falsification

Khi có cơ sở DAG, có thể tìm một **outcome trước treatment** mà A không thể gây ra, hoặc một biến exposure giả định không có đường tác động để kiểm tra dấu hiệu selection/confounding. Một “tác động” xuất hiện trước treatment là cảnh báo cần điều tra.

Tuy nhiên, **kiểm tra âm không có ý nghĩa thống kê** không tự chứng minh không còn confounding; phải giải thích khả năng phát hiện, cơ chế đo và cấu trúc dữ liệu.

## 16. Python: tái tạo confounding, standardization và selection bias

Đoạn dưới dùng **Python 3 và pandas**; bảng chỉ chứa dữ liệu tổng hợp **giả định**, không kết nối nguồn ngoài. Nó tính ba loại chênh lệch của phần 5 (gộp, theo tầng, chuẩn hóa), IPW minh họa, rồi đối chiếu selection bias của phần 8.

~~~python
import pandas as pd

# Ví dụ confounding: một dòng là một tổ hợp C × A,
# n là số người, y là số người chuyển đổi trong nhóm.
cells = pd.DataFrame({
    "need": ["high", "high", "low", "low"],
    "A": [1, 0, 1, 0],
    "n": [80, 20, 20, 80],
    "y": [48, 14, 2, 16],
})

assert (cells["y"] <= cells["n"]).all()
assert cells[["need", "A"]].duplicated().sum() == 0

cells["rate"] = cells["y"] / cells["n"]

# Chênh lệch gộp, mỗi người được đếm một lần.
pooled = cells.groupby("A")[["y", "n"]].sum()
pooled_rate = pooled["y"] / pooled["n"]
pooled_diff = float(pooled_rate.loc[1] - pooled_rate.loc[0])

# Mỗi tầng cần có A=0 và A=1.
stratum = cells.pivot(
    index="need", columns="A", values="rate"
)
within = stratum[1] - stratum[0]

# Cơ cấu quần thể tổng, trước khi chia theo A:
stratum_n = cells.groupby("need")["n"].sum()
target_weights = stratum_n / stratum_n.sum()

std_1 = float((stratum[1] * target_weights).sum())
std_0 = float((stratum[0] * target_weights).sum())
std_diff = std_1 - std_0

# Propensity trong mỗi tầng, suy ra từ n trong bảng.
treated_n = cells.loc[cells["A"].eq(1)].set_index("need")["n"]
propensity = treated_n / stratum_n

cells["e"] = cells["need"].map(propensity)
cells["ipw"] = cells.apply(
    lambda row: (
        1 / row["e"]
        if row["A"] == 1
        else 1 / (1 - row["e"])
    ),
    axis=1,
)

# Tổng thành công và tổng người sau weighting
cells["weighted_y"] = cells["y"] * cells["ipw"]
cells["weighted_n"] = cells["n"] * cells["ipw"]

weighted = cells.groupby("A")[["weighted_y", "weighted_n"]].sum()
weighted_rate = weighted["weighted_y"] / weighted["weighted_n"]
ipw_diff = float(weighted_rate.loc[1] - weighted_rate.loc[0])

print("Pooled rate:", pooled_rate.to_dict())
print("Pooled difference:", round(pooled_diff, 4))
print("Within-stratum:", within.to_dict())
print("Standardized rates:", std_1, std_0)
print("Standardized difference:", round(std_diff, 4))
print("IPW difference:", round(ipw_diff, 4))

assert abs(pooled_diff - 0.20) < 1e-12
assert all(abs(within + 0.10) < 1e-12)
assert abs(std_1 - 0.35) < 1e-12
assert abs(std_0 - 0.45) < 1e-12
assert abs(std_diff + 0.10) < 1e-12
assert abs(ipw_diff + 0.10) < 1e-12

# Ví dụ selection: A và Y cùng ảnh hưởng khả năng S=1.
selection = pd.DataFrame({
    "A": [0, 0, 1, 1],
    "Y": [1, 0, 1, 0],
    "population_n": [50, 50, 50, 50],
    "included_n": [45, 5, 45, 45],
})

selection["population_y"] = (
    selection["population_n"] * selection["Y"]
)
selection["included_y"] = (
    selection["included_n"] * selection["Y"]
)

true_counts = selection.groupby("A")[["population_y", "population_n"]].sum()
seen_counts = selection.groupby("A")[["included_y", "included_n"]].sum()

true_rate = true_counts["population_y"] / true_counts["population_n"]
seen_rate = seen_counts["included_y"] / seen_counts["included_n"]

print("True cohort rate:", true_rate.to_dict())
print("Included-only rate:", seen_rate.to_dict())

assert abs(true_rate.loc[1] - true_rate.loc[0]) < 1e-12
assert abs(seen_rate.loc[0] - 0.90) < 1e-12
assert abs(seen_rate.loc[1] - 0.50) < 1e-12
assert abs(seen_rate.loc[1] - seen_rate.loc[0] + 0.40) < 1e-12
~~~

### 16.1. Cách đọc mã mà không suy quá kết quả

- Kết quả **+0,20** là **chênh tỷ lệ gộp quan sát**.
- Kết quả **−0,10** trong mỗi tầng, standardization và IPW là **chênh lệch sau điều chỉnh C đã có**.
- Việc chúng khớp trong bảng đơn giản không tạo bằng chứng rằng không có U chưa đo.
- Ví dụ selection có **0,50 trong mỗi nhánh của quần thể**, nhưng bảng chỉ những hàng được giữ tạo chênh **−0,40**.
- Đây là **bảng tổng hợp**; không giả lập phân bổ ngẫu nhiên, không ước lượng p-value hay confidence interval của hiệu ứng nhân quả.

Trong dữ liệu thật, xây dữ liệu **đúng một dòng mỗi đơn vị estimand**, kiểm tra overlap, missingness, phân bổ ngẫu nhiên (nếu có), trọng số, số đơn vị độc lập và các giả định trước khi suy luận. Một `assert` đúng phép toán **không kiểm tra được tính đúng của DAG**.

### 16.2. Cảnh báo khi dùng pandas để chuẩn hóa

Nếu tầng có ít quan sát hoặc một mức treatment **không xuất hiện**, một phép `pivot` có thể tạo giá trị thiếu. Không lấp thiếu bằng 0: đó là dấu hiệu **thiếu overlap hoặc dữ liệu**, không phải tỷ lệ thật bằng 0. Cần phát hiện/ghi phạm vi không thể so sánh và xác định lại target population hoặc thiết kế thu thập.

Nếu nhân một bảng người dùng với bảng event không khử lặp đúng, mỗi người có thể xuất hiện nhiều lần. Khi ấy IPW theo event chưa chắc ước lượng ATE trên người dùng. Cần quyết định grain trước khi chọn mô hình.


## 17. R: kiểm chứng số học cho confounding và selection

R có thể thực hiện phép phân tầng, chuẩn hóa và IPW từ bảng tổng hợp. Ví dụ này **tự chứa**, dùng base R, không yêu cầu package hay nguồn dữ liệu khác.

~~~r
# Bốn ô độc lập của ví dụ confounding.
cells <- data.frame(
  need = c("high", "high", "low", "low"),
  A = c(1L, 0L, 1L, 0L),
  n = c(80L, 20L, 20L, 80L),
  successes = c(48L, 14L, 2L, 16L)
)

stopifnot(
  all(cells$successes <= cells$n),
  nrow(unique(cells[c("need", "A")])) == 4L
)

cells$rate <- cells$successes / cells$n

# Tổng success và n theo từng nhánh A.
pooled <- aggregate(
  cbind(successes, n) ~ A,
  data = cells,
  FUN = sum
)
pooled$rate <- pooled$successes / pooled$n

p1 <- pooled$rate[pooled$A == 1L]
p0 <- pooled$rate[pooled$A == 0L]
pooled_diff <- p1 - p0

# Chênh lệch theo từng tầng C.
high_1 <- subset(cells, need == "high" & A == 1L)$rate
high_0 <- subset(cells, need == "high" & A == 0L)$rate
low_1 <- subset(cells, need == "low" & A == 1L)$rate
low_0 <- subset(cells, need == "low" & A == 0L)$rate

within_high <- high_1 - high_0
within_low <- low_1 - low_0

# Chuẩn hóa về cơ cấu C của toàn bộ quần thể.
target <- aggregate(n ~ need, data = cells, FUN = sum)
target$weight <- target$n / sum(target$n)

std_1 <- sum(
  target$weight * c(
    high_1, low_1
  )
)  # target$need mặc định được sắp chữ cái: high, low
std_0 <- sum(
  target$weight * c(
    high_0, low_0
  )
)
std_diff <- std_1 - std_0

# Propensity từ số lượng ở từng tầng.
treated <- aggregate(
  n ~ need, data = subset(cells, A == 1L),
  FUN = sum
)
treated$total <- target$n[match(treated$need, target$need)]
propensity <- setNames(
  treated$n / treated$total, treated$need
)

cells$e <- unname(propensity[cells$need])
cells$ipw <- ifelse(
  cells$A == 1L,
  1 / cells$e,
  1 / (1 - cells$e)
)
cells$weighted_success <- cells$successes * cells$ipw
cells$weighted_n <- cells$n * cells$ipw

weighted <- aggregate(
  cbind(weighted_success, weighted_n) ~ A,
  data = cells, FUN = sum
)
weighted$rate <- weighted$weighted_success / weighted$weighted_n

weighted_diff <- (
  weighted$rate[weighted$A == 1L]
  - weighted$rate[weighted$A == 0L]
)

print(list(
  pooled_rate = pooled,
  pooled_diff = pooled_diff,
  within_high = within_high,
  within_low = within_low,
  standardized_1 = std_1,
  standardized_0 = std_0,
  standardized_diff = std_diff,
  weighted_diff = weighted_diff
))

stopifnot(
  abs(pooled_diff - 0.20) < 1e-12,
  abs(within_high + 0.10) < 1e-12,
  abs(within_low + 0.10) < 1e-12,
  abs(std_1 - 0.35) < 1e-12,
  abs(std_0 - 0.45) < 1e-12,
  abs(std_diff + 0.10) < 1e-12,
  abs(weighted_diff + 0.10) < 1e-12
)

# Dữ liệu khác: selection bias, hai nhánh thực có 50%.
selection <- data.frame(
  A = c(0L, 0L, 1L, 1L),
  Y = c(1L, 0L, 1L, 0L),
  population_n = c(50L, 50L, 50L, 50L),
  included_n = c(45L, 5L, 45L, 45L)
)
selection$population_success <- (
  selection$population_n * selection$Y
)
selection$included_success <- (
  selection$included_n * selection$Y
)

sums <- aggregate(
  cbind(
    population_n, population_success,
    included_n, included_success
  ) ~ A,
  data = selection, FUN = sum
)
sums$true_rate <- sums$population_success / sums$population_n
sums$seen_rate <- sums$included_success / sums$included_n

print(sums)

stopifnot(
  all(abs(sums$true_rate - 0.50) < 1e-12),
  abs(sums$seen_rate[sums$A == 0L] - 0.90) < 1e-12,
  abs(sums$seen_rate[sums$A == 1L] - 0.50) < 1e-12
)
~~~

### 17.1. Kiểm tra thứ tự hàng trong tính toán

Đoạn chuẩn hóa dùng `target$weight` và thứ tự `c(high_1, low_1)`. Base R thường sắp tầng theo tên nên ví dụ có thứ tự high, low. Trong dữ liệu dự án, **không được dựa vào thứ tự hàng tình cờ**. Hãy dùng `match()` theo tên tầng như cách code đã dùng khi tính propensity, và kiểm tra trọng số cộng bằng 1.

Để rõ ràng hơn, có thể kiểm tra:

~~~r
stopifnot(
  identical(as.character(target$need), c("high", "low")),
  abs(sum(target$weight) - 1) < 1e-12,
  all(propensity > 0 & propensity < 1)
)
~~~

Nếu xuất hiện thêm một tầng C hoặc thay chính tả tên nhóm, phải **căn theo key** thay vì nối vector theo vị trí. Những lỗi cỡ mẫu/trọng số này có thể tạo con số khác mà không phát sinh lỗi cú pháp.

### 17.2. Giới hạn của mã ví dụ

Các bộ số cho sẵn ở cấp tổng hợp không chứa **thứ tự thời gian, ID cá nhân, cơ chế tự chọn A hoặc U chưa đo**. Chúng cho phép minh họa **phép tính và rủi ro của so sánh gộp**, không phải kiểm định exchangeability hoặc tái tạo một thử nghiệm ngẫu nhiên.

Trong dự án thật, phải làm data QA trên nguồn, chọn grain, thiết kế một quy trình xây covariate trước treatment và kiểm tra **số người/cụm độc lập** để suy luận phương sai. Có thể cần bootstrap theo người hoặc cụm, matching/weighting có định nghĩa estimand và uncertainty phù hợp.

## 18. Một quy trình chẩn đoán trước khi đưa ra kết luận nhân quả

Một cuộc phân tích cần bắt đầu từ **cơ chế tạo dữ liệu và quyết định** trước khi gọi hàm hồi quy.

### Bước 1 — Nêu intervention và kết quả phản thực

Thay câu “người dùng xem nhiều có chuyển đổi tốt hơn?” bằng:

> “Nếu chủ động phân bổ tính năng gợi ý cho toàn bộ người dùng mới đủ điều kiện trong tuần đầu, tỷ lệ tạo yêu cầu hợp lệ trong 7 ngày sẽ thay đổi bao nhiêu so với không phân bổ?”

Ghi rõ **treatment version, đơn vị, thời điểm phân bổ, outcome, horizon, quần thể và estimand (ATE/ATT/ITT)**.

### Bước 2 — Khóa timeline

Lập thứ tự:

~~~text
T_-1: Biến nền / nhu cầu / lịch sử trước treatment
T_0 : Phân bổ hoặc người dùng bắt đầu dùng A
T_1 : Hoạt động trung gian M sau treatment
T_2 : Outcome Y trong cửa sổ đo
T_3 : Trạng thái giữ lại S / đo follow-up (nếu có)
~~~

Xem biến nào được tạo **sau Y**; biến nào tạo hậu quả từ A; cơ chế log có thực sự lưu thời điểm event hay chỉ thời gian ingestion.

### Bước 3 — Vẽ các DAG khả dĩ

Cùng chuyên gia sản phẩm và dữ liệu phác ít nhất các giả thuyết:

- **A→Y** là đường tác động đang hỏi.
- **C→A, C→Y** là confounding.
- **A→M→Y** là mediation.
- **A→S←Y** là selection/collider.
- **Y sớm→A muộn** là reverse direction hoặc feedback.

Ghi mũi tên có bằng chứng và mũi tên còn giả định; không tuyên bố một DAG duy nhất là chân lý chỉ từ correlation.

### Bước 4 — Đánh giá có điều kiện nhận diện không

- Có **randomization** ở cấp phù hợp không?
- Có confounder quan trọng chưa đo không?
- Các mức treatment có **overlap** trong mọi tầng cần suy luận không?
- Có interference qua người dùng/nhà cung cấp hoặc thay đổi giữa kỳ không?
- Outcome có đủ thời gian quan sát và giống nhau giữa các nhánh không?
- Có bị **lọc theo biến sau treatment**, complete-case selection hoặc mất nguồn không?

Nếu điều kiện không thể bảo vệ, chuyển mục tiêu sang **mô tả/dự báo hoặc bounds/sensitivity**, thay vì báo một ATE giả tạo.

### Bước 5 — Chọn phương pháp theo thiết kế

Randomization → ưu tiên ITT và inference theo đơn vị randomization. Quan sát với C tin cậy → cân nhắc standardization, regression, IPW, matching hoặc doubly robust theo assumptions. Có can thiệp theo ngưỡng/thời gian → xem DiD, RD, IV hoặc phương pháp tương ứng, không sử dụng nếu điều kiện không hợp lệ.

### Bước 6 — Kiểm tra dữ liệu và phương sai

- Tỷ lệ missing outcome theo A, C, ngày và thiết bị.
- Trùng ID, JOIN fanout, các user tạo nhiều request.
- **Standardized mean difference** của covariate sau weighting hoặc matching; cân bằng vài biến đo được chưa chứng minh cân bằng U.
- Phân bố propensity, overlap, trọng số cực trị, effective sample size khi weighting.
- Cơ cấu phân khúc và số người/cụm trong mỗi nhóm.
- SE/CI theo thiết kế, không coi mọi event là đơn vị độc lập khi randomize theo user.

### Bước 7 — So kết quả và độ nhạy

Xuất **raw difference**, adjusted difference, CI có giả định, phân nhóm đã định trước, và phân tích độ nhạy cho confounding/selection chưa đo. Nếu hướng hiệu ứng đổi theo assumptions, báo **chưa thể xác định dấu nhân quả chắc chắn**.

### Bước 8 — Kết nối quyết định

Nêu mức hiệu ứng tối thiểu có ý nghĩa kinh doanh, chi phí can thiệp, khả năng tác hại, rủi ro dữ liệu và thiết kế xác minh tiếp. Một ước lượng có p-value rất nhỏ nhưng nhầm estimand **không giúp ra quyết định đúng**.

## 19. Phân tích độ nhạy: điều không đo được có thể đảo kết luận?

Trong quan sát thực, không có phép thống kê duy nhất chứng minh **không còn U chưa đo**. Phân tích độ nhạy giúp mô tả **điều kiện mà kết luận sẽ thay đổi**.

### 19.1. Benchmark một confounder chưa đo

Ở ví dụ phần 5, standardization theo nhu cầu cao/thấp đưa chênh lệch từ **+20 pp** sang **−10 pp**. Điều này cho thấy một biến nền quan trọng có thể làm đổi dấu.

Tiếp theo có thể hỏi:

- Trong từng tầng “nhu cầu cao”, có còn các mức **cấp bách** không được đo?
- Nếu nhóm A=1 vẫn gồm nhiều khách mục tiêu tài sản khác nhóm A=0, liệu chênh −10 pp có còn?
- Có nguồn lịch sử trước treatment để đối soát những yếu tố này?
- Một biến chưa đo cần liên quan mạnh đến A và Y đến mức nào mới có thể đảo dấu?

Những câu hỏi này không cho một ước lượng mới nếu không có assumptions, nhưng **ngăn việc diễn giải adjusted association thành hiệu ứng chắc chắn**.

### 19.2. Độ nhạy với selection missingness

Khi một nguồn có N người đủ điều kiện và m người không có outcome, giới hạn logic cho tỷ lệ thành công có dạng:

\[
p_{\min}=\frac{s_{\mathrm{known}}}{N},
\qquad
p_{\max}=\frac{s_{\mathrm{known}}+m}{N}.
\]

Có thể đặt giả định tỷ lệ thành công trong nhóm thiếu \(q\) và vẽ:

\[
p(q)=\frac{s_{\mathrm{known}}+mq}{N},
\quad q\in[0,1].
\]

Đây là **kịch bản về outcome chưa biết**, không phải CI 95%. Nếu so hai nhóm treatment, áp dụng cho từng nhóm và xét các kết hợp \(q_0,q_1\) phù hợp bằng chứng; không tự cho q giống nhau nếu selection khác nhau theo A.

### 19.3. Placebo và negative-control outcomes

Nếu một “treatment” được triển khai ngày 10 nhưng mô hình báo hiệu ứng lớn trên kết quả **ngày 1–5 trước treatment**, đó là một **cảnh báo** về confounding, xu hướng, selection, regression-to-mean hoặc data leakage.

Tuy nhiên, không có hiệu ứng trên outcome giả **không chứng minh** mọi điều kiện nhân quả đã đúng. Negative control phải được chọn sao cho có lập luận đáng tin nó **không thể chịu ảnh hưởng trực tiếp của A**, nhưng phản ánh một số cơ chế sai lệch cần kiểm tra.

### 19.4. Heterogeneous treatment effects và nguy cơ chọn lọc

Một hiệu ứng có thể khác theo khách mới/quay lại, khu vực hoặc mức nhu cầu. Nhưng:

- Phân khúc được kiểm tra phải có nghĩa **trước can thiệp**.
- Cần đủ số đơn vị và overlap trong mỗi phân khúc.
- Nếu thăm dò hàng trăm nhóm rồi chọn nhóm có p nhỏ nhất, cần **phân biệt khám phá với giả thuyết định trước** và kiểm soát nhiều so sánh phù hợp.
- CATE/ATT/ATE là các estimand khác nhau; không áp kết luận ở nhóm phù hợp cho mọi người.

Trong báo cáo, nếu một phát hiện chỉ tồn tại trong một nhóm rất nhỏ, nên đề xuất **nghiên cứu xác nhận** thay vì khẳng định chính sách áp dụng toàn nền tảng.


## 20. Cách viết kết quả nhân quả có trách nhiệm

Một báo cáo thiếu căn cứ có thể viết:

> “Tỷ lệ chuyển đổi của khách bật gợi ý cao hơn 20 điểm phần trăm; hồi quy rất có ý nghĩa thống kê. Vì vậy bật gợi ý chắc chắn làm tăng chuyển đổi 20 điểm phần trăm.”

Với ví dụ phần 5, câu ấy **không được dữ liệu hỗ trợ**. Nó nhầm **association gộp** với causal effect và bỏ qua sự khác biệt nhu cầu giữa hai nhóm.

Cách diễn giải phù hợp hơn:

> “Trong **200 người dùng giả định**, nhóm tự bật gợi ý có tỷ lệ chuyển đổi **50%**, nhóm không bật **30%**, chênh lệch thô **+20 điểm phần trăm**. Tuy nhiên, nhóm bật gợi ý có tỷ lệ khách nhu cầu cao lớn hơn đáng kể. Khi so riêng nhu cầu cao và thấp, chênh lệch của nhóm bật so với không bật đều là **−10 điểm phần trăm**; chuẩn hóa về cơ cấu nhu cầu chung cũng cho **−10 điểm phần trăm**. Vì việc sử dụng không được randomize và có thể còn confounder chưa đo, kết quả điều chỉnh **chưa chứng minh tính năng gây giảm chuyển đổi**. Cần kiểm tra dữ liệu nền/coverage và ưu tiên thử nghiệm phân bổ hợp lệ trước khi ra quyết định triển khai.”

Với ví dụ selection ở phần 8, cách trình bày có căn cứ:

> “Ở quần thể giả định ban đầu, cả hai nhóm đều có tỷ lệ thành công 50%. Tuy nhiên, một nhánh bị mất nhiều bản ghi thất bại hơn, khiến dashboard chỉ gồm S=1 báo chênh lệch **−40 điểm phần trăm**. Không được diễn giải chênh lệch của dashboard là tác động treatment; cần đối soát theo đơn vị được phân bổ ban đầu và sửa cơ chế ghi nhận.”

### 20.1. Bộ thông tin tối thiểu cho báo cáo

| Thành phần | Cần ghi rõ |
| --- | --- |
| **Quyết định** | Muốn thay đổi can thiệp gì, ngưỡng lợi ích/chi phí nào quan trọng? |
| **Estimand** | ATE, ATT, ITT hay một kết quả mô tả theo nhóm? |
| **Đơn vị & cửa sổ** | Người dùng, yêu cầu, ngày; treatment và outcome ở thời điểm nào? |
| **Phân bổ A** | Randomization, tự chọn, chính sách chi nhánh hay ngưỡng? |
| **Quần thể đích** | Eligibility, coverage, missing và nhóm không có dữ liệu |
| **DAG/assumptions** | Những confounder đã đo, U chưa đo, mediator/collider, no interference |
| **Kết quả thô** | Tử số, mẫu số, tỷ lệ/mean và chênh |
| **Kết quả điều chỉnh** | Phương pháp, tập C, target population và overlap |
| **Độ bất định** | SE/CI theo đúng đơn vị lấy mẫu và thiết kế; không chỉ p-value |
| **Độ nhạy** | Thay giả định U/selection/nhãn/missing thì kết luận thế nào? |
| **Giới hạn** | Có thể kết luận nhân quả hay chỉ là liên hệ có điều kiện? |
| **Bước tiếp theo** | Audit nguồn, thử nghiệm, dữ liệu bổ sung hoặc đánh giá quasi-experiment |
| **Tái lập** | Snapshot, phiên bản code, số dòng/cụm, điều kiện lọc và quyền sử dụng |

Nếu chỉ có dữ liệu mô tả, nên báo **“liên hệ” hoặc “chênh lệch quan sát”**, không đổi nhãn thành “tác động” chỉ vì biểu đồ hoặc bảng hồi quy có sao ý nghĩa.

### 20.2. Không làm mọi phân tích quan sát thành vô ích

Một kết quả không nhận diện nhân quả vẫn có thể hữu ích để:

- Phát hiện phân khúc có trải nghiệm bất lợi.
- Ưu tiên thu thập confounder trước can thiệp.
- Kiểm tra chất lượng tracking hoặc điều kiện đưa vào mẫu.
- Tạo giả thuyết cho thử nghiệm A/B.
- Dự báo nhu cầu nếu mô hình được đánh giá ngoài mẫu đúng cách.

Điều cần tránh là dùng một hệ số quan sát để **quyết định can thiệp nhân quả** vượt quá bằng chứng.

## 21. Bài tập ứng dụng: phân biệt ba nguồn sai lệch

*Mỗi tình huống dưới đây là **dữ liệu giả định độc lập**. Không cộng gộp những bộ số của các phần với nhau và không xem đó là số liệu thật của bất kỳ nền tảng nào.*

### Tình huống A — Confounding và chuẩn hóa

Một nhóm so tỷ lệ tạo yêu cầu trong 7 ngày giữa người **tự bật** tính năng A=1 và người không bật A=0. Nhu cầu trước treatment được ghi là **cao** hoặc **thấp**.

| Nhu cầu trước treatment | A | Số người | Tạo yêu cầu |
| --- | ---: | ---: | ---: |
| Cao | 1 | **80** | **56** |
| Cao | 0 | **20** | **15** |
| Thấp | 1 | **20** | **5** |
| Thấp | 0 | **80** | **24** |

**Câu hỏi A:**

1. Tính tỷ lệ chuyển đổi trong mỗi ô và tỷ lệ gộp theo A.
2. Tính chênh gộp A=1 − A=0, tính bằng điểm phần trăm.
3. Tính chênh trong từng tầng nhu cầu. Có đảo dấu không?
4. Chuẩn hóa hai nhóm trên cùng cơ cấu quần thể 50% nhu cầu cao, 50% nhu cầu thấp.
5. Vì sao chênh sau chuẩn hóa vẫn chưa chắc là ATE?
6. Nêu hai biến nền **trước treatment** có thể cần đo thêm và một loại biến **sau treatment** không được điều chỉnh tùy tiện cho total effect.
7. Nếu không có người A=0 trong tầng nhu cầu cao thì giả định nào gặp vấn đề?

### Tình huống B — Selection sau phân bổ

Một thử nghiệm giả định ban đầu có **100 người dùng mỗi nhánh**, và trong quần thể thật **mỗi nhánh có 40 chuyển đổi và 60 không chuyển đổi**. Tuy nhiên, bảng dashboard chỉ giữ S=1:

| A | Y | Tổng người thật | Có dữ liệu S=1 |
| --- | --- | ---: | ---: |
| 0 | Thành công | 40 | **32** |
| 0 | Không thành công | 60 | **8** |
| 1 | Thành công | 40 | **32** |
| 1 | Không thành công | 60 | **48** |

**Câu hỏi B:**

1. Tính tỷ lệ chuyển đổi thật mỗi nhánh và chênh trên toàn quần thể.
2. Tính tỷ lệ trong bảng S=1 và chênh dashboard.
3. Chỉ ra vì sao điều kiện S=1 có thể tạo selection/collider bias.
4. Nếu chỉ biết số người gốc mỗi nhánh và outcome của người S=1, hãy tính **bounds logic** của tỷ lệ thật từng nhánh, không đoán outcome người bị thiếu.
5. Nếu không có nguồn tham chiếu cho kết quả người S=0, nên làm gì trước khi báo tác động?

### Tình huống C — Reverse causality và thời điểm

Hệ thống ghi nhận:

- **Ngày 1:** Một khách bắt đầu gặp lỗi thanh toán, nhưng log phân tích không có mã lỗi này.
- **Ngày 2:** Khách gửi ba lần liên hệ hỗ trợ.
- **Ngày 3:** Hệ thống ghi trạng thái “hủy yêu cầu”.

Dashboard thấy khách **liên hệ hỗ trợ trước timestamp hủy** và kết luận “hỗ trợ làm tăng hủy yêu cầu”.

**Câu hỏi C:**

1. Phát biểu một giả thuyết **reverse causality hoặc confounding theo diễn biến** phù hợp timeline.
2. Vì sao “hỗ trợ ở ngày 2 trước hủy ngày 3” chưa đủ để suy luận hỗ trợ gây hủy?
3. Nếu chỉ thêm biến “đã hủy” từ ngày 3 vào mô hình dự báo liên hệ hỗ trợ ở ngày 2 thì rủi ro là gì?
4. Đề xuất một thiết kế có khả năng đưa ra bằng chứng nhân quả mạnh hơn về tác động của **cải tiến hỗ trợ** lên tỷ lệ hủy tương lai.
5. Nêu một kiểm tra tính đầy đủ dữ liệu cần thực hiện.

### Tình huống D — Nhận diện biến cần và không nên điều chỉnh

Một thử nghiệm tính năng mới có các biến:

- \(C_1\): lịch sử yêu cầu trước khi gán tính năng.
- \(C_2\): khu vực tại thời điểm phân bổ.
- \(M\): số lượt xem tài sản **sau** khi nhận tính năng.
- \(S\): còn hoạt động sau 30 ngày.
- \(Y\): chuyển đổi trong 30 ngày.

**Câu hỏi D:** Nếu cần **total effect** của việc được gán tính năng lên Y, biến nào là ứng viên điều chỉnh trước treatment, biến nào là mediator/collider/hậu treatment cần xem DAG, và vì sao không thể tự động phân tích chỉ những người S=1?

## 22. Lời giải và giải thích để tự đối chiếu

### Đáp án A — Confounding

Các tỷ lệ theo tầng:

| Tầng | A=1 | A=0 | Hiệu A=1 − A=0 |
| --- | ---: | ---: | ---: |
| Nhu cầu cao | 56/80 = **70%** | 15/20 = **75%** | **−5 pp** |
| Nhu cầu thấp | 5/20 = **25%** | 24/80 = **30%** | **−5 pp** |

**Gộp:** Nhóm A=1 có \(56+5=61\) thành công trên \(80+20=100\) người, nên **61%**. Nhóm A=0 có \(15+24=39\) thành công trên \(20+80=100\) người, nên **39%**.

\[
\Delta_{\mathrm{pooled}}
=61\%-39\%
=\boxed{+22\text{ pp}}.
\]

**Chuẩn hóa** về 50% cao và 50% thấp:

\[
p_1^{std}=0{,}5(70\%)+0{,}5(25\%)
=\boxed{47{,}5\%},
\]

\[
p_0^{std}=0{,}5(75\%)+0{,}5(30\%)
=\boxed{52{,}5\%},
\]

\[
\Delta_{\mathrm{std}}
=47{,}5\%-52{,}5\%
=\boxed{-5\text{ pp}}.
\]

**Dấu đảo từ +22 pp gộp sang −5 pp đã chuẩn hóa.** Hai con số trả lời các câu hỏi mô tả khác nhau vì cơ cấu nhu cầu trong hai nhóm khác nhau. Để diễn giải \(-5\) pp như ATE, còn cần **không có confounder chưa đo sau khi xét C**, consistency, positivity và điều kiện nhận diện cần thiết.

Ví dụ biến nền cần đo thêm: **mức cấp bách trước phân bổ** và **ngân sách thuê đã khai báo trước phân bổ**. Biến sau treatment có thể là **số lượt xem sau khi bật tính năng** (mediator), không tự điều chỉnh nếu estimand là total effect.

Nếu không có A=0 ở tầng cao, **positivity/overlap** bị vi phạm cho tầng đó. Mọi so sánh giả định A=0 ở tầng cao sẽ phải ngoại suy hoặc thay estimand/thiết kế.

### Đáp án B — Selection

**Quần thể thật:** A=0 và A=1 đều có \(40/100=\boxed{40\%}\), hiệu **0 pp**.

**Chỉ bảng S=1:**

\[
\hat p_{0,S=1}=\frac{32}{32+8}
=\boxed{80\%}.
\]

\[
\hat p_{1,S=1}=\frac{32}{32+48}
=\boxed{40\%}.
\]

\[
\Delta_{\mathrm{dashboard}}=40\%-80\%
=\boxed{-40\text{ pp}}.
\]

Selection khác nhau theo **A và Y**, nên điều kiện S=1 không giữ được phân bố kết quả ban đầu. DAG \(A\rightarrow S\leftarrow Y\) minh họa cơ chế collider; randomization ban đầu không còn bảo đảm so sánh công bằng nếu dùng một subset hậu phân bổ.

Nếu chỉ biết outcome những người S=1:

- A=0: Có **32 thành công đã biết** và **60 người thiếu** vì S=1 gồm 40/100. Bounds:
  \[
  p_0\in[32/100,(32+60)/100]
  =\boxed{[32\%,92\%]}.
  \]
- A=1: Có **32 thành công đã biết** và **20 người thiếu** vì S=1 gồm 80/100. Bounds:
  \[
  p_1\in[32/100,(32+20)/100]
  =\boxed{[32\%,52\%]}.
  \]

Hiệu trong toàn cohort có thể nằm trong:

\[
[p_{1,\min}-p_{0,\max};\,
p_{1,\max}-p_{0,\min}]
=
\boxed{[-60,+20]\text{ pp}}.
\]

Đây là **bounds logic** cho chênh lệch theo nhánh trong cohort, không phải CI 95%. Chúng chứa hiệu thực **0 pp** nhưng không tự chứng minh hiệu ấy bằng 0 khi outcome thiếu chưa đối soát.

Nếu không có dữ liệu Y của S=0: **đối soát danh sách đơn vị gốc với log, tìm lỗi tracking khác nhánh, kiểm toán một mẫu bị thiếu** hoặc báo bounds/độ nhạy thay vì gán thiếu thành không chuyển đổi.

### Đáp án C — Reverse causality

Một cơ chế có thể là **lỗi thanh toán ngày 1** gây cả **liên hệ hỗ trợ ngày 2** và **hủy ngày 3**. Khi ấy A=liên hệ hỗ trợ phản ánh diễn biến sự cố và quyết định hủy đang hình thành; timestamp hủy chính thức đến sau không chứng minh hỗ trợ là nguyên nhân.

Nếu dùng trạng thái hủy ngày 3 để dự báo việc liên hệ hỗ trợ **đã xảy ra ngày 2**, ta đưa thông tin **tương lai** vào mô hình quá khứ (*data leakage*) và đổi cả ý nghĩa dự báo/giải thích.

Một thiết kế tốt hơn có thể **randomize một cải tiến hỗ trợ** cho người đủ điều kiện **trước khi outcome xảy ra**, theo đơn vị phù hợp, rồi so **ITT** trên tỷ lệ hủy và các chỉ số bảo vệ. Nếu không thể thử nghiệm, cần thiết kế quan sát có căn cứ mạnh hơn, theo dõi dấu hiệu sự cố **trước treatment** và giải thích những yếu tố chưa đo.

Kiểm tra nguồn: so log lỗi thanh toán server với thời điểm liên hệ hỗ trợ và trạng thái hủy; đảm bảo event timestamps, timezone và việc thiếu log không khác giữa nhóm.

### Đáp án D — Biến nền, mediator và selection

\(C_1\) và \(C_2\) được xác định **trước phân treatment** nên là ứng viên biến nền để cân bằng hoặc điều chỉnh, tùy DAG và estimand.

\(M\) có thể là **mediator** \(A\rightarrow M\rightarrow Y\). Điều chỉnh M sẽ có thể chặn đường tác động gián tiếp, nên **không tự điều chỉnh khi ước lượng total effect**.

\(S\) là trạng thái còn hoạt động **sau phân bổ**. Nếu A và các yếu tố liên quan Y cùng ảnh hưởng S, phân tích riêng S=1 có thể mở đường collider/selection và làm mất tính cân bằng tạo ra bởi randomization. Cần xem cơ chế còn hoạt động, missing outcome và quần thể muốn suy luận.

Không biến C1/C2/M/S thành một danh sách “tất cả covariate nên đưa vào hồi quy” khi chưa xác định vai trò nhân quả của từng biến.

## 23. Checklist trước khi đưa ra kết luận nhân quả

- [ ] Câu hỏi yêu cầu **mô tả**, **dự báo** hay **tác động can thiệp** được phân biệt rõ.
- [ ] Treatment A có định nghĩa, phiên bản, đơn vị, thời điểm và mức so sánh rõ.
- [ ] Outcome Y có định nghĩa, cửa sổ, quy tắc đủ điều kiện và mẫu số hợp lệ.
- [ ] Estimand là ATE, ATT, ITT hoặc loại khác và có quần thể đích cụ thể.
- [ ] Có timeline cho biến nền, phân bổ, mediator, outcome và chọn mẫu.
- [ ] Đã xây DAG với chuyên gia nghiệp vụ và nêu những mũi tên còn giả định.
- [ ] Đã cân nhắc confounder trước treatment ảnh hưởng A và Y.
- [ ] Không cho rằng thêm mọi biến dự báo Y vào mô hình luôn giảm bias.
- [ ] Không điều chỉnh mediator hậu treatment tùy tiện khi estimand là total effect.
- [ ] Không điều kiện hóa collider hoặc lọc tập sau treatment mà bỏ qua selection.
- [ ] Đã đếm đơn vị và kiểm tra ID/khóa, JOIN fanout, log thiếu và đo sai.
- [ ] Quần thể quan sát so với quần thể đích đã được kiểm tra coverage.
- [ ] Không biến outcome thiếu/chưa hoàn tất thành thất bại đã xác minh.
- [ ] Nếu dùng propensity/weighting, đã kiểm tra **overlap, extreme weights và balance**.
- [ ] Nếu một tầng không có cả A=0/A=1, không ngoại suy tác động mà không nêu rõ.
- [ ] Có đánh giá khả năng tồn tại U chưa đo và phân tích độ nhạy.
- [ ] Có kiểm tra cơ chế reverse causality qua thứ tự sự kiện và dấu hiệu sớm của Y.
- [ ] Không coi lagged regression/Granger causality là chứng minh causal effect.
- [ ] Với dữ liệu nhiều kỳ, có xét feedback và time-varying confounding.
- [ ] Nếu thử nghiệm A/B, dùng assignment đúng cấp, kiểm tra ITT, tracking và mất dữ liệu.
- [ ] Nếu chọn quasi-experiment, đã biện minh giả định thiết kế cụ thể.
- [ ] SE/CI dùng số đơn vị độc lập/cụm phù hợp; không đếm mỗi event thành một user.
- [ ] Phân biệt bounds do outcome thiếu với confidence interval do lấy mẫu.
- [ ] Chênh lệch thô và chênh sau điều chỉnh được báo riêng, với đơn vị pp/% rõ.
- [ ] Không báo “có ý nghĩa thống kê” như bằng chứng đã khử confounding/selection.
- [ ] Có phân biệt kết quả thăm dò theo phân khúc với hiệu ứng xác nhận.
- [ ] Kết luận chỉ nhân quả khi assumptions được bảo vệ bằng thiết kế và bằng chứng phù hợp.
- [ ] Có bước kiểm toán dữ liệu, thu thêm biến nền, thử nghiệm hoặc đánh giá ngoài mẫu tiếp theo.
- [ ] Báo cáo có phiên bản mã, snapshot, quyền sử dụng dữ liệu và giới hạn suy luận.

**Ghi nhớ:** **Confounding** là đường nguyên nhân chung \(A\leftarrow C\rightarrow Y\); **selection bias** xuất hiện khi cơ chế đưa đơn vị vào dữ liệu làm lệch quần thể hoặc mở đường collider \(A\rightarrow S\leftarrow Y\); **reverse causality** là hướng \(Y\rightarrow A\) hoặc phản hồi theo thời gian bị diễn giải sai thành \(A\rightarrow Y\). Cả ba có thể khiến dữ liệu rất lớn và p-value rất nhỏ vẫn dẫn tới quyết định sai. Trong DATA_ANALYTICS, hãy bắt đầu từ **estimand, timeline, DAG và thiết kế thu thập**, sau đó mới chọn công cụ thống kê và khuyến nghị can thiệp.
